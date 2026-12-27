import csv
import json
import os
import tempfile
import unittest
from pathlib import Path

import check
import qa_site


class TestCheckGate(unittest.TestCase):
    def _write_scored(self, directory: str, rows: list[dict]) -> None:
        path = Path(directory) / "scored.csv"
        fieldnames = ["place_id", "has_site", "partial_score"]
        with open(path, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=fieldnames)
            w.writeheader()
            w.writerows(rows)

    def test_valid_rows_pass_and_write_ranked(self):
        with tempfile.TemporaryDirectory() as tmp:
            old_cwd = os.getcwd()
            os.chdir(tmp)
            try:
                self._write_scored(
                    tmp,
                    [
                        {"place_id": "id_1", "has_site": "True", "partial_score": "10"},
                        {"place_id": "id_2", "has_site": "False", "partial_score": "30"},
                    ],
                )
                rc = check.main()
                self.assertEqual(rc, 0)
                with open("scored_ranked.csv", encoding="utf-8") as f:
                    ranked = list(csv.DictReader(f))
                self.assertEqual(ranked[0]["place_id"], "id_2")
            finally:
                os.chdir(old_cwd)

    def test_duplicate_place_id_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            old_cwd = os.getcwd()
            os.chdir(tmp)
            try:
                self._write_scored(
                    tmp,
                    [
                        {"place_id": "dup_1", "has_site": "False", "partial_score": "30"},
                        {"place_id": "dup_1", "has_site": "True", "partial_score": "10"},
                    ],
                )
                self.assertEqual(check.main(), 1)
            finally:
                os.chdir(old_cwd)

    def test_impossible_site_score_combo_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            old_cwd = os.getcwd()
            os.chdir(tmp)
            try:
                self._write_scored(
                    tmp,
                    [
                        {"place_id": "bad_1", "has_site": "False", "partial_score": "10"},
                        {"place_id": "ok_1", "has_site": "True", "partial_score": "0"},
                    ],
                )
                self.assertEqual(check.main(), 1)
            finally:
                os.chdir(old_cwd)


class TestQaSiteGate(unittest.TestCase):
    def test_qa_passes_with_verified_facts(self):
        with tempfile.TemporaryDirectory() as tmp:
            old_cwd = os.getcwd()
            os.chdir(tmp)
            try:
                os.makedirs("facts", exist_ok=True)
                os.makedirs("previews/test_pid", exist_ok=True)
                facts = {
                    "business_identity": {"abn": "12345678901"},
                    "contact": {"phone": "0412345678", "email": "hi@example.com"},
                    "location": {"street_address": "10 Main St"},
                }
                Path("facts/test_pid.json").write_text(json.dumps(facts), encoding="utf-8")
                html = (
                    '<!doctype html><html><head>'
                    '<meta name="viewport" content="width=device-width, initial-scale=1">'
                    '<meta name="robots" content="noindex">'
                    '<script type="application/ld+json">{"@type": "LocalBusiness"}</script>'
                    '</head><body>12345678901 0412345678 hi@example.com 10 Main St</body></html>'
                )
                Path("previews/test_pid/index.html").write_text(html, encoding="utf-8")

                import sys
                old_argv = sys.argv
                sys.argv = ["qa_site.py", "test_pid"]
                try:
                    self.assertEqual(qa_site.main(), 0)
                finally:
                    sys.argv = old_argv
            finally:
                os.chdir(old_cwd)


if __name__ == "__main__":
    unittest.main()
