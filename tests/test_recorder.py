import tempfile
import unittest
import wave
from pathlib import Path
from time import monotonic, sleep

import numpy as np

from scribu.recorder import AudioRecorder, RecorderError


class FakeStream:
    def __init__(self, *, rate, channels, stream_callback, start, **kwargs):
        assert not start
        self.rate = rate
        self.channels = channels
        self.callback = stream_callback
        self.started = self.closed = False

    def start_stream(self):
        self.started = True

    def close(self):
        self.closed = True

    def emit(self, seconds, levels):
        frames = round(seconds * self.rate)
        data = np.tile(np.asarray(levels, dtype=np.float32), (frames, 1))
        assert data.shape == (frames, self.channels)
        return self.callback(data.tobytes(), frames, {"input_buffer_adc_time": 0, "current_time": 0}, 0)


class FakeAudio:
    devices = [
        {"index": 0, "name": "PC", "isLoopbackDevice": True, "defaultSampleRate": 48000,
         "maxInputChannels": 2, "hostApi": 0},
        {"index": 1, "name": "Mic", "isLoopbackDevice": False, "defaultSampleRate": 44100,
         "maxInputChannels": 1, "hostApi": 0},
    ]

    def __init__(self):
        self.streams = {}

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        assert all(stream.closed for stream in self.streams.values())

    def get_host_api_info_by_type(self, host_type):
        return {"index": 0, "defaultInputDevice": 1}

    def get_device_count(self):
        return len(self.devices)

    def get_device_info_by_index(self, index):
        return self.devices[index]

    def get_default_wasapi_loopback(self):
        return self.devices[0]

    def open(self, *, input_device_index, **kwargs):
        stream = FakeStream(**kwargs)
        self.streams[input_device_index] = stream
        return stream


class FakeBackend:
    paWASAPI = 13
    paFloat32 = 1
    paContinue = 0
    paComplete = 1
    paAbort = 2

    def PyAudio(self):
        self.audio = FakeAudio()
        return self.audio


class RecorderTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.backend = FakeBackend()
        self.recorder = AudioRecorder(directory.name, load_backend=lambda: self.backend)
        self.addCleanup(self.recorder.close)

    def read_wav(self, result):
        path = Path(result["audio_path"])
        self.assertEqual(path.name, result["filename"])
        with wave.open(str(path), "rb") as wav:
            self.assertEqual((wav.getnchannels(), wav.getsampwidth(), wav.getframerate()), (1, 2, 16000))
            samples = np.frombuffer(wav.readframes(wav.getnframes()), dtype="<i2")
        self.assertEqual(len(samples) / 16000, result["duration_sec"])
        return samples

    def test_silent_loopback_uses_wall_clock_and_stops_without_a_packet(self):
        devices = self.recorder.list_devices()
        self.assertEqual(devices, {
            "available": True, "loopback": [{"id": 0, "name": "PC"}],
            "microphones": [{"id": 1, "name": "Mic"}], "default_loopback": 0, "default_mic": 1,
        })
        self.assertTrue(self.recorder.start()["recording"])
        started = monotonic()
        sleep(0.13)
        self.assertEqual(self.recorder.status()["level"], 0)
        requested_stop = monotonic()
        result = self.recorder.stop()
        self.assertLess(monotonic() - requested_stop, 0.5)
        self.assertAlmostEqual(result["duration_sec"], requested_stop - started, delta=0.05)
        self.assertFalse(self.read_wav(result).any())
        self.assertFalse(self.recorder.status()["recording"])
        self.assertTrue(self.backend.audio.streams[0].closed)

    def test_mixes_stereo_loopback_and_mono_mic_at_different_rates(self):
        self.recorder.start(mode="both")
        loopback, mic = (self.backend.audio.streams[index] for index in (0, 1))
        self.assertEqual((loopback.rate, mic.rate), (48000, 44100))
        sleep(0.055)
        self.assertEqual(loopback.emit(0.05, [0.2, 0.6]), (None, self.backend.paContinue))
        self.assertEqual(mic.emit(0.05, [0.8]), (None, self.backend.paContinue))
        deadline = monotonic() + 1
        while self.recorder.status()["level"] == 0 and monotonic() < deadline:
            sleep(0.005)
        self.assertGreater(self.recorder.status()["level"], 0)
        result = self.recorder.stop()
        samples = self.read_wav(result)
        self.assertFalse((samples < 0).any())
        self.assertGreater(np.count_nonzero(samples == 32767), 500)
        self.assertTrue(all(stream.closed for stream in (loopback, mic)))

    def test_rejects_invalid_mode_missing_device_and_duplicate_start(self):
        with self.assertRaisesRegex(RecorderError, "Modo de grabación inválido"):
            self.recorder.start(mode="output")
        with self.assertRaisesRegex(RecorderError, "dispositivo de audio solicitado"):
            self.recorder.start(mode="mic", mic_device=0)
        self.recorder.start(mode="mic", mic_device=1)
        with self.assertRaisesRegex(RecorderError, "Ya hay una grabación activa"):
            self.recorder.start()
        self.recorder.stop()
        with self.assertRaisesRegex(RecorderError, "No hay una grabación activa"):
            self.recorder.stop()

    def test_close_finalizes_an_active_wav(self):
        status = self.recorder.start()
        self.recorder.close()
        self.assertFalse(self.recorder.status()["recording"])
        with wave.open(str(self.recorder.directory / status["filename"]), "rb") as wav:
            self.assertGreater(wav.getnframes(), 0)

    def test_missing_backend_does_not_break_device_listing(self):
        def unavailable():
            raise ImportError("pyaudiowpatch")

        recorder = AudioRecorder(self.recorder.directory, load_backend=unavailable)
        self.assertEqual(recorder.list_devices(), {
            "available": False, "loopback": [], "microphones": [],
            "default_loopback": None, "default_mic": None,
        })
        with self.assertRaisesRegex(RecorderError, "WASAPI no está disponible"):
            recorder.start()
