"""Normalización de archivos de audio y vídeo para los dos motores."""

import math
import os
import re
import shutil
import subprocess
import wave
from pathlib import Path

from scribu import project_root

SAMPLE_RATE = 16_000


def find_ffmpeg(root: Path | None = None) -> str:
    """Resuelve ffmpeg: FFMPEG_BIN -> <Scribu>/bin/ffmpeg.exe -> PATH."""
    ffmpeg_env = os.environ.get("FFMPEG_BIN", "").strip()
    if ffmpeg_env and Path(ffmpeg_env).is_file():
        return ffmpeg_env
    bundled = (root or project_root()) / "bin" / "ffmpeg.exe"
    if bundled.is_file():
        return str(bundled)
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg is None:
        raise FileNotFoundError(
            "FFmpeg no está en bin/ffmpeg.exe ni en PATH. Instálalo o define FFMPEG_BIN."
        )
    return ffmpeg


def parse_timecode(value) -> float | None:
    """Convierte segundos o un código mm:ss / hh:mm:ss en segundos."""
    error = "Indica un tiempo no negativo en segundos, mm:ss o hh:mm:ss."
    if value is None:
        return None
    if type(value) in (int, float):
        try:
            seconds = float(value)
        except OverflowError as exc:
            raise ValueError(error) from exc
    elif isinstance(value, str):
        value = value.strip()
        if not value:
            return None
        parts = value.split(":")
        if not re.fullmatch(r"(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)", parts[-1]):
            raise ValueError(error)
        seconds = float(parts[-1])
        if len(parts) > 1:
            if (
                len(parts) > 3 or seconds >= 60
                or any(not re.fullmatch(r"[0-9]+", part) for part in parts[:-1])
                or (len(parts) == 3 and float(parts[1]) >= 60)
            ):
                raise ValueError(error)
            for index, part in enumerate(reversed(parts[:-1]), 1):
                seconds += float(part) * 60**index
    else:
        raise ValueError(error)
    if not math.isfinite(seconds) or seconds < 0:
        raise ValueError(error)
    return seconds


def parse_trim(start, end):
    """Valida que el recorte tenga duración positiva."""
    start_sec, end_sec = parse_timecode(start), parse_timecode(end)
    if end_sec is not None and end_sec <= (start_sec or 0):
        raise ValueError("Fin debe ser posterior a Inicio.")
    return start_sec, end_sec


def prepare_audio(
    source: Path, destination: Path, enhance_audio: bool = False, *, start_sec=None, end_sec=None,
) -> dict:
    """Convierte la primera pista de audio y devuelve los metadatos del WAV."""
    start_sec, end_sec = parse_trim(start_sec, end_sec)
    ffmpeg = find_ffmpeg()

    command = [ffmpeg, "-nostdin", "-hide_banner", "-loglevel", "error", "-y"]
    if start_sec is not None:
        command.extend(("-ss", f"{start_sec:.6f}"))
    command.extend((
        "-i", str(source), "-map", "0:a:0", "-ac", "1", "-ar", str(SAMPLE_RATE),
        "-c:a", "pcm_s16le",
    ))
    if end_sec is not None:
        command.extend(("-t", f"{end_sec - (start_sec or 0):.6f}"))
    if enhance_audio:
        command.extend(("-af", "highpass=f=80,loudnorm=I=-16:TP=-1.5:LRA=11"))
    command.append(str(destination))
    result = subprocess.run(command, capture_output=True, encoding="utf-8", errors="replace")
    if result.returncode:
        raise RuntimeError(f"FFmpeg terminó con código {result.returncode}:\n{result.stderr.strip()}")

    with wave.open(str(destination), "rb") as wav:
        frames = wav.getnframes()
        sample_rate = wav.getframerate()
    if not frames:
        raise ValueError("La pista de audio está vacía.")
    info = {"duration_sec": frames / sample_rate, "frames": frames, "sample_rate": sample_rate}
    if start_sec is not None or end_sec is not None:
        info["trim"] = {"start_sec": start_sec, "end_sec": end_sec}
    return info
