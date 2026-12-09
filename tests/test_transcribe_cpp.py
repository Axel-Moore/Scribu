import io
import os
import tempfile
import unittest
import wave
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, Mock, patch

from scribu import cli
from scribu.workers import _transcribe_runtime as runtime, asr_transcribe_cpp, diar_nemotron


class TranscribeCppTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))

    def test_existing_models_do_not_download(self):
        cache = self.root / "data" / "models" / "gguf"
        cache.mkdir(parents=True)
        bf16 = cache / "cohere-transcribe-2.0-BF16.gguf"
        custom = self.root / "custom.gguf"
        for path in (bf16, custom):
            path.write_bytes(b"GGUF")
        with patch.object(runtime, "urlopen") as urlopen:
            self.assertEqual(runtime.gguf_dir(self.root), cache)
            for key in ("bf16", "full"):
                self.assertEqual(runtime.ensure_gguf_model(key, root=self.root), (bf16, "Cohere 2 BF16"))
            self.assertEqual(runtime.ensure_gguf_model(str(custom)), (custom, "custom"))
        urlopen.assert_not_called()

    def test_download_writes_part_then_publishes_atomically(self):
        filename, url, label = runtime.GGUF_MODELS["q8"]
        target = runtime.gguf_dir(self.root) / filename
        part = target.with_suffix(".gguf.part")
        data = b"x" * (2 * runtime.MIB)
        response = io.BytesIO(data)
        response.headers = {"Content-Length": str(len(data))}
        target.parent.mkdir(parents=True)
        target.touch()

        def verify_replace(source, destination):
            self.assertEqual((source, destination), (part, target))
            self.assertEqual(part.read_bytes(), data)
            self.assertEqual(target.stat().st_size, 0)
            replace(source, destination)

        replace = os.replace
        with patch.object(runtime, "urlopen", return_value=response) as urlopen, \
                patch.object(runtime.os, "replace", side_effect=verify_replace) as publish, \
                patch("sys.stdout", new_callable=io.StringIO) as stdout:
            self.assertEqual(runtime.ensure_gguf_model("q8", root=self.root), (target, label))
        publish.assert_called_once()
        request = urlopen.call_args.args[0]
        self.assertEqual(request.full_url, url)
        self.assertEqual(request.get_header("User-agent"), "Scribu/0.1")
        for pct in (0, 50, 100):
            self.assertIn(f"Descargando modelo Cohere 2 Q8: {pct} %", stdout.getvalue())
        self.assertEqual(target.read_bytes(), data)
        self.assertFalse(part.exists())

    def test_failed_or_interrupted_download_cleans_up_part(self):
        target = runtime.gguf_dir(self.root) / runtime.GGUF_MODELS["q8"][0]
        for failure in (OSError("conexión perdida"), KeyboardInterrupt()):
            with self.subTest(failure=failure):
                response = MagicMock(headers={"Content-Length": "10"})
                response.__enter__.return_value = response
                response.read.side_effect = [b"GGUF", failure]
                with patch.object(runtime, "urlopen", return_value=response), \
                        patch("sys.stdout", new_callable=io.StringIO), self.assertRaises(type(failure)):
                    runtime.ensure_gguf_model("q8", root=self.root)
                self.assertFalse(target.exists())
                self.assertFalse(target.with_suffix(".gguf.part").exists())

    def test_backend_selection(self):
        module = SimpleNamespace(backends=Mock(return_value=[SimpleNamespace(kind="cpu")]))
        self.assertEqual(runtime.resolve_backend("cpu", module), "cpu")
        module.backends.assert_not_called()
        self.assertEqual(runtime.resolve_backend("auto", module), "cpu")
        for device in ("gpu", "vulkan", "cuda"):
            with self.subTest(device=device), self.assertRaisesRegex(RuntimeError, "GPU compatible con Vulkan"):
                runtime.resolve_backend(device, module)
        module.backends.return_value.append(SimpleNamespace(kind="vulkan"))
        for device in ("auto", "gpu", "vulkan", "cuda"):
            with self.subTest(device=device):
                self.assertEqual(runtime.resolve_backend(device, module), "vulkan")

    def worker_fixture(self, key, session_name, returned):
        path = self.root / runtime.GGUF_MODELS[key][0]
        path.write_bytes(b"GGUF")
        audio = self.root / "audio.wav"
        with wave.open(str(audio), "wb") as wav:
            wav.setparams((1, 2, 16000, 0, "NONE", "not compressed"))
            wav.writeframes(b"\x00\x80\x00\x00\x00\x40")
        module = MagicMock()
        module.backends.return_value = [SimpleNamespace(kind="vulkan")]
        model = module.Model.return_value.__enter__.return_value
        sess = getattr(model, session_name).return_value.__enter__.return_value
        sess.run.return_value = returned
        self.enterContext(patch.dict("sys.modules", {"transcribe_cpp": module}))
        return SimpleNamespace(audio=audio, model=str(path), device="auto"), module, sess.run

    def test_asr_returns_normalized_words_and_passes_options(self):
        returned = SimpleNamespace(text=" Hola ", words=[
            SimpleNamespace(text=" Hola ", t0_ms=125, t1_ms=625),
            SimpleNamespace(text=" ", t0_ms=626, t1_ms=630),
        ])
        args, module, run = self.worker_fixture("q8", "session", returned)
        args.language, args.mode = "auto", "clean"
        result = asr_transcribe_cpp.transcribe(args)
        module.Model.assert_called_once_with(args.model, backend="vulkan")
        self.assertEqual(run.call_args.kwargs, {"language": None, "timestamps": "word", "transcript_style": "clean"})
        samples, = run.call_args.args
        self.assertEqual(str(samples.dtype), "float32")
        self.assertEqual(samples.tolist(), [-1.0, 0.0, 0.5])
        self.assertGreaterEqual(result.pop("elapsed_sec"), 0)
        self.assertEqual(result, {
            "model": Path(args.model).stem, "engine": "transcribe_cpp", "device": "vulkan",
            "language": "auto", "mode": "clean", "duration_sec": 3 / 16000, "text": "Hola",
            "words": [{"text": "Hola", "start": 0.125, "end": 0.625}],
        })

    def test_nemotron_returns_turns_and_passes_preset(self):
        segments = [
            SimpleNamespace(t0_ms=125, t1_ms=625, speaker_id=1),
            SimpleNamespace(t0_ms=650, t1_ms=1400, speaker_id=12),
            SimpleNamespace(t0_ms=1500, t1_ms=2000, speaker_id=1),
        ]
        args, module, run = self.worker_fixture("nemotron", "diarize_session", segments)
        args.device, args.preset, args.speakers = "cpu", "very_high_latency", 3
        result = diar_nemotron.diarize(args)
        module.Model.assert_called_once_with(args.model, backend="cpu")
        module.Nemotron3DiarDiarizeOptions.assert_called_once_with(preset=args.preset)
        self.assertEqual(run.call_args.kwargs, {"family": module.Nemotron3DiarDiarizeOptions.return_value})
        self.assertGreaterEqual(result.pop("elapsed_sec"), 0)
        self.assertIn("no permite fijarlo", result.pop("warnings")[0])
        self.assertEqual(result, {
            "model": Path(args.model).stem, "engine": "nemotron", "device": "cpu",
            "mode": "standard", "requested_speakers": 3, "detected_speakers": 2,
            "turns": [
                {"start": 0.125, "end": 0.625, "speaker": "SPEAKER_01"},
                {"start": 0.65, "end": 1.4, "speaker": "SPEAKER_12"},
                {"start": 1.5, "end": 2.0, "speaker": "SPEAKER_01"},
            ],
        })

    def test_cli_defaults_run_both_cpp_workers_in_asr_environment(self):
        python = self.root / ".envs" / "asr" / "python.exe"
        python.parent.mkdir(parents=True)
        python.touch()
        source = self.root / "entrada.wav"
        source.touch()
        out = self.root / "runs"
        info = {"duration_sec": 1.0, "sample_rate": 16000}
        with patch.object(cli, "ROOT", self.root), \
                patch.object(cli, "prepare_audio", return_value=info), \
                patch.object(cli, "_run_worker", side_effect=[{"turns": []}, {"text": "Hola", "words": []}]) as worker:
            self.assertEqual(cli.main([str(source), "--out", str(out)]), 0)
        run_dir, = out.iterdir()
        diar, asr = [call.args for call in worker.call_args_list]
        self.assertEqual(diar[:5], (
            python, "scribu.workers.diar_nemotron", run_dir / "audio.wav", run_dir / "diar.json",
            ["--speakers", "0", "--device", "auto"],
        ))
        self.assertEqual(asr[:5], (
            python, "scribu.workers.asr_transcribe_cpp", run_dir / "audio.wav", run_dir / "asr.json",
            ["--language", "es", "--model", "q8", "--mode", "verbatim", "--device", "auto"],
        ))
