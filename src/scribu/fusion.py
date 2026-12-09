"""Combina tiempos de palabras y turnos, y exporta la transcripción sin GPU."""

import json
import math
import re
import tempfile
from pathlib import Path

AMBIGUOUS = "DUDOSO"
UNASSIGNED = "SIN_ASIGNAR"
MIN_SPEAKER_SEC = 2.0
MIN_SPEAKER_RATIO = 0.015
FILTERED_SPEAKER_PROXIMITY_SEC = 0.6
PROXIMITY_TIE_SEC = 0.02
SMOOTHING_GAP_SEC = 0.4
TURN_JOIN_GAP_SEC = 0.35
BACKCHANNEL_MAX_SEC = 2.0
DOMINANCE_RATIO = 2.0
CONTEXT_GAP_SEC = 0.6
CONTEXT_ONE_SIDE_SEC = 0.35
TIME_EPSILON = 1e-9


def clean_words(chunks, offset=0.0):
    """Separa palabras válidas y sin tiempo; desplaza solo las válidas."""
    words, unaligned = [], []
    for index, chunk in enumerate(chunks):
        text = chunk["text"].strip()
        if not text:
            continue
        timestamp = chunk.get("timestamp", (chunk.get("start"), chunk.get("end")))
        if timestamp is not None:
            start, end = timestamp
            if (
                isinstance(start, (int, float))
                and isinstance(end, (int, float))
                and math.isfinite(start)
                and math.isfinite(end)
                and 0 <= start <= end
            ):
                words.append({"text": text, "start": start + offset, "end": end + offset})
                continue
        unaligned.append({"text": text, "index": index})
    return words, unaligned


def _turn_groups(turns, gap):
    """Agrupa turnos del mismo hablante por cercanía, sin cambiar sus tiempos."""
    by_speaker = {}
    for turn in sorted(turns, key=lambda turn: turn["start"]):
        by_speaker.setdefault(turn["speaker"], []).append(turn)
    for speaker_turns in by_speaker.values():
        group = []
        end = -math.inf
        for turn in speaker_turns:
            if group and turn["start"] - end >= gap - TIME_EPSILON:
                yield group, end - group[0]["start"]
                group = []
            end = max(end, turn["end"]) if group else turn["end"]
            group.append(turn)
        if group:
            yield group, end - group[0]["start"]


def _filter_speakers(diar, min_speaker_sec, min_speaker_ratio):
    turns = diar["turns"]
    if not min_speaker_sec or diar.get("requested_speakers", 0) != 0:
        return turns, []
    durations = {}
    for group, duration in _turn_groups(turns, gap=0.0):
        speaker = group[0]["speaker"]
        durations[speaker] = durations.get(speaker, 0.0) + duration
    if len(durations) < 2:
        return turns, []
    total = sum(durations.values())
    filtered = {
        speaker for speaker, duration in durations.items()
        if duration < min_speaker_sec and duration < min_speaker_ratio * total
    }
    return [turn for turn in turns if turn["speaker"] not in filtered], sorted(filtered)


def assign_speakers(words, turns, ambiguity_ratio=0.75, proximity_tolerance=0.25, smooth_isolated=True):
    """Devuelve copias cronológicas de las palabras con hablante y método."""
    turns = sorted(
        ({**turn, "envelope_duration": duration}
         for group, duration in _turn_groups(turns, TURN_JOIN_GAP_SEC) for turn in group),
        key=lambda turn: turn["start"],
    )
    assigned = []
    active = []
    cursor = 0
    for word in sorted(words, key=lambda word: word["start"]):
        start, end = word["start"], word["end"]
        earliest = start - proximity_tolerance - TIME_EPSILON
        latest = end + proximity_tolerance + TIME_EPSILON
        while cursor < len(turns) and turns[cursor]["start"] <= latest:
            active.append(turns[cursor])
            cursor += 1
        active = [turn for turn in active if turn["end"] >= earliest]
        speaker, method, overlapping = _best_speaker(start, end, active, latest, ambiguity_ratio)
        entry = {
            **word,
            "speaker": speaker,
            "assigned_by": method,
            "review": speaker in (AMBIGUOUS, UNASSIGNED),
        }
        if len(overlapping) > 1:
            entry.update(overlap=True, overlap_speakers=overlapping)
            if speaker == AMBIGUOUS:
                entry["candidates"] = overlapping
        assigned.append(entry)

    _resolve_overlap_context(assigned)
    if smooth_isolated:
        for before, word, after in zip(assigned, assigned[1:], assigned[2:]):
            speaker = before["speaker"]
            if (
                word["speaker"] == UNASSIGNED
                and speaker == after["speaker"]
                and speaker not in (AMBIGUOUS, UNASSIGNED)
                and word["start"] - before["end"] <= SMOOTHING_GAP_SEC + TIME_EPSILON
                and after["start"] - word["end"] <= SMOOTHING_GAP_SEC + TIME_EPSILON
            ):
                word.update(speaker=speaker, assigned_by="smoothed", review=False)
    return assigned


