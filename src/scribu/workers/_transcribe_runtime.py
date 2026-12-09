"""Modelos GGUF y audio de entrada para los workers de transcribe.cpp."""

import os
import tempfile
import wave
from pathlib import Path
from urllib.request import Request, urlopen

import numpy as np

from scribu import models_dir


GGUF_MODELS = {
    "q8": (
        "cohere-transcribe-2.0-Q8_0.gguf",
        "https://huggingface.co/handy-computer/cohere-transcribe-2.0-gguf/resolve/main/cohere-transcribe-2.0-Q8_0.gguf",
        "Cohere 2 Q8",
    ),
    "bf16": (
        "cohere-transcribe-2.0-BF16.gguf",
        "https://huggingface.co/handy-computer/cohere-transcribe-2.0-gguf/resolve/main/cohere-transcribe-2.0-BF16.gguf",
        "Cohere 2 BF16",
    ),
    "nano": (
        "cohere-transcribe-2.0-nano-Q8_0.gguf",
        "https://huggingface.co/handy-computer/cohere-transcribe-2.0-nano-gguf/resolve/main/cohere-transcribe-2.0-nano-Q8_0.gguf",
        "Cohere 2 Nano",
    ),
    "nemotron": (
        "Nemotron-3-Diarization-Q8_0.gguf",
        "https://huggingface.co/handy-computer/Nemotron-3-Diarization-gguf/resolve/main/Nemotron-3-Diarization-Q8_0.gguf",
        "Nemotron 3",
    ),
}
GGUF_MODELS["full"] = GGUF_MODELS["bf16"]
MIB = 1024 * 1024


def gguf_dir(root=None) -> Path:
    return models_dir(root) / "gguf"


def ensure_gguf_model(key: str, *, root=None) -> tuple[Path, str]:
    path = Path(key)
    if path.is_file():
        return path, path.stem
    try:
        filename, url, label = GGUF_MODELS[key]
    except KeyError:
        raise ValueError(f"No se reconoce el modelo GGUF o no existe el archivo: {key}") from None
    target = gguf_dir(root) / filename
    if target.is_file() and target.stat().st_size > 0:
        return target, label
    target.parent.mkdir(parents=True, exist_ok=True)

    part = target.with_suffix(".gguf.part")
    try:
        output = part.open("xb")
    except FileExistsError:
        # Otra ejecución puede estar descargando el mismo modelo.
        output = tempfile.NamedTemporaryFile(
            dir=target.parent, prefix=f"{filename}.", suffix=".part", delete=False,
        )
        part = Path(output.name)

    try:
        with output, urlopen(Request(url, headers={"User-Agent": "Scribu/0.1"})) as response:
            total = int(response.headers.get("Content-Length", 0))
            total_mb = f"{total / MIB:.1f}" if total else "?"
            print(f"Descargando modelo {label}: 0 % (0.0/{total_mb} MB)", flush=True)
            downloaded = last_pct = 0
            while block := response.read(MIB):
                output.write(block)
                downloaded += len(block)
                if total:
                    pct = min(99, downloaded * 100 // total)
                    if pct >= last_pct + 2:
                        print(f"Descargando modelo {label}: {pct} % "
                              f"({downloaded / MIB:.1f}/{total_mb} MB)", flush=True)
                        last_pct = pct
            if not downloaded or (total and downloaded != total):
                raise OSError(f"Descarga incompleta del modelo {label}.")
        try:
            if not target.is_file() or target.stat().st_size == 0:
                os.replace(part, target)
                part = None
        except PermissionError:
            # En Windows, otro worker puede haber publicado y mapeado el archivo.
            if not target.is_file() or target.stat().st_size == 0:
                raise
        print(f"Descargando modelo {label}: 100 % "
              f"({downloaded / MIB:.1f}/{(total or downloaded) / MIB:.1f} MB)", flush=True)
    finally:
        if part is not None:
            part.unlink(missing_ok=True)
    return target, label


def read_wav_float32(path: Path) -> tuple[np.ndarray, float]:
    with wave.open(str(path), "rb") as wav:
        sample_rate = wav.getframerate()
        if (wav.getnchannels(), wav.getsampwidth(), sample_rate) != (1, 2, 16000):
            raise ValueError("Se requiere un WAV PCM mono de 16 bits a 16 kHz.")
        samples = np.frombuffer(wav.readframes(wav.getnframes()), dtype="<i2").astype(np.float32)
    samples /= 32768.0
    return samples, samples.size / sample_rate


def resolve_backend(device: str, transcribe_cpp_module) -> str:
    if device == "cpu":
        return "cpu"
    if device not in ("auto", "gpu", "vulkan", "cuda"):
        raise ValueError(f"Dispositivo inválido: {device}")
    if "vulkan" in [backend.kind for backend in transcribe_cpp_module.backends()]:
        return "vulkan"
    if device == "auto":
        return "cpu"
    raise RuntimeError("No hay una GPU compatible con Vulkan disponible.")
