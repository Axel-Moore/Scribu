"""Diarización de hablantes con pyannote.audio."""

import argparse
import json
import os
import sys
import time
import warnings
import wave
from pathlib import Path

from scribu import configure_local_caches, models_dir, suppress_windows_error_dialogs

suppress_windows_error_dialogs()
configure_local_caches()

# Scribu siempre entrega el audio en memoria; no necesita el decodificador opcional.
for module in ("torchcodec", "torchcodec.decoders"):
    sys.modules.setdefault(module, None)
warnings.filterwarnings(
    "ignore", message=r"\s*torchcodec is not installed correctly",
    category=UserWarning, module=r"^pyannote\.audio\.core\.io$",
)

DEFAULT_MODEL = "pyannote/speaker-diarization-community-1"
ENV_FILE = Path(__file__).resolve().parents[3] / ".env"
LOCAL_MODEL_DIR = models_dir() / "pyannote-community-1"


def resolve_local_model(model, local_dir=None):
    candidate = Path(model)
    if candidate.is_dir() and (candidate / "config.yaml").is_file():
        return candidate
    if model == DEFAULT_MODEL:
        bundled = local_dir if local_dir is not None else LOCAL_MODEL_DIR
        if (bundled / "config.yaml").is_file():
            return bundled
    return None


def load_hf_token(env_file):
    token = os.environ.get("HF_TOKEN", "").strip()
    if token:
        return token
    try:
        with env_file.open(encoding="utf-8-sig") as file:
            for line in file:
                key, separator, value = line.partition("=")
                if not separator or key.strip() != "HF_TOKEN":
                    continue
                token = value.strip()
                if len(token) >= 2 and token[0] == token[-1] and token[0] in "\"'":
                    token = token[1:-1]
                if token:
                    return token
    except FileNotFoundError:
        pass
    raise RuntimeError("Falta HF_TOKEN. Configúralo en el archivo .env de Scribu.")


def _read_waveform(path):
    import numpy as np
    import torch

    with wave.open(str(path), "rb") as wav:
        sample_rate = wav.getframerate()
        if (wav.getnchannels(), wav.getsampwidth(), sample_rate) != (1, 2, 16000):
            raise ValueError("Se requiere un WAV PCM mono de 16 bits a 16 kHz.")
        samples = np.frombuffer(wav.readframes(wav.getnframes()), dtype="<i2").astype(np.float32)
    samples /= 32768.0
    return {"waveform": torch.from_numpy(samples).unsqueeze(0), "sample_rate": sample_rate}


def diarize(args):
    local_model = resolve_local_model(args.model)
    token = None if local_model is not None else load_hf_token(ENV_FILE)

    import torch
    from pyannote.audio import Pipeline

    started = time.perf_counter()
    device = args.device
    if device == "auto":
        device = "cuda" if torch.cuda.is_available() else "cpu"
    elif device == "cuda" and not torch.cuda.is_available():
        raise RuntimeError("CUDA no está disponible para pyannote.")

    audio = _read_waveform(args.audio)
    if local_model is not None:
        print(f"Cargando {args.model} desde {local_model} en {device} (modo {args.mode}).")
        pipeline = Pipeline.from_pretrained(local_model)
    else:
        print(f"Cargando {args.model} en {device} (modo {args.mode}).")
        pipeline = Pipeline.from_pretrained(args.model, token=token)
    if pipeline is None:
        raise RuntimeError("No se pudo cargar pyannote. Comprueba el modelo local o el HF_TOKEN.")
    pipeline.to(torch.device(device))

    print("Detectando turnos de hablantes.")
    options = {"num_speakers": args.speakers} if args.speakers > 0 else {}
    output = pipeline(audio, **options)
    # Los modelos configurados en modo legacy devuelven directamente una Annotation.
    standard = getattr(output, "speaker_diarization", output)
    annotation = standard
    warnings = []
    if args.mode == "exclusive":
        exclusive = getattr(output, "exclusive_speaker_diarization", None)
        if exclusive is None:
            warnings.append("El modelo no devolvió diarización exclusiva; se usó la estándar.")
            print(f"Aviso: {warnings[-1]}")
        else:
            annotation = exclusive
    turns = [
        {"start": float(segment.start), "end": float(segment.end), "speaker": str(label)}
        for segment, _, label in annotation.itertracks(yield_label=True)
    ]
    detected = len({turn["speaker"] for turn in turns})
    print(f"Hablantes detectados: {detected}.")
    return {
        "model": args.model,
        "engine": "pyannote",
        "device": device,
        "mode": args.mode,
        "requested_speakers": args.speakers,
        "detected_speakers": detected,
        "elapsed_sec": time.perf_counter() - started,
        "turns": turns,
        "warnings": warnings,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("audio", type=Path, help="WAV normalizado por Scribu.")
    parser.add_argument("output", type=Path, help="Ruta del JSON de salida.")
    parser.add_argument("--speakers", type=int, default=0, help="Número de hablantes (0 = automático).")
    parser.add_argument("--mode", choices=("exclusive", "standard"), default="exclusive")
    parser.add_argument("--device", choices=("auto", "cuda", "cpu"), default="auto")
    parser.add_argument("--model", default=DEFAULT_MODEL)
    args = parser.parse_args()
    if args.speakers < 0:
        parser.error("--speakers debe ser mayor o igual que cero.")
    args.output.write_text(json.dumps(diarize(args), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
