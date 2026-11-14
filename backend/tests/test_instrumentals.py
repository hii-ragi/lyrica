"""Blank lyric lines preserve source order without becoming ASR targets."""
import unittest

from lyrica_backend.intervals import merge_instrumentals
from lyrica_backend.lrc import render_lrc
from lyrica_backend.text import prepare_lines
from lyrica_backend.alignment import coarse_windows, aligned_line, apply_evidence


class Reader:
    def reading(self, text):
        if not text.strip():
            raise AssertionError("Instrumental rows must not be tokenized")
        return text, []


class InstrumentalTests(unittest.TestCase):
    def test_manual_instrumental_bounds_survive_reanalysis(self):
        prepared=prepare_lines([{"text":"a"}, {"text":"", "start":3.5, "end":6.5,
            "instrumental_start_manual":True, "instrumental_end_manual":True}, {"text":"b"}], Reader())
        rows=merge_instrumentals(prepared,[{"text":"a","start":1,"end":3},
                                         {"text":"b","start":7,"end":9}],10)
        self.assertEqual((rows[1]["start"],rows[1]["end"]),(3.5,6.5))
        self.assertIn("[00:03.50]\n",render_lrc(rows))

    def prepare(self, texts):
        return prepare_lines([{"text":text, "source_line":index+1}
                              for index,text in enumerate(texts)], Reader())

    def test_alignment_excludes_blank_text_and_restores_measured_interval(self):
        prepared = self.prepare(["hello", "", "world"])
        vocals = [r for r in prepared if not r.get("instrumental")]
        windows = coarse_windows(vocals, [{"text":"hello", "start":1, "end":3},
                                         {"text":"world", "start":7, "end":9}], 10, lambda t:t)
        aligned = [apply_evidence(aligned_line(row, {}, 0), window, "", lambda t:t)
                   for row, window in zip(vocals, windows)]
        rows = merge_instrumentals(prepared, aligned, 10)
        self.assertEqual([r["source_line"] for r in rows], [1,2,3])
        self.assertEqual((rows[1]["start"],rows[1]["end"]), (3,7))
        for ends in (False, True):
            lrc = render_lrc(rows, ends)
            self.assertEqual(lrc.count("[00:03.00]\n"), 1)
            self.assertIn("[00:07.00]world", lrc)

    def test_leading_trailing_and_consecutive_blank_lines(self):
        prepared = self.prepare(["", "a", "", "", "b", ""])
        vocals = [{"text":"a", "start":2, "end":3}, {"text":"b", "start":7, "end":8}]
        rows = merge_instrumentals(prepared, vocals, 10)
        self.assertEqual([(r["start"],r["end"]) for r in rows if r.get("instrumental")],
                         [(0,2),(3,7),(3,7),(8,10)])
        self.assertEqual(render_lrc(rows), "[00:00.00]\n[00:02.00]a\n[00:03.00]\n[00:07.00]b\n[00:08.00]\n")

    def test_missing_or_overlapping_boundaries_do_not_invent_instrumental_times(self):
        for end in (None, 8, float("nan")):
            with self.subTest(end=end):
                rows = merge_instrumentals(self.prepare(["a", "", "b"]),
                                          [{"text":"a", "start":1, "end":end},
                                           {"text":"b", "start":7, "end":9}], 10)
                self.assertIsNone(rows[1]["start"])
                self.assertEqual(render_lrc(rows), "[00:01.00]a\n[00:07.00]b\n")
