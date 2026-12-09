import json
import tempfile
import unittest
from pathlib import Path

from scribu.fusion import (
    assign_speakers,
    clean_words,
    export_results,
    group_segments,
    join_words,
    merge_segment_with_previous,
    reexport_from_dir,
    render_md,
    render_txt,
)


def word(text, start, end):
    return {"text": text, "start": start, "end": end}


def turn(speaker, start, end):
    return {"speaker": speaker, "start": start, "end": end}


class FusionTests(unittest.TestCase):

    def test_merge_segment_with_previous(self):
        data = {
            "speaker_names": {"1": "Ana"},
            "segments": [
                {"start": 0.0, "end": 1.0, "speaker": "Ana", "speaker_id": "1", "text": " Hola "},
                {"start": 0.75, "end": 1.5, "speaker": "DUDOSO", "speaker_id": None,
                 "text": " ¿qué tal? ", "review": True, "overlap": True},
                {"start": 1.25, "end": 2.0, "speaker": "Ana", "speaker_id": "1", "text": "Bien."},
            ],
            "words": [
                {**word("Hola", 0.0, 0.8), "speaker": "Ana", "speaker_id": "1"},
                {**word("¿qué tal?", 0.75, 1.0), "speaker": "DUDOSO", "speaker_id": None,
                 "review": True, "overlap": True},
                {**word("…", 1.25, 1.45), "speaker": "DUDOSO", "speaker_id": None},
                {**word("Bien.", 1.3, 1.5), "speaker": "Ana", "speaker_id": "1"},
            ],
        }
        with self.assertRaises(ValueError):
            merge_segment_with_previous(data, 0)
        merged = merge_segment_with_previous(data, 1)
        self.assertEqual(len(merged["segments"]), 2)
        self.assertEqual(merged["segments"][0], {
            "start": 0.0, "end": 1.5, "speaker": "Ana", "speaker_id": "1",
            "text": "Hola ¿qué tal?", "review": True, "overlap": True, "word_indices": [0, 1, 2],
        })
        self.assertEqual([(word["speaker"], word["speaker_id"]) for word in merged["words"]], [
            ("Ana", "1"), ("Ana", "1"), ("Ana", "1"), ("Ana", "1"),
        ])
        self.assertEqual(merged["stats"], {
            "segments": 2, "words": 4, "speakers": 1, "dudoso_words": 0, "unassigned_words": 0,
            "review_words": 1, "overlap_words": 1,
        })
        merge_segment_with_previous(merged, 1)
        self.assertEqual(merged["segments"][0]["word_indices"], [0, 1, 2, 3])
    def test_overlap_takes_priority_over_proximity(self):
        words = [word("Hola", 1.0, 1.5)]
        turns = [turn("A", 0.0, 1.0), turn("B", 1.4, 2.0)]

        result = assign_speakers(words, turns)

        self.assertEqual(result, [{**words[0], "speaker": "B", "assigned_by": "overlap", "review": False}])
        self.assertNotIn("speaker", words[0])

    def test_dominant_turn_keeps_backchannel_in_one_segment(self):
        words = [word("Esto", 0.7, 0.85), word("es", 1.1, 1.3), word("todo", 2.2, 2.5)]
        turns = [turn("A", 0.0, 1.6), turn("A", 1.8, 3.4), turn("B", 0.9, 2.0)]

        result = assign_speakers(words, turns)
        segments = group_segments(result)

        self.assertEqual([item["speaker"] for item in result], ["A", "A", "A"])
        self.assertEqual(result[1]["assigned_by"], "overlap_dominant")
        self.assertTrue(result[1]["overlap"])
        self.assertCountEqual(result[1]["overlap_speakers"], ["A", "B"])
        self.assertFalse(result[1]["review"])
        self.assertEqual(len(segments), 1)
        self.assertTrue(segments[0]["overlap"])
        self.assertFalse(segments[0]["review"])

    def test_overlapping_word_between_words_from_same_candidate(self):
        words = [word("Bueno.", 1.6, 1.9), word("Ahora", 2.4, 4.7), word("sí.", 5.2, 5.5)]
        turns = [turn("A", 0.0, 10.0), turn("B", 2.0, 5.0)]

        result = assign_speakers(words, turns)[1]

        self.assertEqual(result["speaker"], "A")
        self.assertEqual(result["assigned_by"], "overlap_context")
        self.assertTrue(result["overlap"])
        self.assertFalse(result["review"])

    def test_one_sided_context_requires_continuity_without_conflict(self):
        turns = [turn("A", 0.0, 5.0), turn("B", 2.0, 8.0)]
        for before, after, expected in (
            ("Esto", 5.5, "A"),
            ("Esto", 5.1, "DUDOSO"),
            ("Esto.", 5.5, "DUDOSO"),
        ):
            with self.subTest(before=before, after=after):
                words = [word(before, 1.6, 1.9), word("es", 2.1, 4.9), word("todo", after, 5.8)]
                result = assign_speakers(words, turns)[1]
                self.assertEqual(result["speaker"], expected)

    def test_ambiguous_overlap_between_long_turns_without_context(self):
        words = [word("Hola", 1.0, 2.0)]
        turns = [turn("A", 0.0, 5.0), turn("B", 1.25, 5.0)]

        result = assign_speakers(words, turns)[0]

        self.assertEqual(result["speaker"], "DUDOSO")
        self.assertEqual(result["assigned_by"], "overlap")
        self.assertTrue(result["overlap"])
        self.assertCountEqual(result["candidates"], ["A", "B"])
        self.assertTrue(result["review"])

    def test_proximity_keeps_a_phrase_together(self):
        words = [word("Hola", 0.7, 0.9), word("Ana", 1.25, 1.4), word("adiós", 1.5, 1.7)]

        result = assign_speakers(words, [turn("A", 0.0, 1.0)])

        self.assertEqual([item["speaker"] for item in result], ["A", "A", "SIN_ASIGNAR"])
        self.assertEqual(result[1]["assigned_by"], "proximity")
        self.assertFalse(result[1]["review"])
        self.assertTrue(result[2]["review"])
        self.assertEqual(group_segments(result)[0]["text"], "Hola Ana")

    def test_proximity_tie_marks_for_review(self):
        words = [word("Hola", 1.1, 1.2)]
        turns = [turn("A", 0.0, 1.0), turn("B", 1.3, 1.6)]

        result = assign_speakers(words, turns)[0]

        self.assertEqual(result["speaker"], "DUDOSO")
        self.assertEqual(result["assigned_by"], "proximity")
        self.assertTrue(result["review"])

    def test_smooths_one_unassigned_word_between_words_from_same_speaker(self):
        words = [word("Esto", 0.0, 0.4), word("es", 0.7, 0.9), word("todo", 1.2, 1.6)]
        turns = [turn("A", 0.0, 0.4), turn("A", 1.2, 1.6)]

        result = assign_speakers(words, turns)
        without_smoothing = assign_speakers(words, turns, smooth_isolated=False)

        self.assertEqual(result[1]["speaker"], "A")
        self.assertEqual(result[1]["assigned_by"], "smoothed")
        self.assertFalse(result[1]["review"])
        self.assertEqual(without_smoothing[1]["speaker"], "SIN_ASIGNAR")
        self.assertTrue(without_smoothing[1]["review"])

    def test_clean_words_separates_missing_timestamps_without_inventing_them(self):
        chunks = [
            {"text": " Hola ", "timestamp": (0.25, 0.5)},
            {"text": "Ana", "timestamp": (None, 0.8)},
            {"text": "adiós", "timestamp": None},
            {"text": "otra"},
            {"text": "mal", "timestamp": (1.0, float("nan"))},
            {"text": " "},
        ]

        words, unaligned = clean_words(chunks, offset=10.0)

        self.assertEqual(words, [word("Hola", 10.25, 10.5)])
        self.assertEqual(unaligned, [
            {"text": "Ana", "index": 1},
            {"text": "adiós", "index": 2},
            {"text": "otra", "index": 3},
            {"text": "mal", "index": 4},
        ])

    def test_groups_with_span_and_gap_limits_and_spanish_punctuation(self):
        tokens = ["¿", "Hola", ",", "qué", "tal", "?"]
        words = [word(token, index * 0.1, (index + 1) * 0.1) for index, token in enumerate(tokens)]
        self.assertEqual(join_words(words), "¿Hola, qué tal?")
        words.extend([word("Bien.", 2.3, 2.7), word("Gracias.", 3.2, 3.4), word("Adiós.", 3.5, 3.8)])
        assigned = assign_speakers(words, [turn("A", 0.0, 3.4), turn("B", 3.5, 4.0)])

        segments = group_segments(assigned, max_duration=1.0)

        self.assertEqual([item["text"] for item in segments], ["¿Hola, qué tal?", "Bien.", "Gracias.", "Adiós."])
        self.assertEqual([item["speaker"] for item in segments], ["A", "A", "A", "B"])

    def test_filters_residual_speaker_only_when_below_both_thresholds_and_automatic(self):
        asr = {
            "text": "Hola adiós otra",
            "words": [word("Hola", 1.0, 1.2), word("adiós", 100.35, 100.5), word("otra", 101.6, 101.65)],
        }
        turns = [
            turn("A", 0.0, 100.0), turn("B", 1.0, 1.6),
            turn("B", 100.3, 100.7), turn("C", 102.0, 103.9),
        ]

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            for requested, min_sec, filtered in ((0, 2.0, ["B"]), (0, 0, []), (3, 2.0, [])):
                with self.subTest(requested=requested, min_sec=min_sec):
                    diar = {"turns": turns, "requested_speakers": requested}
                    export_results(path, asr, diar, "audio.wav", min_speaker_sec=min_sec)
                    data = json.loads((path / "transcripcion.json").read_text(encoding="utf-8"))
                    self.assertEqual(data["filtered_speakers"], filtered)
                    self.assertEqual(data["diar"], diar)
                    self.assertIn("C", data["speaker_names"])
                    self.assertEqual("B" in data["speaker_names"], not filtered)
                    self.assertEqual(data["words"][0]["speaker_id"], "A")
                    self.assertEqual(data["words"][0]["assigned_by"], "overlap" if filtered else "overlap_dominant")
                    self.assertEqual(data["words"][1]["speaker_id"], "A" if filtered else "B")
                    self.assertEqual(data["words"][1]["assigned_by"], "proximity" if filtered else "overlap")
                    self.assertEqual(data["words"][2]["speaker"], "SIN_ASIGNAR")

    def test_export_and_reexport_with_names(self):
        asr = {
            "text": "¿Hola? Eh. Adiós.",
            "words": [word("¿Hola?", 0.0, 0.5), word("Adiós.", 1.0, 1.5)],
            "unaligned": [{"text": "Eh.", "index": 1}],
        }
        diar = {"turns": [turn("B", 1.0, 1.5), turn("A", 0.0, 0.5)]}

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            for name, result in (("asr.json", asr), ("diar.json", diar)):
                (path / name).write_text(json.dumps(result), encoding="utf-8")
            export_results(path, asr, diar, "audio de prueba.mkv")
            results = {
                file.suffix: file.read_text(encoding="utf-8")
                for file in path.glob("transcripcion.*")
            }
            original = path / "transcripcion_original.txt"
            self.assertEqual(set(results), {".txt", ".srt", ".md", ".json"})
            self.assertEqual(original.read_text(encoding="utf-8"), asr["text"] + "\n")
            self.assertIn("Persona 1: ¿Hola?", results[".txt"])
            self.assertIn("00:00:00,000 --> 00:00:00,500\nPersona 1: ¿Hola?", results[".srt"])
            self.assertIn("**Persona 2** (00:00:01.000)\n\nAdiós.", results[".md"])
            self.assertEqual(json.loads(results[".json"])["unaligned"], asr["unaligned"])

            reexport_from_dir(path, speaker_map={"Persona 1": "Juan", "Persona 2": "Ana"})

            for extension in ("txt", "srt", "md"):
                text = (path / f"transcripcion.{extension}").read_text(encoding="utf-8")
                self.assertIn("Juan", text)
                self.assertIn("Ana", text)
                self.assertNotIn("Persona", text)
            data = json.loads((path / "transcripcion.json").read_text(encoding="utf-8"))
            self.assertEqual(data["source"], "audio de prueba.mkv")
            self.assertEqual(data["speakers"], {"A": "Juan", "B": "Ana"})
            self.assertEqual(data["speaker_names"], {"A": "Juan", "B": "Ana"})
            self.assertEqual(data["stats"], {
                "words": 2, "segments": 2, "speakers": 2, "dudoso_words": 0,
                "unassigned_words": 0, "overlap_words": 0, "review_words": 0,
            })
            self.assertEqual([item["speaker"] for item in data["words"]], ["Juan", "Ana"])
            self.assertEqual(original.read_text(encoding="utf-8"), asr["text"] + "\n")
            self.assertEqual(json.loads((path / "asr.json").read_text(encoding="utf-8")), asr)
            self.assertEqual(json.loads((path / "diar.json").read_text(encoding="utf-8")), diar)

    def test_export_without_diarization(self):
        asr = {
            "text": "Hola, mundo. Adiós.",
            "words": [word("Adiós.", 3, 3.4), word("Hola,", 0, 0.4), word("mundo.", 0.5, 0.9)],
        }
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            (path / "asr.json").write_text(json.dumps(asr), encoding="utf-8")
            trim = {"start_sec": 10, "end_sec": None}
            export_results(path, asr, None, "Audio.wav", title="Entrevista", trim=trim)
            reexport_from_dir(path)  # No existe diar.json.
            data = json.loads((path / "transcripcion.json").read_text(encoding="utf-8"))
            self.assertEqual(data["title"], "Entrevista")
            self.assertEqual(data["trim"], trim)
            self.assertFalse(data["diarization_enabled"])
            self.assertEqual(data["speakers"], [])
            self.assertEqual(data["speaker_names"], {})
            self.assertEqual([segment["text"] for segment in data["segments"]], ["Hola, mundo.", "Adiós."])
            for entry in data["words"]:
                self.assertEqual(entry["speaker"], "")
                self.assertIsNone(entry["speaker_id"])
                self.assertEqual(entry["assigned_by"], "no_diarization")
                self.assertFalse(entry["review"])
                self.assertFalse(entry["overlap"])
            plain = "[00:00:00.000] Hola, mundo.\n\n[00:00:03.000] Adiós.\n"
            self.assertEqual((path / "transcripcion.txt").read_text(encoding="utf-8"), plain)
            self.assertEqual((path / "transcripcion.md").read_text(encoding="utf-8"), "# Transcripción\n\n" + plain)
            self.assertEqual(
                (path / "transcripcion.srt").read_text(encoding="utf-8"),
                "1\n00:00:00,000 --> 00:00:00,900\nHola, mundo.\n\n2\n00:00:03,000 --> 00:00:03,400\nAdiós.\n",
            )

    def test_render_without_timestamps_or_review_marks(self):
        data = {"segments": [{"start": 1.25, "speaker": "DUDOSO", "review": True, "text": "Hola."}]}
        cases = (
            (render_txt, "[00:00:01.250] DUDOSO [revisar]: Hola.", "DUDOSO: Hola."),
            (render_md, "# Transcripción\n\n**DUDOSO** (00:00:01.250) [revisar]\n\nHola.",
             "# Transcripción\n\n**DUDOSO**\n\nHola."),
        )
        for render, original, clean in cases:
            with self.subTest(render=render.__name__):
                self.assertEqual(render(data), original)
                self.assertEqual(render(data, include_timestamps=False, include_review=False), clean)
                self.assertIn("[revisar]", render(data, include_timestamps=False))
                self.assertIn("00:00:01.250", render(data, include_review=False))


if __name__ == "__main__":
    unittest.main()
