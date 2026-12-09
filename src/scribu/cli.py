"""Transcribe y diariza archivos locales, o vuelve a exportar una ejecución."""

import argparse
import json
import math
import os
import re
import subprocess
import sys
import wave
from datetime import datetime
from pathlib import Path

from scribu import configure_local_caches
from scribu.audio import parse_trim, prepare_audio
from scribu.fusion import MIN_SPEAKER_SEC, export_results, reexport_from_dir
from scribu.workers.asr_cohere import MAX_CHUNK_SECONDS, chunk_seconds_arg

ROOT = Path(__file__).resolve().parents[2]
configure_local_caches(ROOT)


def _speaker_map(value):
    names = {}
    for pair in value.split(","):
        alias, separator, name = pair.partition("=")
        alias, name = alias.strip(), name.strip()
        if not separator or not alias or not name or alias in names or "\n" in name or "\r" in name:
            raise argparse.ArgumentTypeError('Indica pares únicos como "Persona 1=Juan,Persona 2=Ana".')
        names[alias] = name
    return names


def _new_run(out_dir, stem):
    out_dir.mkdir(parents=True, exist_ok=True)
    name = f"{stem}_{datetime.now():%Y%m%d_%H%M%S}"
    run_dir = out_dir / name
    suffix = 1
    while True:
        try:
            run_dir.mkdir()
            return run_dir
        except FileExistsError:
            suffix += 1
            run_dir = out_dir / f"{name}_{suffix}"


def _log(message, log):
    log.write(message + "\n")
    print(message, flush=True)


def _run_worker(python, worker, audio, output, options, log):
    command = [str(python), "-u", "-m", worker, str(audio), str(output), *options]
    env = {
        **os.environ,
        "PYTHONPATH": str(ROOT / "src"),
        "PYTHONUTF8": "1",
        "PYTHONIOENCODING": "utf-8",
    }
    _log(f"Ejecutando {worker}: {output.name}.", log)
    with subprocess.Popen(
        command, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT, encoding="utf-8", errors="replace",
    ) as process:
        try:
            for line in process.stdout:
                _log(line.rstrip("\n"), log)
        except KeyboardInterrupt:
            process.terminate()
            raise
        code = process.wait()
    if code:
        raise RuntimeError(f"{worker} terminó con código {code}.")
    return json.loads(output.read_text(encoding="utf-8"))


