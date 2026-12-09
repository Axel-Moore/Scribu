"""Grabación local WASAPI con un reloj independiente de los callbacks de audio."""

from collections import deque
from contextlib import ExitStack
from datetime import datetime
from itertools import count
from pathlib import Path
from threading import Event, Lock, Thread
from time import monotonic
import wave


RATE = 16_000
TICK = 0.05
TICK_FRAMES = round(RATE * TICK)
SOURCES = {"system": ("loopback",), "mic": ("microphones",), "both": ("loopback", "microphones")}


class RecorderError(RuntimeError):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


def _load_backend():
    import pyaudiowpatch

    return pyaudiowpatch


def _no_devices():
    return {
        "available": False, "loopback": [], "microphones": [],
        "default_loopback": None, "default_mic": None,
    }


def _devices(backend, audio):
    result = _no_devices()
    try:
        host = audio.get_host_api_info_by_type(backend.paWASAPI)
        for index in range(audio.get_device_count()):
            info = audio.get_device_info_by_index(index)
            if info["hostApi"] != host["index"] or not info["maxInputChannels"]:
                continue
            source = "loopback" if info["isLoopbackDevice"] else "microphones"
            result[source].append({"id": index, "name": info["name"]})
        if any(device["id"] == host["defaultInputDevice"] for device in result["microphones"]):
            result["default_mic"] = host["defaultInputDevice"]
        try:
            default = audio.get_default_wasapi_loopback()["index"]
            if any(device["id"] == default for device in result["loopback"]):
                result["default_loopback"] = default
        except (OSError, RuntimeError, LookupError, ValueError):
            pass
        result["available"] = bool(result["loopback"] or result["microphones"])
    except (OSError, RuntimeError):
        return _no_devices()
    return result


class _Channel:
    def __init__(self, capture, backend, info, np):
        self.capture = capture
        self.backend = backend
        self.np = np
        self.channels = int(info["maxInputChannels"])
        self.rate = round(info["defaultSampleRate"])
        self.blocks = deque(maxlen=150)
        self.lock = Lock()
        self.next_sample = None

    def callback(self, data, frame_count, times, flags):
        now = monotonic()
        if self.capture.finished.is_set():
            return None, self.backend.paComplete
        if not data:
            return None, self.backend.paContinue
        try:
            np = self.np
            mono = np.frombuffer(data, dtype=np.float32).reshape(-1, self.channels).mean(axis=1)
            duration = len(mono) / self.rate
            adc = times["input_buffer_adc_time"]
            age = times["current_time"] - adc
            # Some drivers return zero or unusable ADC times. Use packet arrival in that case.
            if not adc or not 0 < age < 1:
                age = duration
            start = (now - self.capture.started - age) * RATE
            if self.next_sample is not None and abs(start - self.next_sample) < RATE * 0.012:
                start = self.next_sample
            self.next_sample = start + duration * RATE
            first, end = round(start), round(self.next_sample)
            positions = (np.arange(first, end) - start) * (self.rate / RATE)
            samples = np.interp(positions, np.arange(len(mono)), mono).astype(np.float32)
            if samples.size:
                with self.lock:
                    self.blocks.append((first, samples))
            return None, self.backend.paContinue
        except Exception:
            self.capture.callback_failed.set()
            return None, self.backend.paAbort

    def mix_into(self, mixed, first):
        end = first + len(mixed)
        covered = first
        with self.lock:
            while self.blocks:
                start, samples = self.blocks[0]
                if start >= end:
                    break
                block_end = start + len(samples)
                left, right = max(covered, start), min(end, block_end)
                if left < right:
                    mixed[left - first:right - first] += samples[left - start:right - start]
                    covered = right
                if block_end > end:
                    break
                self.blocks.popleft()