def _recover_filtered_words(words, turns, residual_turns):
    # Amplía la proximidad solo si un turno eliminado cubría la palabra.
    orphaned = [
        word for word in words
        if word["speaker"] == UNASSIGNED and any(
            min(word["end"], turn["end"]) > max(word["start"], turn["start"])
            for turn in residual_turns
        )
    ]
    if orphaned:
        recovered = assign_speakers(
            orphaned, turns, proximity_tolerance=FILTERED_SPEAKER_PROXIMITY_SEC,
            smooth_isolated=False,
        )
        for word, assignment in zip(orphaned, recovered):
            word.update(assignment)


def _best_speaker(start, end, turns, latest, ambiguity_ratio):
    overlap = {}
    envelopes = {}
    covered_until = {}
    nearest = {}
    for turn in turns:
        if turn["start"] > latest:
            break
        speaker = turn["speaker"]
        left, right = max(start, turn["start"]), min(end, turn["end"])
        if left < right:
            # Varios turnos del mismo hablante cuentan una sola vez por instante.
            uncovered = max(left, covered_until.get(speaker, left))
            overlap[speaker] = overlap.get(speaker, 0.0) + max(0.0, right - uncovered)
            covered_until[speaker] = max(uncovered, right)
            envelopes[speaker] = max(envelopes.get(speaker, 0.0), turn["envelope_duration"])
        else:
            distance = max(turn["start"] - end, start - turn["end"], 0.0)
            nearest[speaker] = min(distance, nearest.get(speaker, math.inf))

    if overlap:
        ranking = sorted(overlap, key=overlap.get, reverse=True)
        first = ranking[0]
        if len(ranking) > 1 and overlap[ranking[1]] + TIME_EPSILON >= overlap[first] * ambiguity_ratio:
            dominant, runner_up, *_ = sorted(envelopes, key=envelopes.get, reverse=True)
            if (
                envelopes[runner_up] <= BACKCHANNEL_MAX_SEC + TIME_EPSILON
                and envelopes[dominant] + TIME_EPSILON >= DOMINANCE_RATIO * envelopes[runner_up]
            ):
                return dominant, "overlap_dominant", ranking
            return AMBIGUOUS, "overlap", ranking
        return first, "overlap", ranking
    if nearest:
        ranking = sorted(nearest, key=nearest.get)
        first = ranking[0]
        if len(ranking) > 1 and nearest[ranking[1]] - nearest[first] <= PROXIMITY_TIE_SEC + TIME_EPSILON:
            return AMBIGUOUS, "proximity", []
        return first, "proximity", []
    return UNASSIGNED, None, []


def _resolve_overlap_context(words):
    # Fija las anclas de la primera pasada para que el contexto no se propague en cadena.
    anchors = [-1, *(index for index, word in enumerate(words) if not word["review"]), len(words)]
    for left, right in zip(anchors, anchors[1:]):
        before = words[left] if left >= 0 else None
        after = words[right] if right < len(words) else None
        for index in range(left + 1, right):
            word = words[index]
            if "candidates" not in word:
                continue
            speaker = _context_speaker(word, before, after)
            if speaker is not None:
                word.update(speaker=speaker, assigned_by="overlap_context", review=False)