def _run_pipeline(args):
    source = args.audio.resolve(strict=True)
    if not source.is_file():
        raise ValueError(f"No es un archivo: {source}")
    asr_python = ROOT / ".envs" / "asr" / "python.exe"
    diar_python = ROOT / ".envs" / "diar" / "python.exe"
    required_pythons = [asr_python]
    if not args.no_diarize and args.diarizer == "diarizen":
        required_pythons.append(diar_python)
    for python in required_pythons:
        if not python.is_file():
            raise FileNotFoundError(f"No se encuentra el intérprete local: {python}")

    title = args.title.strip() if args.title else ""
    prefix = source.stem
    if title:
        prefix = re.sub(r"[^\w-]+", "-", title)[:100].strip("-_") or "sesion"
    run_dir = _new_run(args.out.resolve(), prefix)
    audio = run_dir / "audio.wav"
    with (run_dir / "registro.log").open("w", encoding="utf-8", buffering=1) as log:
        try:
            _log(f"Carpeta de resultados: {run_dir}", log)
            enhancement = "activada" if args.enhance_audio else "desactivada"
            _log(f"Preparando audio: {source} (mejora de audio {enhancement}).", log)
            info = prepare_audio(
                source, audio, enhance_audio=args.enhance_audio, start_sec=args.start, end_sec=args.end,
            )
            _log(f"Audio preparado: {info['duration_sec']:.2f} s, {info['sample_rate']} Hz.", log)
            diar = None
            # Los workers PyTorch usan CUDA para la selección explícita de GPU.
            torch_device = "cuda" if args.device in ("gpu", "vulkan") else args.device
            if not args.no_diarize:
                diar_json = run_dir / "diar.json"
                diar_device = args.device if args.diarizer == "nemotron" else torch_device
                diar_options = ["--speakers", str(args.speakers), "--device", diar_device]
                if args.diarizer == "nemotron":
                    python, worker = asr_python, "scribu.workers.diar_nemotron"
                elif args.diarizer == "pyannote":
                    python, worker = asr_python, "scribu.workers.diar_pyannote"
                    diar_options.extend(("--mode", args.pyannote_mode))
                else:
                    python, worker = diar_python, "scribu.workers.diar_diarizen"
                    diar_options.extend(("--clustering", args.clustering))
                diar = _run_worker(python, worker, audio, diar_json, diar_options, log)
            model, device = args.model, args.device
            asr_worker = "scribu.workers.asr_transcribe_cpp"
            if args.asr_engine == "pytorch":
                model = "full" if model in ("q8", "bf16") else model
                device = torch_device
                asr_worker = "scribu.workers.asr_cohere"
            asr_options = [
                "--language", args.language, "--model", model, "--mode", args.mode, "--device", device,
            ]
            if args.asr_engine == "pytorch":
                asr_options.extend(("--chunk-seconds", str(args.chunk_seconds)))
                if not args.no_diarize:
                    asr_options.extend(("--diar-json", str(diar_json)))
            asr = _run_worker(
                asr_python, asr_worker, audio, run_dir / "asr.json", asr_options, log,
            )
            export_results(
                run_dir, asr, diar, source, min_speaker_sec=args.min_speaker_sec,
                title=title, trim=info.get("trim"),
            )
            _log("Exportación completada.", log)
        except Exception as error:
            log.write(f"Error: {error}\n")
            raise
        except KeyboardInterrupt:
            log.write("Operación interrumpida.\n")
            raise


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("audio", nargs="?", type=Path, help="Archivo de audio o vídeo.")
    mode.add_argument("--refuse", type=Path, metavar="CARPETA", help="Reexportar sin cargar los motores.")
    parser.add_argument("--out", type=Path, default=Path("output"), help="Directorio de salidas (output).")
    parser.add_argument("--title", help="Nombre de la sesión.")
    parser.add_argument("--start", help="Inicio del recorte en hh:mm:ss, mm:ss o segundos.")
    parser.add_argument("--end", help="Fin del recorte en hh:mm:ss, mm:ss o segundos.")
    parser.add_argument("--language", default="es", help="Código de idioma o 'auto'.")
    parser.add_argument("--speakers", type=int, default=0, help="Número de hablantes (0 = automático).")
    parser.add_argument("--no-diarize", action="store_true", help="Solo transcribir, sin identificar hablantes.")
    parser.add_argument("--diarizer", choices=("nemotron", "pyannote", "diarizen"), default="nemotron")
    parser.add_argument("--pyannote-mode", choices=("exclusive", "standard"), default="exclusive")
    parser.add_argument(
        "--min-speaker-sec", type=float, default=MIN_SPEAKER_SEC,
        help="Umbral en segundos para filtrar hablantes automáticos residuales (por defecto: %(default)s; 0 lo desactiva).",
    )
    parser.add_argument("--clustering", choices=("auto", "vbx", "ahc"), default="auto")
    parser.add_argument("--asr-engine", choices=("transcribe_cpp", "pytorch"), default="transcribe_cpp")
    parser.add_argument("--model", choices=("q8", "bf16", "full", "nano"), default="q8")
    parser.add_argument("--mode", choices=("verbatim", "clean"), default="verbatim")
    parser.add_argument("--device", choices=("auto", "gpu", "vulkan", "cuda", "cpu"), default="auto")
    parser.add_argument(
        "--enhance-audio", action="store_true",
        help="Aplica filtro paso-alto 80 Hz y normalización loudnorm (útil en micros ruidosos o bajos).",
    )
    parser.add_argument(
        "--chunk-seconds", type=chunk_seconds_arg, default=MAX_CHUNK_SECONDS,
        help="Duración máxima por bloque en PyTorch, en segundos (por defecto: %(default)g).",
    )
    parser.add_argument("--rename", type=_speaker_map, metavar="MAPA", help="Renombrar al reexportar.")
    args = parser.parse_args(argv)
    if args.rename and args.refuse is None:
        parser.error("--rename requiere --refuse.")
    if args.speakers < 0:
        parser.error("--speakers debe ser mayor o igual que cero.")
    if not math.isfinite(args.min_speaker_sec) or args.min_speaker_sec < 0:
        parser.error("--min-speaker-sec debe ser finito y mayor o igual que cero.")
    try:
        args.start, args.end = parse_trim(args.start, args.end)
    except ValueError as error:
        parser.error(str(error))

    try:
        if args.refuse is None:
            _run_pipeline(args)
        else:
            reexport_from_dir(
                args.refuse, speaker_map=args.rename, min_speaker_sec=args.min_speaker_sec,
            )
            print(f"Resultados reexportados en: {args.refuse.resolve()}")
    except (OSError, RuntimeError, ValueError, wave.Error) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("Operación interrumpida.", file=sys.stderr)
        return 130
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
