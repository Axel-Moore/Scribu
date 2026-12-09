import os
import struct
import subprocess
import sys
import tempfile
import unittest
import wave
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from scribu import configure_local_caches
from scribu.cli import main
from scribu.workers import diar_pyannote


class PyannoteTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)

    def test_reads_token_from_env_file_and_prefers_environment(self):
        env_file = self.root / ".env"
        env_file.write_text('# Ejemplo\nOTHER_KEY=abc\nHF_TOKEN = "valor-de-prueba"\n', encoding="utf-8-sig")
        with patch.dict(os.environ, {"HF_TOKEN": ""}):
            self.assertEqual(diar_pyannote.load_hf_token(env_file), "valor-de-prueba")
        with patch.dict(os.environ, {"HF_TOKEN": "valor-del-entorno"}):
            self.assertEqual(diar_pyannote.load_hf_token(env_file), "valor-del-entorno")

    def test_missing_token_explains_how_to_configure_it(self):
        env_file = self.root / ".env"
        with patch.dict(os.environ, {"HF_TOKEN": ""}):
            with self.assertRaisesRegex(RuntimeError, r"HF_TOKEN.*\.env"):
                diar_pyannote.load_hf_token(env_file)
            env_file.write_text("OTHER_KEY=abc\nHF_TOKEN=\n", encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError, r"HF_TOKEN.*\.env"):
                diar_pyannote.load_hf_token(env_file)

    def test_blocks_optional_torchcodec_imports(self):
        code = """
import sys
import warnings

with warnings.catch_warnings(record=True) as caught:
    warnings.simplefilter("always")
    import scribu.workers.diar_pyannote

    assert "pyannote.audio" not in sys.modules
    for module in ("torchcodec", "torchcodec.decoders"):
        assert sys.modules[module] is None

    from pyannote.audio import Pipeline
    from pyannote.audio.core.io import TORCHCODEC_AVAILABLE

    assert Pipeline.__name__ == "Pipeline"
    assert not TORCHCODEC_AVAILABLE
    assert not any("torchcodec" in str(item.message).lower() for item in caught), caught
"""
        result = subprocess.run(
            [sys.executable, "-c", code], capture_output=True, text=True, timeout=60,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_auto_device_resolves_to_cuda_or_cpu(self):
        import torch
        from pyannote.audio import Pipeline

        args = SimpleNamespace(
            audio=self.root / "audio.wav", model=diar_pyannote.DEFAULT_MODEL, mode="standard", device="auto", speakers=0,
        )
        for available, expected in ((True, "cuda"), (False, "cpu")):
            with self.subTest(cuda_available=available):
                annotation = Mock(spec=["itertracks"])
                annotation.itertracks.return_value = []
                pipeline = Mock(return_value=annotation)
                with patch.object(Pipeline, "from_pretrained", return_value=pipeline), \
                        patch.object(diar_pyannote, "LOCAL_MODEL_DIR", self.root / "missing-model"), \
                        patch.object(diar_pyannote, "load_hf_token", return_value="token-de-prueba"), \
                        patch.object(diar_pyannote, "_read_waveform"), \
                        patch.object(torch.cuda, "is_available", return_value=available):
                    result = diar_pyannote.diarize(args)
                self.assertEqual(pipeline.to.call_args.args, (torch.device(expected),))
                self.assertEqual(result["device"], expected)

    def test_diarize_modes_and_speaker_count_with_in_memory_wav(self):
        from pyannote.audio import Pipeline

        path = self.root / "audio.wav"
        with wave.open(str(path), "wb") as file:
            file.setparams((1, 2, 16000, 0, "NONE", "not compressed"))
            file.writeframes(struct.pack("<hhh", -32768, 0, 16384))

        first = (SimpleNamespace(start=0.0, end=0.8), "track1", "SPEAKER_00")
        second = (SimpleNamespace(start=0.5, end=1.0), "track2", "SPEAKER_01")
        standard = Mock()
        standard.itertracks.return_value = [first, second]
        exclusive = Mock()
        exclusive.itertracks.return_value = [first]
        both = SimpleNamespace(speaker_diarization=standard, exclusive_speaker_diarization=exclusive)
        standard_only = SimpleNamespace(speaker_diarization=standard)
        for mode, speakers, output, annotation, expected, fallback in (
            ("exclusive", 2, both, exclusive, [first], False),
            ("standard", 0, both, standard, [first, second], False),
            ("exclusive", 0, standard_only, standard, [first, second], True),
        ):
            with self.subTest(mode=mode, speakers=speakers, fallback=fallback):
                pipeline = Mock(return_value=output)
                annotation.reset_mock()
                args = SimpleNamespace(
                    audio=path, model=diar_pyannote.DEFAULT_MODEL, mode=mode, device="cpu", speakers=speakers,
                )
                with patch.object(Pipeline, "from_pretrained", return_value=pipeline) as load_pipeline, \
                        patch.object(diar_pyannote, "LOCAL_MODEL_DIR", self.root / "missing-model"), \
                        patch.object(diar_pyannote, "load_hf_token", return_value="token-de-prueba"):
                    result = diar_pyannote.diarize(args)
                load_pipeline.assert_called_once_with(args.model, token="token-de-prueba")
                self.assertEqual(str(pipeline.to.call_args.args[0]), "cpu")
                pipeline.assert_called_once()
                audio, = pipeline.call_args.args
                self.assertEqual(audio["sample_rate"], 16000)
                self.assertEqual(audio["waveform"].tolist(), [[-1.0, 0.0, 0.5]])
                self.assertEqual(pipeline.call_args.kwargs, {"num_speakers": speakers} if speakers else {})
                annotation.itertracks.assert_called_once_with(yield_label=True)
                self.assertEqual(result["engine"], "pyannote")
                self.assertEqual(result["mode"], mode)
                self.assertEqual(result["requested_speakers"], speakers)
                self.assertEqual(result["detected_speakers"], len(expected))
                self.assertEqual(result["turns"], [
                    {"start": segment.start, "end": segment.end, "speaker": label}
                    for segment, _, label in expected
                ])
                self.assertEqual(bool(result["warnings"]), fallback)

    def test_cli_runs_pyannote_in_asr_environment_without_diariZen(self):
        python = self.root / ".envs" / "asr" / "python.exe"
        python.parent.mkdir(parents=True)
        python.touch()
        source = self.root / "entrada.wav"
        source.touch()
        out = self.root / "runs"
        info = {"duration_sec": 1.0, "sample_rate": 16000}
        with patch("scribu.cli.ROOT", self.root), \
                patch("scribu.cli.prepare_audio", return_value=info), \
                patch("scribu.cli._run_worker", side_effect=[{"turns": []}, {"text": "Hola", "words": []}]) as worker:
            status = main([str(source), "--out", str(out), "--diarizer", "pyannote",
                           "--pyannote-mode", "standard", "--device", "cpu", "--speakers", "2",
                           "--asr-engine", "pytorch"])
        self.assertEqual(status, 0)
        run, = out.iterdir()
        self.assertEqual(worker.call_count, 2)
        diar, asr = [call.args for call in worker.call_args_list]
        self.assertEqual(diar[:5], (
            python, "scribu.workers.diar_pyannote", run / "audio.wav", run / "diar.json",
            ["--speakers", "2", "--device", "cpu", "--mode", "standard"],
        ))
        self.assertEqual(asr[:2], (python, "scribu.workers.asr_cohere"))
        self.assertEqual(asr[4][asr[4].index("--model") + 1], "full")
        self.assertIn("--chunk-seconds", asr[4])
        self.assertEqual(asr[4][-2:], ["--diar-json", str(run / "diar.json")])

    def test_configure_local_caches_uses_data_models_and_respects_overrides(self):
        with patch.dict(os.environ, {"HF_HOME": "", "HUGGINGFACE_HUB_CACHE": "", "TORCH_HOME": ""}):
            base = configure_local_caches(self.root)
            self.assertEqual(base, self.root / "data" / "models")
            self.assertEqual(os.environ["HF_HOME"], str(base / "huggingface"))
            self.assertEqual(os.environ["HUGGINGFACE_HUB_CACHE"], str(base / "huggingface" / "hub"))
            self.assertEqual(os.environ["TORCH_HOME"], str(base / "torch"))
        custom = str(self.root / "custom_hf")
        with patch.dict(os.environ, {"HF_HOME": custom, "TORCH_HOME": ""}):
            configure_local_caches(self.root)
            self.assertEqual(os.environ["HF_HOME"], custom)
            self.assertEqual(os.environ["TORCH_HOME"], str(self.root / "data" / "models" / "torch"))

    def test_diarize_loads_bundled_local_model_without_hf_token(self):
        from pyannote.audio import Pipeline

        local_dir = self.root / "data" / "models" / "pyannote-community-1"
        local_dir.mkdir(parents=True)
        (local_dir / "config.yaml").write_text("pipeline:\n  name: test\n", encoding="utf-8")
        annotation = Mock(spec=["itertracks"])
        annotation.itertracks.return_value = []
        pipeline = Mock(return_value=annotation)
        args = SimpleNamespace(
            audio=self.root / "audio.wav", model=diar_pyannote.DEFAULT_MODEL, mode="standard", device="cpu", speakers=0,
        )
        with patch.dict(os.environ, {"HF_TOKEN": ""}), \
                patch.object(diar_pyannote, "LOCAL_MODEL_DIR", local_dir), \
                patch.object(diar_pyannote, "ENV_FILE", self.root / "no-env"), \
                patch.object(diar_pyannote, "_read_waveform"), \
                patch.object(Pipeline, "from_pretrained", return_value=pipeline) as load_pipeline:
            result = diar_pyannote.diarize(args)
        load_pipeline.assert_called_once_with(local_dir)
        self.assertEqual(result["engine"], "pyannote")
