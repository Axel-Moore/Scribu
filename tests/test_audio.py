import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scribu.audio import SAMPLE_RATE, find_ffmpeg, parse_timecode, prepare_audio
from scribu.cli import main


class TimecodeTests(unittest.TestCase):
    def test_valid(self):
        for value, seconds in (
            (None, None), ("", None), (" ", None), ("90.5", 90.5), (0, 0), (12.5, 12.5),
            ("02:30", 150), ("01:02:30.250", 3750.25), ("120:00", 7200),
        ):
            with self.subTest(value=value):
                self.assertEqual(parse_timecode(value), seconds)

    def test_invalid(self):
        for value in ("-1", -1, "no", "NaN", float("inf"), True, "1:60", "1:60:00", "1::00", "1:2:3:4"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                parse_timecode(value)


class PrepareAudioTests(unittest.TestCase):
    def test_enhancement_is_opt_in(self):
        source = Path("entrada.mp3")
        destination = Path("preparado.wav")
        with patch("scribu.audio.shutil.which", return_value="ffmpeg"), \
                patch("scribu.audio.subprocess.run") as run, \
                patch("scribu.audio.wave.open") as open_wave:
            run.return_value.returncode = 0
            wav = open_wave.return_value.__enter__.return_value
            wav.getnframes.return_value = 1
            wav.getframerate.return_value = SAMPLE_RATE

            for options in ({}, {"enhance_audio": False}, {"enhance_audio": True}):
                with self.subTest(options=options):
                    prepare_audio(source, destination, **options)
                    command = run.call_args.args[0]
                    self.assertEqual(command[-1], str(destination))
                    if options.get("enhance_audio", False):
                        index = command.index("-af")
                        self.assertEqual(command[index + 1], "highpass=f=80,loudnorm=I=-16:TP=-1.5:LRA=11")
                    else:
                        self.assertNotIn("-af", command)

    def test_trim_options_and_metadata(self):
        with patch("scribu.audio.shutil.which", return_value="ffmpeg"), \
                patch("scribu.audio.subprocess.run") as run, \
                patch("scribu.audio.wave.open") as open_wave:
            run.return_value.returncode = 0
            wav = open_wave.return_value.__enter__.return_value
            wav.getnframes.return_value = SAMPLE_RATE
            wav.getframerate.return_value = SAMPLE_RATE
            for start, end, duration in ((1.25, 2.5, 1.25), (1.25, None, None), (None, 2.5, 2.5), (0, 2.5, 2.5)):
                with self.subTest(start=start, end=end):
                    metadata = prepare_audio(Path("entrada.mp3"), Path("preparado.wav"), start_sec=start, end_sec=end)
                    command = run.call_args.args[0]
                    if start is None:
                        self.assertNotIn("-ss", command)
                    else:
                        index = command.index("-ss")
                        self.assertLess(index, command.index("-i"))
                        self.assertEqual(float(command[index + 1]), start)
                    if duration is None:
                        self.assertNotIn("-t", command)
                    else:
                        index = command.index("-t")
                        self.assertGreater(index, command.index("-i"))
                        self.assertEqual(float(command[index + 1]), duration)
                    self.assertEqual(metadata["trim"], {"start_sec": start, "end_sec": end})

    def test_invalid_trim_does_not_run_ffmpeg(self):
        with patch("scribu.audio.subprocess.run") as run:
            for start, end in ((1, 1), (2, 1), (None, 0)):
                with self.subTest(start=start, end=end), self.assertRaisesRegex(ValueError, "Fin"):
                    prepare_audio(Path("entrada.mp3"), Path("preparado.wav"), start_sec=start, end_sec=end)
            run.assert_not_called()

    def test_cli_trimmed_session_only_runs_asr(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            asr_python = root / ".envs" / "asr" / "python.exe"
            asr_python.parent.mkdir(parents=True)
            asr_python.touch()
            source = root / "entrada.mp3"
            source.touch()
            out = root / "runs"
            info = {"duration_sec": 1.0, "sample_rate": SAMPLE_RATE, "trim": {"start_sec": 2.0, "end_sec": 3.0}}
            title = "Entrevista: Ana / Juan"
            with patch("scribu.cli.ROOT", root), \
                    patch("scribu.cli.prepare_audio", return_value=info) as prepare, \
                    patch("scribu.cli._run_worker", return_value={"text": "Hola", "words": []}) as worker:
                status = main([str(source), "--out", str(out), "--no-diarize", "--title", title,
                               "--start", "00:02", "--end", "3"])
            self.assertEqual(status, 0)
            run, = out.iterdir()
            self.assertTrue(run.name.startswith("Entrevista-Ana-Juan_"))
            prepare.assert_called_once_with(source, run / "audio.wav", enhance_audio=False, start_sec=2, end_sec=3)
            worker.assert_called_once()
            self.assertEqual(worker.call_args.args[1], "scribu.workers.asr_transcribe_cpp")
            self.assertNotIn("--diar-json", worker.call_args.args[4])
            data = json.loads((run / "transcripcion.json").read_text(encoding="utf-8"))
            self.assertEqual(data["title"], title)
            self.assertEqual(data["trim"], info["trim"])
            self.assertFalse(data["diarization_enabled"])

    def test_find_ffmpeg_prefers_env_then_bundled_then_path(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            bundled = root / "bin" / "ffmpeg.exe"
            bundled.parent.mkdir()
            bundled.touch()
            custom = root / "custom_ffmpeg.exe"
            custom.touch()
            with patch.dict("os.environ", {"FFMPEG_BIN": str(custom)}), \
                    patch("scribu.audio.shutil.which", return_value="path-ffmpeg"):
                self.assertEqual(find_ffmpeg(root), str(custom))
            with patch.dict("os.environ", {"FFMPEG_BIN": ""}), \
                    patch("scribu.audio.shutil.which", return_value="path-ffmpeg"):
                self.assertEqual(find_ffmpeg(root), str(bundled))
            bundled.unlink()
            with patch.dict("os.environ", {"FFMPEG_BIN": ""}), \
                    patch("scribu.audio.shutil.which", return_value="path-ffmpeg"):
                self.assertEqual(find_ffmpeg(root), "path-ffmpeg")