def _context_speaker(word, before, after):
    left_gap = word["start"] - before["end"] if before else math.inf
    right_gap = after["start"] - word["end"] if after else math.inf
    left = before["speaker"] if left_gap <= CONTEXT_GAP_SEC + TIME_EPSILON else None
    right = after["speaker"] if right_gap <= CONTEXT_GAP_SEC + TIME_EPSILON else None
    candidates = word["candidates"]
    if left == right and left in candidates:
        return left
    if left is not None and before["text"].rstrip("»”’\"')]}").endswith((".", "?", "!", "…")):
        return None
    nearby = {
        speaker for speaker, gap in ((left, left_gap), (right, right_gap))
        if gap <= CONTEXT_ONE_SIDE_SEC + TIME_EPSILON and speaker in candidates
    }
    if len(nearby) == 1:
        return nearby.pop()
    return None


def join_words(words):
    """Compone texto sin espacios junto a la puntuación española."""
    text = " ".join(word["text"].strip() for word in words)
    text = re.sub(r"\s+([,.;:!?…)\]»])", r"\1", text)
    return re.sub(r"([¿¡(\[«])\s+", r"\1", text).strip()


def group_segments(words, gap=1.5, max_duration=30.0):
    """Agrupa palabras consecutivas del mismo hablante en bloques legibles."""
    segments = []
    current = []
    end = 0.0
    for word in words:
        if current and (
            word["speaker"] != current[0]["speaker"]
            or word["start"] - end > gap
            or word["end"] - current[0]["start"] > max_duration
        ):
            segments.append(_segment(current, end))
            current = []
        end = max(end, word["end"]) if current else word["end"]
        current.append(word)
    if current:
        segments.append(_segment(current, end))
    return segments


def _segment(words, end):
    return {
        "start": words[0]["start"],
        "end": end,
        "speaker": words[0]["speaker"],
        "review": any(word["review"] for word in words),
        "overlap": any(word.get("overlap") for word in words),
        "text": join_words(words),
    }


def _transcript_stats(words, segments, speakers):
    return {
        "words": len(words),
        "segments": len(segments),
        "speakers": len(speakers),
        "dudoso_words": sum(word.get("speaker_id") is None and word["speaker"] == AMBIGUOUS for word in words),
        "unassigned_words": sum(word.get("speaker_id") is None and word["speaker"] == UNASSIGNED for word in words),
        "overlap_words": sum(bool(word.get("overlap")) for word in words),
        "review_words": sum(bool(word.get("review")) for word in words),
    }


def _word_speaker(entry):
    speaker_id = entry.get("original_speaker_id", entry.get("speaker_id"))
    speaker = entry.get("original_speaker", entry["speaker"])
    return speaker_id, speaker if speaker_id is None else None


def merge_segment_with_previous(data, index):
    """Une dos intervenciones consecutivas y actualiza sus palabras en el sitio."""
    segments = data["segments"]
    if type(index) is not int or not 1 <= index < len(segments):
        raise ValueError("Selecciona una intervención que tenga otra anterior.")
    previous, current = segments[index - 1:index + 1]
    start = previous["start"]
    end = max(previous["end"], current["end"])
    tolerance = 0.000001
    owners = {
        word_index: i
        for i, segment in enumerate(segments)
        for word_index in segment.get("word_indices", ())
    }
    candidates = sorted(
        (i for i, segment in enumerate(segments)
         if "word_indices" not in segment
         and segment["start"] <= end + tolerance and segment["end"] >= start - tolerance),
        key=lambda i: (segments[i]["start"], i),
        reverse=True,
    )
    word_indices = []
    for word_index, word in enumerate(data["words"]):
        if word["start"] < start - tolerance or word["end"] > end + tolerance:
            continue
        owner = owners.get(word_index)
        if owner is None:
            # Igual que el visor: entre rangos solapados, prefiere el hablante original.
            covering = [
                i for i in candidates
                if segments[i]["start"] <= word["start"] + tolerance
                and segments[i]["end"] + tolerance >= word["end"]
            ]
            word_speaker = _word_speaker(word)
            owner = next(
                (i for i in covering if _word_speaker(segments[i]) == word_speaker),
                covering[0] if covering else None,
            )
        if owner in (index - 1, index):
            word.update(speaker=previous["speaker"], speaker_id=previous.get("speaker_id"))
            word_indices.append(word_index)

    previous.update(
        end=end,
        text=" ".join(text for segment in (previous, current) if (text := segment["text"].strip())),
        overlap=bool(previous.get("overlap") or current.get("overlap")),
        review=bool(previous.get("review") or current.get("review")),
        # Tras la fusión, el intervalo y el hablante ya no bastan para distinguir solapamientos.
        word_indices=word_indices,
    )
    previous.pop("original_speaker_id", None)
    previous.pop("original_speaker", None)
    del segments[index]
    speakers = data.get("speaker_names", data.get("speakers", {}))
    data["stats"] = _transcript_stats(data["words"], segments, speakers)
    return data


