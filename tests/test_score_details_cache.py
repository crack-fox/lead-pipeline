import csv
import tempfile
import unittest
from pathlib import Path

from score import (
    DETAILS_CACHE_FIELDS,
    extract_details_cache_row,
    load_details_cache,
    save_details_cache,
)


class TestScoreDetailsCache(unittest.TestCase):
    def test_extract_dict_name_and_strong_review_rule(self):
        details = {
            "displayName": {"text": "Acme Plumbing"},
            "nationalPhoneNumber": "0400 123 456",
            "websiteUri": "https://acme.example",
            "formattedAddress": "1 Test St",
            "rating": 4.6,
            "userRatingCount": 50,
        }
        row = extract_details_cache_row("pid-1", details)
        self.assertEqual(row["name"], "Acme Plumbing")
        self.assertEqual(row["phone"], "0400 123 456")
        self.assertEqual(row["address"], "1 Test St")
        self.assertEqual(row["strong_reviews_flag"], "1")

    def test_extract_plain_string_name_and_weak_rule(self):
        row = extract_details_cache_row(
            "pid-2",
            {
                "displayName": "Plain Name",
                "rating": 4.4,
                "userRatingCount": 50,
            },
        )
        self.assertEqual(row["name"], "Plain Name")
        self.assertEqual(row["strong_reviews_flag"], "0")

    def test_upsert_merges_and_writes_bom_free_utf8(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "details_cache.csv"
            with path.open("w", encoding="utf-8-sig", newline="") as f:
                writer = csv.DictWriter(f, fieldnames=DETAILS_CACHE_FIELDS)
                writer.writeheader()
                writer.writerow(
                    {
                        "place_id": "pid-1",
                        "name": "Old Name",
                        "phone": "",
                        "website": "",
                        "address": "",
                        "rating": "",
                        "user_rating_count": "",
                        "strong_reviews_flag": "0",
                    }
                )

            cache = load_details_cache(path)
            cache["pid-1"] = extract_details_cache_row(
                "pid-1",
                {"displayName": {"text": "New Name"}, "rating": 4.5,
                 "userRatingCount": 50},
            )
            cache["pid-2"] = extract_details_cache_row(
                "pid-2",
                {"displayName": "Second Place", "rating": 4.0,
                 "userRatingCount": 12},
            )
            save_details_cache(cache, path)

            saved = load_details_cache(path)
            self.assertEqual(saved["pid-1"]["name"], "New Name")
            self.assertEqual(saved["pid-1"]["strong_reviews_flag"], "1")
            self.assertEqual(saved["pid-2"]["name"], "Second Place")
            self.assertEqual(set(saved), {"pid-1", "pid-2"})
            self.assertFalse(path.read_bytes().startswith(b"\xef\xbb\xbf"))


if __name__ == "__main__":
    unittest.main()
