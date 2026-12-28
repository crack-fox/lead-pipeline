import csv
import tempfile
import unittest
from pathlib import Path

from rank_v2 import build_queue


class TestRankV2(unittest.TestCase):
    def test_segment_b_ranks_above_segment_a_and_excludes_blank(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            leads = root / "leads.csv"
            scored = root / "scored.csv"
            scored_v2 = root / "scored_v2.csv"

            with leads.open("w", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=["place_id", "source_query", "name", "suburb"])
                w.writeheader()
                w.writerow({"place_id": "p1", "source_query": "plumber chatswood", "name": "A Lead", "suburb": "Chatswood"})
                w.writerow({"place_id": "p2", "source_query": "electrician mosman", "name": "B Lead", "suburb": "Mosman"})
                w.writerow({"place_id": "p3", "source_query": "roofer manly", "name": "Skip Lead", "suburb": "Manly"})

            with scored.open("w", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=["place_id", "partial_score", "has_site"])
                w.writeheader()
                w.writerow({"place_id": "p1", "partial_score": "30", "has_site": "False"})
                w.writerow({"place_id": "p2", "partial_score": "10", "has_site": "True"})
                w.writerow({"place_id": "p3", "partial_score": "0", "has_site": "True"})

            with scored_v2.open("w", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=["place_id", "score_v2_a", "score_v2_b", "segment"])
                w.writeheader()
                w.writerow({"place_id": "p1", "score_v2_a": "40", "score_v2_b": "0", "segment": "A"})
                w.writerow({"place_id": "p2", "score_v2_a": "15", "score_v2_b": "35", "segment": "B"})
                w.writerow({"place_id": "p3", "score_v2_a": "0", "score_v2_b": "0", "segment": ""})

            queue = build_queue(leads, scored, scored_v2)
            self.assertEqual([r["place_id"] for r in queue], ["p2", "p1"])
            self.assertEqual([r["rank"] for r in queue], [1, 2])
            self.assertEqual([r["source_query"] for r in queue], ["electrician mosman", "plumber chatswood"])
            self.assertEqual(queue[0]["spam_act_status"], "needs_review")


if __name__ == "__main__":
    unittest.main()
