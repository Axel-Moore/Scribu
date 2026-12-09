"""Diarización de hablantes con Nemotron 3 mediante transcribe.cpp."""

import argparse
import json
import time
from pathlib import Path

from scribu import configure_local_caches, suppress_windows_error_dialogs
from scribu.workers._transcribe_runtime import ensure_gguf_model, read_wav_float32, resolve_backend

suppress_windows_error_dialogs()
configure_local_caches()


def diarize(args):
    model_path, _ = ensure_gguf_model(args.model)
    import transcribe_cpp

    backend = resolve_backend(args.device, transcribe_cpp)
    samples, _ = read_wav_float32(args.audio)
    started = time.perf_counter()
    warnings = []
    if args.speakers > 0:
        warnings.append("Nemotron 3 estima automáticamente el número de hablantes; no permite fijarlo.")
        print(f"Aviso: {warnings[-1]}", flush=True)
    print(f"Cargando Nemotron 3 en {backend}.", flush=True)
    with transcribe_cpp.Model(str(model_path), backend=backend) as model:
        with model.diarize_session() as sess:
            print("Detectando turnos de hablantes.", flush=True)
            segments = sess.run(samples, family=transcribe_cpp.Nemotron3DiarDiarizeOptions(preset=args.preset))
    turns = [
        {"start": seg.t0_ms / 1000.0, "end": seg.t1_ms / 1000.0, "speaker": f"SPEAKER_{seg.speaker_id:02d}"}
        for seg in segments
    ]
    detected = len({turn["speaker"] for turn in turns})
    print(f"Hablantes detectados: {detected}.", flush=True)
    return {
        "model": model_path.stem,
        "engine": "nemotron",
        "device": backend,
        "mode": "standard",
        "requested_speakers": args.speakers,
        "detected_speakers": detected,
        "elapsed_sec": time.perf_counter() - started,
        "turns": turns,
        "warnings": warnings,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("audio", type=Path, help="WAV normalizado por Scribu.")
    parser.add_argument("output", type=Path, help="Ruta del JSON de salida.")
    parser.add_argument("--speakers", type=int, default=0, help="Número de hablantes solicitado (0 = automático).")
    parser.add_argument("--device", choices=("auto", "gpu", "vulkan", "cuda", "cpu"), default="auto")
    parser.add_argument("--model", default="nemotron")
    parser.add_argument("--preset", choices=("default", "very_high_latency"), default="default")
    args = parser.parse_args(argv)
    if args.speakers < 0:
        parser.error("--speakers debe ser mayor o igual que cero.")
    args.output.write_text(json.dumps(diarize(args), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
