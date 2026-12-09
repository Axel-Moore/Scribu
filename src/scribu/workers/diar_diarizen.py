"""Diarización de hablantes con DiariZen."""

import argparse
import json
import os
import time
from pathlib import Path

from scribu import configure_local_caches, suppress_windows_error_dialogs

suppress_windows_error_dialogs()
configure_local_caches()

DEFAULT_MODEL = "BUT-FIT/diarizen-wavlm-large-s80-md-v2"


def diarize(args):
    device = args.device
    if device == "cpu":
        os.environ["CUDA_VISIBLE_DEVICES"] = "-1"

    import toml
    import torch
    from diarizen.pipelines.inference import DiariZenPipeline
    from huggingface_hub import hf_hub_download, snapshot_download

    started = time.perf_counter()
    if device == "auto":
        device = "cuda" if torch.cuda.is_available() else "cpu"
    elif device == "cuda" and not torch.cuda.is_available():
        raise RuntimeError("CUDA no está disponible para DiariZen.")

    clustering = args.clustering
    if clustering == "auto":
        clustering = "ahc" if args.speakers else "vbx"

    warnings = []
    if clustering == "vbx" and args.speakers:
        warnings.append(
            f"VBx ignora el recuento global solicitado ({args.speakers}); "
            "solo se limita el máximo de hablantes simultáneos por frame."
        )
        print(f"Aviso: {warnings[-1]}")

    print(f"Cargando {args.model} en {device} con clustering {clustering}.")
    hub = Path(snapshot_download(repo_id=args.model))
    config = toml.load(str(hub / "config.toml"))
    options = config["clustering"]["args"]
    if clustering == "ahc":
        options["method"] = "AgglomerativeClustering"
        # El TOML de VBx no incluye este parámetro; se usa el valor del CLI de DiariZen.
        options.setdefault("min_cluster_size", 13)
        if args.speakers:
            options.update(min_speakers=args.speakers, max_speakers=args.speakers)
    else:
        options["method"] = "VBxClustering"
        if args.speakers:
            options["max_speakers"] = args.speakers

    embedding = hf_hub_download(
        repo_id="pyannote/wespeaker-voxceleb-resnet34-LM", filename="pytorch_model.bin"
    )
    pipeline = DiariZenPipeline(hub, embedding, config_parse=config)
    print("Detectando turnos de hablantes.")
    annotation = pipeline(str(args.audio))
    turns = [
        {"start": float(segment.start), "end": float(segment.end), "speaker": str(label)}
        for segment, _, label in annotation.itertracks(yield_label=True)
    ]
    detected = len({turn["speaker"] for turn in turns})
    print(f"Hablantes detectados: {detected}.")
    return {
        "model": args.model,
        "device": device,
        "clustering": clustering,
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
    parser.add_argument("--clustering", choices=("auto", "vbx", "ahc"), default="auto")
    parser.add_argument("--device", choices=("auto", "cuda", "cpu"), default="auto")
    parser.add_argument("--model", default=DEFAULT_MODEL)
    args = parser.parse_args()
    if args.speakers < 0:
        parser.error("--speakers debe ser mayor o igual que cero.")
    args.output.write_text(json.dumps(diarize(args), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
