"""Transcripción y alineación de palabras con Cohere Transcribe 2.0."""

import argparse
import json
import math
import time
import wave
from bisect import bisect_left, bisect_right
from pathlib import Path

from scribu import configure_local_caches, suppress_windows_error_dialogs
from scribu.audio import SAMPLE_RATE
from scribu.fusion import clean_words

suppress_windows_error_dialogs()
configure_local_caches()

MAX_CHUNK_SECONDS = 34.0
MODELS = {
    "full": "CohereLabs/cohere-transcribe-2.0",
    "nano": "CohereLabs/cohere-transcribe-2.0-nano",
}


def chunk_seconds_arg(value):
    seconds = float(value)
    if not 1 / SAMPLE_RATE <= seconds <= MAX_CHUNK_SECONDS:
        raise argparse.ArgumentTypeError(
            f"Debe abarcar al menos una muestra y no superar {MAX_CHUNK_SECONDS:g} s."
        )
    return seconds


def _silence_gaps(diar_turns, duration_sec):
    speech_end = None
    for turn in sorted(diar_turns, key=lambda turn: turn["start"]):
        start = max(0.0, turn["start"])
        end = min(duration_sec, turn["end"])
        if end <= start:
            continue
        if speech_end is None:
            speech_end = end
            continue
        if start > speech_end:
            gap_duration = start - speech_end
            yield speech_end, start, gap_duration, speech_end + gap_duration / 2
        speech_end = max(speech_end, end)


def _rms_cut(samples_i16, search_start, limit, sample_rate):
    import numpy as np

    window = max(1, round(0.2 * sample_rate))
    if limit - search_start < window:
        return limit
    # Para ventanas del mismo tamaño basta comparar la suma de cuadrados.
    # En caso de empate se prefiere el corte más tardío.
    tail = np.asarray(samples_i16[search_start:limit], dtype=np.float64)
    energy = np.concatenate(([0.0], np.cumsum(tail * tail)))
    window_energy = energy[window:] - energy[:-window]
    quietest = window_energy.size - 1 - int(np.argmin(window_energy[::-1]))
    return search_start + quietest + window // 2


def plan_chunks(
    duration_sec, samples_i16, diar_turns=None, max_chunk_sec=MAX_CHUNK_SECONDS,
    min_chunk_sec=26.0, sample_rate=SAMPLE_RATE,
):
    """Planifica intervalos contiguos en segundos, con cortes sobre muestras."""
    if not math.isfinite(max_chunk_sec) or max_chunk_sec < 1 / sample_rate:
        raise ValueError("La duración máxima del bloque debe abarcar al menos una muestra.")
    total = len(samples_i16)
    if round(duration_sec * sample_rate) != total:
        raise ValueError("La duración del audio no coincide con su número de muestras.")
    if not total:
        return []

    max_samples = int(max_chunk_sec * sample_rate)
    if max_chunk_sec <= min_chunk_sec:
        min_chunk_sec = max_chunk_sec * 0.75
    min_samples = max(0, math.ceil(min_chunk_sec * sample_rate))
    gaps = list(_silence_gaps(diar_turns or (), duration_sec))
    midpoints = [midpoint for _, _, _, midpoint in gaps]

    chunks = []
    cur = 0
    while total - cur > max_samples:
        limit = cur + max_samples
        start_sec = cur / sample_rate
        first = bisect_left(midpoints, start_sec + min_chunk_sec)
        last = bisect_right(midpoints, start_sec + max_chunk_sec)
        if first < last:
            _, _, _, midpoint = max(gaps[first:last], key=lambda gap: gap[2])
            nxt = round(midpoint * sample_rate)
        else:
            nxt = _rms_cut(samples_i16, cur + min_samples, limit, sample_rate)
        nxt = min(limit, max(cur + 1, nxt))
        chunks.append((start_sec, nxt / sample_rate))
        cur = nxt
    chunks.append((cur / sample_rate, duration_sec))
    return chunks