class _Capture:
    def __init__(self, directory, load_backend, mode, requested):
        self.directory = directory
        self.load_backend = load_backend
        self.mode = mode
        self.requested = requested
        self.path = None
        self.started = None
        self.stopped = None
        self.frames = 0
        self.level = 0.0
        self.error = None
        self.devices = None
        self.ready = Event()
        self.finished = Event()
        self.callback_failed = Event()
        self.thread = Thread(target=self.run, name="scribu-recorder", daemon=True)

    def run(self):
        try:
            self.record()
        except RecorderError as error:
            self.error = error
        except Exception as error:
            self.error = RecorderError("recordFailed", f"Error de grabación: {error}")
        finally:
            if self.error and self.path:
                try:
                    self.path.unlink(missing_ok=True)
                except OSError:
                    pass
            self.ready.set()

    def record(self):
        try:
            backend = self.load_backend()
            import numpy as np
        except (ImportError, OSError) as error:
            raise RecorderError("recordUnavailable", "La grabación WASAPI no está disponible.") from error

        # Keep PortAudio initialization, stream control and termination on the same thread.
        with ExitStack() as stack:
            try:
                audio = stack.enter_context(backend.PyAudio())
            except (OSError, RuntimeError) as error:
                raise RecorderError("recordUnavailable", "La grabación WASAPI no está disponible.") from error
            self.devices = _devices(backend, audio)
            if not self.devices["available"]:
                raise RecorderError("recordUnavailable", "La grabación WASAPI no está disponible.")
            streams, channels = [], []
            for source in SOURCES[self.mode]:
                index = self.requested[source]
                if index is None:
                    default = "default_loopback" if source == "loopback" else "default_mic"
                    index = self.devices[default]
                    if index is None and self.devices[source]:
                        index = self.devices[source][0]["id"]
                if not any(item["id"] == index for item in self.devices[source]):
                    raise RecorderError("recordMissingDevice", "El dispositivo de audio solicitado no está disponible.")
                info = audio.get_device_info_by_index(index)
                channel = _Channel(self, backend, info, np)
                stream = audio.open(
                    format=backend.paFloat32, channels=channel.channels, rate=channel.rate,
                    input=True, input_device_index=index, frames_per_buffer=round(channel.rate * 0.02),
                    start=False, stream_callback=channel.callback,
                )
                stack.callback(stream.close)
                streams.append(stream)
                channels.append(channel)

            wav = self.open_wav(stack)
            self.started = monotonic()
            for stream in streams:
                stream.start_stream()
            self.ready.set()
            self.mix(wav, channels, np)

    def open_wav(self, stack):
        self.directory.mkdir(parents=True, exist_ok=True)
        stem = datetime.now().strftime("recording_%Y%m%d_%H%M%S")
        for number in count(1):
            path = self.directory / (f"{stem}.wav" if number == 1 else f"{stem}_{number}.wav")
            try:
                file = path.open("xb")
            except FileExistsError:
                continue
            self.path = path
            stack.enter_context(file)
            wav = stack.enter_context(wave.open(file, "wb"))
            wav.setparams((1, 2, RATE, 0, "NONE", "not compressed"))
            return wav

    def mix(self, wav, channels, np):
        while True:
            # Leave one tick for incoming packets. Missing ranges remain silent.
            deadline = self.started + self.frames / RATE + 2 * TICK
            stopping = self.finished.wait(max(0, deadline - monotonic()))
            if self.callback_failed.is_set():
                raise RecorderError("recordFailed", "Se ha interrumpido la captura de audio.")
            frames = TICK_FRAMES
            if stopping:
                remaining = max(1, round((self.stopped - self.started) * RATE)) - self.frames
                if remaining <= 0:
                    break
                frames = min(frames, remaining)
            mixed = np.zeros(frames, dtype=np.float32)
            for channel in channels:
                channel.mix_into(mixed, self.frames)
            np.clip(mixed, -1.0, 1.0, out=mixed)
            self.level = float(np.sqrt(np.mean(mixed * mixed)))
            wav.writeframesraw((mixed * 32767).astype("<i2").tobytes())
            self.frames += frames

    def stop(self):
        self.stopped = monotonic()
        self.finished.set()
        self.thread.join()


class AudioRecorder:
    def __init__(self, directory, *, load_backend=_load_backend):
        self.directory = Path(directory).resolve()
        self.load_backend = load_backend
        self.lock = Lock()
        self.capture = None
        self.closed = False

    def list_devices(self):
        with self.lock:
            if self.capture and self.capture.thread.is_alive():
                return self.capture.devices
            try:
                backend = self.load_backend()
                with backend.PyAudio() as audio:
                    return _devices(backend, audio)
            except (ImportError, OSError, RuntimeError):
                return _no_devices()

    def start(self, mode="system", loopback_device=None, mic_device=None):
        if not isinstance(mode, str) or mode not in SOURCES:
            raise RecorderError("recordInvalidMode", "Modo de grabación inválido.")
        if any(index is not None and type(index) is not int for index in (loopback_device, mic_device)):
            raise RecorderError("recordMissingDevice", "Identificador de dispositivo inválido.")
        with self.lock:
            if self.closed:
                raise RecorderError("recordUnavailable", "La grabación WASAPI no está disponible.")
            if self.capture and self.capture.thread.is_alive():
                raise RecorderError("recordAlreadyActive", "Ya hay una grabación activa.")
            self.capture = capture = _Capture(
                self.directory, self.load_backend, mode, {"loopback": loopback_device, "microphones": mic_device},
            )
            capture.thread.start()
            capture.ready.wait()
            if capture.error:
                capture.thread.join()
                self.capture = None
                raise capture.error
            return self._status()

    def _status(self):
        capture = self.capture
        recording = bool(capture and capture.thread.is_alive() and not capture.error)
        elapsed = monotonic() - capture.started if recording else capture.frames / RATE if capture else 0.0
        return {
            "recording": recording, "mode": capture.mode if capture else None,
            "elapsed_sec": elapsed, "level": capture.level if recording else 0.0,
            "filename": capture.path.name if capture and capture.path and not capture.error else None,
            "error": str(capture.error) if capture and capture.error else None,
        }

    def status(self):
        with self.lock:
            return self._status()

    def stop(self):
        with self.lock:
            if not self.capture or self.capture.finished.is_set():
                raise RecorderError("recordNotActive", "No hay una grabación activa.")
            capture = self.capture
            capture.stop()
            if capture.error:
                raise capture.error
            if not capture.frames:
                raise RecorderError("recordFailed", "La grabación no contiene muestras.")
            return {
                "audio_path": str(capture.path), "filename": capture.path.name,
                "duration_sec": capture.frames / RATE,
            }

    def close(self):
        with self.lock:
            self.closed = True
            if self.capture and self.capture.thread.is_alive():
                self.capture.stop()
