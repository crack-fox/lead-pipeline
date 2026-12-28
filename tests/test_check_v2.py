import contextlib
import csv
import io
import os
import tempfile
import unittest
from pathlib import Path

import check


class TestScoredV2Gate(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old_cwd = os.getcwd()
        os.chdir(self.tmp.name)
        with open("scored.csv", "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(
                f, fieldnames=["place_id", "has_site", "partial_score"]
            )
            writer.writeheader()
            writer.writerow(
                {"place_id": "id_1", "has_site": "True", "partial_score": "10"}
            )

    def tearDown(self):
        os.chdir(self.old_cwd)
        self.tmp.cleanup()

    def _write_v2(self, score="0", segment=""):
        Path("scored_v2.csv").write_text(
            "place_id,score_v2_a,score_v2_b,segment\n"
            f"id_1,{score},0,{segment}\n",
            encoding="utf-8",
        )

    def _run_check(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            result = check.main()
        return result, output.getvalue()

    def test_missing_v2_file_is_silently_skipped(self):
        result, output = self._run_check()
        self.assertEqual(result, 0)
        self.assertNotIn("scored_v2", output)

    def test_valid_v2_file_passes(self):
        self._write_v2(score="70", segment="B")
        result, _ = self._run_check()
        self.assertEqual(result, 0)

    def test_out_of_range_score_fails(self):
        self._write_v2(score="71")
        result, _ = self._run_check()
        self.assertEqual(result, 1)

    def test_invalid_segment_fails(self):
        self._write_v2(segment="C")
        result, _ = self._run_check()
        self.assertEqual(result, 1)


if __name__ == "__main__":
    unittest.main()