def transcribe(args):
    import numpy as np
    import torch
    from transformers import AutoModelForSpeechSeq2Seq, AutoProcessor

    started = time.perf_counter()
    language = None if args.language.lower() == "auto" else args.language
    model_id = MODELS[args.model]
    device_name = args.device
    if device_name == "auto":
        device_name = "cuda" if torch.cuda.is_available() else "cpu"
    elif device_name == "cuda" and not torch.cuda.is_available():
        raise RuntimeError("CUDA no está disponible para Cohere.")
    device = torch.device(device_name)
    dtype = torch.float32
    if device.type == "cuda":
        dtype = torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16

    diar_turns = None
    if args.diar_json is not None:
        diar_turns = json.loads(args.diar_json.read_text(encoding="utf-8"))["turns"]

    texts, words, unaligned = [], [], []
    with wave.open(str(args.audio), "rb") as wav:
        if (wav.getframerate(), wav.getnchannels(), wav.getsampwidth()) != (SAMPLE_RATE, 1, 2):
            raise ValueError("Cohere requiere un WAV mono PCM de 16 bits a 16 kHz.")
        frames = wav.getnframes()
        if not frames:
            raise ValueError("El WAV está vacío.")
        duration = frames / SAMPLE_RATE
        samples = np.frombuffer(wav.readframes(frames), dtype="<i2")
        if samples.size != frames:
            raise ValueError("El WAV termina antes del número de frames declarado.")
        chunks = plan_chunks(duration, samples, diar_turns, max_chunk_sec=args.chunk_seconds)

        print(f"Cargando {model_id} en {device} ({dtype}).")
        processor = AutoProcessor.from_pretrained(model_id)
        model = AutoModelForSpeechSeq2Seq.from_pretrained(model_id, dtype=dtype).to(device).eval()
        if getattr(model, "generation_config", None) is not None:
            model.generation_config.max_length = None
        for chunk_index, (offset, end) in enumerate(chunks):
            first = round(offset * SAMPLE_RATE)
            last = round(end * SAMPLE_RATE)
            chunk = samples[first:last].astype(np.float32) / 32768.0
            print(f"Transcribiendo bloque {chunk_index + 1}: {offset:.2f}–{end:.2f} s de {duration:.2f} s.")
            inputs = processor.apply_transcription_request(
                chunk, language=language, transcript_mode=args.mode
            ).to(model.device, dtype=model.dtype)
            with torch.inference_mode():
                outputs = model.generate(
                    **inputs, return_alignment_logits=True, max_new_tokens=args.max_new_tokens
                )
            row_texts = processor.decode(outputs.sequences, skip_special_tokens=True)
            if isinstance(row_texts, str):
                row_texts = [row_texts]
            alignment = processor.align_word_timestamps(
                row_texts, outputs.alignment_logits, inputs["attention_mask"],
                language=language, audio_chunk_index=inputs["audio_chunk_index"],
            )[0]
            text = processor.decode(
                outputs.sequences, skip_special_tokens=True, audio_chunk_index=inputs["audio_chunk_index"]
            )[0].strip()
            if text:
                texts.append(text)

            timed, missing = clean_words(alignment["chunks"], offset=offset)
            words.extend(timed)
            missing.extend(alignment["unaligned_words"])
            unaligned.extend({**word, "chunk_index": chunk_index} for word in missing)
            if alignment["alignment_error"]:
                print(f"Aviso de alineación: {alignment['alignment_error']}")
            if missing:
                print(f"Palabras sin tiempos en este bloque: {len(missing)}.")
            del outputs, inputs

    return {
        "model": model_id,
        "language": language,
        "mode": args.mode,
        "device": device_name,
        "duration_sec": duration,
        "chunk_seconds": args.chunk_seconds,
        "chunk_count": len(chunks),
        "chunk_strategy": "diarizen_pauses" if diar_turns else "rms_only",
        "elapsed_sec": time.perf_counter() - started,
        "text": " ".join(texts),
        "words": words,
        "unaligned": unaligned,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("audio", type=Path, help="WAV normalizado por Scribu.")
    parser.add_argument("output", type=Path, help="Ruta del JSON de salida.")
    parser.add_argument("--language", default="es", help="Código de idioma o 'auto'.")
    parser.add_argument("--model", choices=MODELS, default="full")
    parser.add_argument("--mode", choices=("verbatim", "clean"), default="verbatim")
    parser.add_argument("--device", choices=("auto", "cuda", "cpu"), default="auto")
    parser.add_argument(
        "--chunk-seconds", type=chunk_seconds_arg, default=MAX_CHUNK_SECONDS,
        help="Duración máxima por bloque en segundos (por defecto: %(default)g).",
    )
    parser.add_argument("--diar-json", type=Path, default=None, help="Turnos de DiariZen (JSON).")
    parser.add_argument("--max-new-tokens", type=int, default=512)
    args = parser.parse_args()
    if args.max_new_tokens < 1:
        parser.error("--max-new-tokens debe ser positivo.")
    args.output.write_text(json.dumps(transcribe(args), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