def _format_milliseconds(milliseconds, separator):
    seconds, millis = divmod(milliseconds, 1000)
    minutes, seconds = divmod(seconds, 60)
    hours, minutes = divmod(minutes, 60)
    return f"{hours:02}:{minutes:02}:{seconds:02}{separator}{millis:03}"


def export_results(
    out_dir, asr, diar, source, speaker_map=None, *,
    min_speaker_sec=MIN_SPEAKER_SEC, min_speaker_ratio=MIN_SPEAKER_RATIO, title=None, trim=None,
):
    """Genera los cinco formatos; los nombres se aplican sobre «Persona N»."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    diarization_enabled = diar is not None and not diar.get("disabled", False)
    turns, filtered_speakers = (
        _filter_speakers(diar, min_speaker_sec, min_speaker_ratio) if diarization_enabled else ([], [])
    )
    speaker_ids = dict.fromkeys(turn["speaker"] for turn in sorted(
        turns, key=lambda turn: (turn["start"], turn["speaker"])
    ))
    speaker_map = speaker_map or {}
    speakers = {}
    for index, speaker_id in enumerate(speaker_ids, 1):
        alias = f"Persona {index}"
        speakers[speaker_id] = speaker_map.get(alias, alias)

    words, missing = clean_words(asr["words"])
    if diarization_enabled:
        words = assign_speakers(words, turns)
        if filtered_speakers:
            residual_turns = [turn for turn in diar["turns"] if turn["speaker"] in filtered_speakers]
            _recover_filtered_words(words, turns, residual_turns)
    else:
        words.sort(key=lambda word: word["start"])
        for word in words:
            word.update(speaker="", assigned_by="no_diarization", review=False, overlap=False)
    # Se agrupa por ID para que dos hablantes con el mismo nombre sigan separados.
    segments = group_segments(words)
    for entry in words + segments:
        speaker_id = entry["speaker"]
        entry["speaker_id"] = speaker_id if speaker_id in speakers else None
        entry["speaker"] = speakers.get(speaker_id, speaker_id)

    data = {
        "source": str(source),
        "asr": {key: value for key, value in asr.items() if key not in {"words", "text", "unaligned"}},
        "diar": diar,
        "diarization_enabled": diarization_enabled,
        "speakers": speakers if diarization_enabled else [],
        "speaker_names": speakers,
        "filtered_speakers": filtered_speakers,
        "stats": _transcript_stats(words, segments, speakers),
        "original_text": asr["text"],
        "words": words,
        "segments": segments,
        "unaligned": [*asr.get("unaligned", []), *missing],
    }
    if title:
        data["title"] = title
    if trim is not None:
        data["trim"] = trim
    export_transcript(out_dir, data, include_original=True)


def render_txt(data, include_timestamps: bool = True, include_review: bool = True):
    """Formatea una transcripción fusionada como texto plano."""
    blocks = []
    for segment in data["segments"]:
        prefix = ""
        if include_timestamps:
            start = _format_milliseconds(round(segment["start"] * 1000), ".")
            prefix = f"[{start}] "
        speaker = segment["speaker"]
        review = " [revisar]" if include_review and segment["review"] else ""
        if speaker:
            prefix += f"{speaker}{review}: "
        elif review:
            prefix += f"{review.strip()} "
        blocks.append(prefix + segment["text"])
    return "\n\n".join(blocks) if blocks else data["original_text"]


def render_md(data, include_timestamps: bool = True, include_review: bool = True):
    """Formatea una transcripción fusionada como Markdown."""
    blocks = []
    for segment in data["segments"]:
        speaker = segment["speaker"]
        heading = [f"**{speaker}**"] if speaker else []
        if include_timestamps:
            start = _format_milliseconds(round(segment["start"] * 1000), ".")
            heading.append(f"({start})" if speaker else f"[{start}]")
        if include_review and segment["review"]:
            heading.append("[revisar]")
        text = segment["text"]
        if heading:
            separator = "\n\n" if speaker else " "
            text = " ".join(heading) + separator + text
        blocks.append(text)
    return "# Transcripción\n\n" + ("\n\n".join(blocks) if blocks else data["original_text"])


def export_transcript(out_dir, data, *, include_original=False):
    """Escribe los formatos editables a partir de una transcripción ya fusionada."""
    out_dir = Path(out_dir)
    original = data["original_text"]
    cues = []
    for index, segment in enumerate(data["segments"], 1):
        start_ms = round(segment["start"] * 1000)
        end_ms = max(start_ms + 1, round(segment["end"] * 1000))
        speaker = segment["speaker"]
        subtitle = "\n".join(line for line in segment["text"].splitlines() if line.strip())
        if speaker:
            subtitle = f"{speaker}: {subtitle}"
        cues.append(
            f"{index}\n{_format_milliseconds(start_ms, ',')} --> {_format_milliseconds(end_ms, ',')}"
            f"\n{subtitle}\n"
        )

    files = {
        "transcripcion.txt": render_txt(data),
        "transcripcion.srt": "\n".join(cues),
        "transcripcion.md": render_md(data),
    }
    if include_original:
        files["transcripcion_original.txt"] = original
    files["transcripcion.json"] = json.dumps(data, ensure_ascii=False, indent=2)
    # Prepara todos los formatos antes de sustituir los de una exportación previa.
    with tempfile.TemporaryDirectory(dir=out_dir) as staging:
        staging = Path(staging)
        for name, contents in files.items():
            if contents and not contents.endswith("\n"):
                contents += "\n"
            (staging / name).write_text(contents, encoding="utf-8")
        for name in files:
            (staging / name).replace(out_dir / name)


def reexport_from_dir(
    run_dir, speaker_map=None, *,
    min_speaker_sec=MIN_SPEAKER_SEC, min_speaker_ratio=MIN_SPEAKER_RATIO,
    preserve_edits=False,
):
    """Reexporta desde los motores o renombra sobre la versión editada."""
    run_dir = Path(run_dir)
    previous_export = run_dir / "transcripcion.json"
    if preserve_edits:
        data = json.loads(previous_export.read_text(encoding="utf-8"))
        if data.get("diarization_enabled") is False:
            return
        speaker_map = speaker_map or {}
        previous_names = data.get("speaker_names", data.get("speakers", {}))
        names = {
            speaker_id: speaker_map.get(speaker_id, speaker_map.get(name, name))
            for speaker_id, name in previous_names.items()
        }
        data["speakers"] = data["speaker_names"] = names
        for entry in (*data["words"], *data["segments"]):
            speaker_id = entry.get("speaker_id")
            if speaker_id is not None and str(speaker_id) in names:
                entry["speaker"] = names[str(speaker_id)]
        export_transcript(run_dir, data)
        return
    asr = json.loads((run_dir / "asr.json").read_text(encoding="utf-8"))
    previous = {}
    if previous_export.is_file():
        try:
            previous = json.loads(previous_export.read_text(encoding="utf-8"))
        except (UnicodeError, json.JSONDecodeError):
            # Una exportación interrumpida debe poder reconstruirse desde los crudos.
            pass
    diar = None
    if previous.get("diarization_enabled") is not False:
        diar = json.loads((run_dir / "diar.json").read_text(encoding="utf-8"))
    source = previous.get("source", asr.get("source", str(run_dir / "audio.wav")))
    export_results(
        run_dir, asr, diar, source, speaker_map=speaker_map,
        min_speaker_sec=min_speaker_sec, min_speaker_ratio=min_speaker_ratio,
        title=previous.get("title"), trim=previous.get("trim"),
    )
