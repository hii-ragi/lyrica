"""Optional measured vocal endings in previews and exported files."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from lyrica_backend.lrc import render_lrc
from lyrica_backend.export import export_batch


class LineEndTests(unittest.TestCase):
    def setUp(self):
        self.lines = [
            {"start": 60, "end": 65.2, "text": "宇宙(そら)を見上げる"},
            {"start": 70.67, "end": 73.22, "text": "君とFly away"},
        ]

    def test_opt_in_preserves_original_and_emits_measured_ends(self):
        self.assertEqual(render_lrc(self.lines, True),
                         "[01:00.00]宇宙(そら)を見上げる\n[01:05.20]\n"
                         "[01:10.67]君とFly away\n[01:13.22]\n")
        self.assertEqual(render_lrc(self.lines),
                         "[01:00.00]宇宙(そら)を見上げる\n[01:10.67]君とFly away\n")

    def test_invalid_ends_are_rejected(self):
        for end in (True, "65", float("nan"), float("inf"), 59, 60):
            with self.subTest(end=end), self.assertRaises(ValueError):
                render_lrc([{**self.lines[0], "end": end}, self.lines[1]], True)

    def test_missing_end_keeps_preview_and_export_usable_without_dummy(self):
        self.lines[0]["end"] = None
        self.assertEqual(render_lrc(self.lines, True),
                         "[01:00.00]宇宙(そら)を見上げる\n"
                         "[01:10.67]君とFly away\n[01:13.22]\n")

    def test_overlapping_end_does_not_clear_following_lyric_or_block_export(self):
        self.lines[0]["end"] = 72
        self.assertEqual(render_lrc(self.lines, True),
                         "[01:00.00]宇宙(そら)を見上げる\n"
                         "[01:10.67]君とFly away\n[01:13.22]\n")

    def test_adjacent_lyrics_do_not_clear_next_line(self):
        self.lines[0]["end"] = self.lines[1]["start"]
        self.assertNotIn("[01:10.67]\n", render_lrc(self.lines, True))
        self.assertIn("[01:10.67]君とFly away", render_lrc(self.lines, True))

    def test_export_reports_track_failure_without_dummy_or_partial_file(self):
        with tempfile.TemporaryDirectory() as directory:
            result = export_batch(directory, [
                {"name": "good", "lines": self.lines, "include_line_ends": True},
                {"name": "bad", "lines": [{"start": 1, "end": 0, "text": "不正"}], "include_line_ends": True},
            ])
            self.assertEqual(len(result["saved"]), 1)
            self.assertEqual(Path(result["saved"][0]).read_text(encoding="utf-8"), render_lrc(self.lines, True))
            self.assertEqual(result["errors"][0]["name"], "bad")
            self.assertIn("終了時刻", result["errors"][0]["error"])
            self.assertFalse((Path(directory) / "bad.lrc").exists())

    def test_cli_preview_receives_option(self):
        result = subprocess.run([sys.executable, "-m", "lyrica_backend.cli"],
                                input=json.dumps({"operation": "render_lrc", "lines": self.lines,
                                                  "include_line_ends": True}),
                                capture_output=True, encoding="utf-8", check=True)
        self.assertEqual(json.loads(result.stdout)["lrc"], render_lrc(self.lines, True))
