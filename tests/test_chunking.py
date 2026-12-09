import argparse
import unittest

import numpy as np

from scribu.workers.asr_cohere import MAX_CHUNK_SECONDS, chunk_seconds_arg, plan_chunks


class ChunkingTests(unittest.TestCase):
    sample_rate = 1000

    def samples(self, duration):
        return np.full(round(duration * self.sample_rate), 1000, dtype=np.int16)

    def assert_coverage(self, chunks, duration, max_seconds=34):
        cursor = 0
        for start, end in chunks:
            self.assertEqual(start, cursor)
            self.assertGreater(end, start)
            frames = round(end * self.sample_rate) - round(start * self.sample_rate)
            self.assertLessEqual(frames, max_seconds * self.sample_rate)
            cursor = end
        self.assertEqual(cursor, duration)

    def test_short_audio_stays_in_one_chunk(self):
        for duration in (4.125, 34):
            with self.subTest(duration=duration):
                self.assertEqual(
                    plan_chunks(duration, self.samples(duration), sample_rate=self.sample_rate),
                    [(0, duration)],
                )

    def test_chunk_seconds_argument_caps_chunks_at_34_seconds(self):
        self.assertEqual(MAX_CHUNK_SECONDS, 34.0)
        self.assertEqual(chunk_seconds_arg("34"), 34.0)
        for value in ("34.001", "35"):
            with self.subTest(value=value), self.assertRaises(argparse.ArgumentTypeError):
                chunk_seconds_arg(value)

    def test_uses_widest_eligible_pause_between_merged_turns(self):
        duration = 70
        turns = [
            {"start": start, "end": end}
            for start, end in ((28, 29), (2, 4), (0, 10), (22, 26), (35, 40), (45, 70))
        ]
        chunks = plan_chunks(duration, self.samples(duration), turns, sample_rate=self.sample_rate)
        # La pausa de 10 a 22 es la mayor, pero su punto medio queda fuera de [26, 34].
        self.assertEqual(chunks[0], (0, 32))
        self.assert_coverage(chunks, duration)

    def test_diarizen_pauses_can_cut_at_both_window_boundaries(self):
        duration = 40
        for cut in (26, 34):
            with self.subTest(cut=cut):
                turns = [{"start": 0, "end": cut - 1}, {"start": cut + 1, "end": duration}]
                chunks = plan_chunks(duration, self.samples(duration), turns, sample_rate=self.sample_rate)
                self.assertEqual(chunks, [(0, cut), (cut, duration)])

    def test_smaller_maximum_reduces_minimum_for_eligible_pauses(self):
        duration = 20
        turns = [{"start": 0, "end": 6}, {"start": 8, "end": 9}, {"start": 10, "end": 20}]
        chunks = plan_chunks(
            duration, self.samples(duration), turns, max_chunk_sec=12, sample_rate=self.sample_rate,
        )
        self.assertEqual(chunks[0], (0, 9.5))
        self.assert_coverage(chunks, duration, max_seconds=12)

    def test_continuous_speech_falls_back_to_rms(self):
        duration = 70
        samples = self.samples(duration)
        samples[25000:25200] = 0
        samples[26000:26200] = 10
        turns = [{"start": 32, "end": 70}, {"start": 0, "end": 40}]
        chunks = plan_chunks(duration, samples, turns, sample_rate=self.sample_rate)
        self.assertEqual(chunks[0], (0, 26.1))
        self.assert_coverage(chunks, duration)

    def test_without_turns_uses_rms_and_preserves_exact_end(self):
        duration = 59.801
        samples = self.samples(duration)
        samples[33800:34000] = 0
        for turns in (None, []):
            with self.subTest(turns=turns):
                chunks = plan_chunks(duration, samples, turns, sample_rate=self.sample_rate)
                self.assertEqual(chunks[0], (0, 33.9))
                self.assert_coverage(chunks, duration)

    def test_one_sample_limit_makes_progress(self):
        duration = 0.003
        chunks = plan_chunks(
            duration, self.samples(duration), max_chunk_sec=0.001, sample_rate=self.sample_rate,
        )
        self.assertEqual(len(chunks), 3)
        self.assert_coverage(chunks, duration, max_seconds=0.001)
