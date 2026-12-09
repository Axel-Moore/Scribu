"""Transcripción de audio con Cohere Transcribe 2 mediante transcribe.cpp."""

import argparse
import json
import time
from pathlib import Path

from scribu import configure_local_caches, suppress_windows_error_dialogs
from scribu.workers._transcribe_runtime import ensure_gguf_model, read_wav_float32, resolve_backend

suppress_windows_error_dialogs()
configure_local_caches()


def transcribe(args):
    model_path, label = ensure_gguf_model(args.model)
    import transcribe_cpp

    backend = resolve_backend(args.device, transcribe_cpp)
    samples, duration_sec = read_wav_float32(args.audio)
    started = time.perf_counter()
    print(f"Cargando {label} en {backend}.", flush=True)
    with transcribe_cpp.Model(str(model_path), backend=backend) as model:
        with model.session() as sess:
            print(f"Transcribiendo audio con {label}.", flush=True)
            result = sess.run(
                samples, language=None if args.language == "auto" else args.language,
                timestamps="word", transcript_style=args.mode,
            )
    words = [
        {"text": word.text.strip(), "start": word.t0_ms / 1000.0, "end": word.t1_ms / 1000.0}
        for word in result.words if word.text.strip()
    ]
    return {
        "model": model_path.stem,
        "engine": "transcribe_cpp",
        "device": backend,
        "language": args.language,
        "mode": args.mode,
        "duration_sec": duration_sec,
        "elapsed_sec": time.perf_counter() - started,
        "text": result.text.strip(),
        "words": words,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("audio", type=Path, help="WAV normalizado por Scribu.")
    parser.add_argument("output", type=Path, help="Ruta del JSON de salida.")
    parser.add_argument("--language", default="es")
    parser.add_argument("--model", default="q8", help="q8, bf16, full, nano o ruta a un GGUF.")
    parser.add_argument("--mode", choices=("verbatim", "clean"), default="verbatim")
    parser.add_argument("--device", choices=("auto", "gpu", "vulkan", "cuda", "cpu"), default="auto")
    parser.add_argument("--diar-json", type=Path, help="Aceptado por compatibilidad.")
    args = parser.parse_args(argv)
    args.output.write_text(json.dumps(transcribe(args), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
