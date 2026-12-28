import unittest

from scoring_v2 import score_row


class TestScoringV2(unittest.TestCase):
    def row(self, **overrides):
        row = {
            "has_site": "True",
            "psi": "80",
            "low_reviews_flag": "0",
            "strong_reviews_flag": "0",
            "viewport": "True",
            "schema": "True",
            "builder": "",
        }
        row.update(overrides)
        return row

    def test_no_site_adds_thirty_and_selects_segment_a(self):
        self.assertEqual(
            score_row(self.row(has_site="False")),
            {"score_v2_a": 30, "score_v2_b": 0, "segment": "A"},
        )

    def test_low_psi_rule_and_boundary_49_50(self):
        self.assertEqual(score_row(self.row(psi="49"))["score_v2_a"], 10)
        self.assertEqual(score_row(self.row(psi="50"))["score_v2_a"], 0)

    def test_psi_59_is_b_weakness_but_60_is_not(self):
        at_59 = score_row(self.row(psi="59", strong_reviews_flag="1"))
        at_60 = score_row(self.row(psi="60", strong_reviews_flag="1"))
        self.assertEqual(at_59, {"score_v2_a": 0, "score_v2_b": 20, "segment": "B"})
        self.assertEqual(at_60, {"score_v2_a": 0, "score_v2_b": 0, "segment": ""})

    def test_false_viewport_adds_fifteen(self):
        self.assertEqual(score_row(self.row(viewport="False"))["score_v2_a"], 15)

    def test_false_schema_adds_ten(self):
        self.assertEqual(score_row(self.row(schema="False"))["score_v2_a"], 10)

    def test_weak_builders_add_five_each(self):
        for builder in ("wix", "godaddy", "weebly"):
            with self.subTest(builder=builder):
                self.assertEqual(
                    score_row(self.row(builder=builder))["score_v2_a"], 5
                )

    def test_low_reviews_adds_ten(self):
        result = score_row(self.row(low_reviews_flag="1"))
        self.assertEqual(result, {"score_v2_a": 10, "score_v2_b": 0, "segment": "A"})

    def test_strong_reviews_add_twenty_plus_weakness_points(self):
        result = score_row(
            self.row(
                strong_reviews_flag="1",
                psi="49",
                viewport="False",
                schema="False",
                builder="wix",
            )
        )
        self.assertEqual(result, {"score_v2_a": 40, "score_v2_b": 60, "segment": "B"})

    def test_missing_and_blank_psi_are_not_weaknesses(self):
        for psi in (None, ""):
            with self.subTest(psi=psi):
                result = score_row(self.row(psi=psi, strong_reviews_flag="1"))
                self.assertEqual(result, {"score_v2_a": 0, "score_v2_b": 0, "segment": ""})

    def test_unreachable_site_unknown_signals_do_not_become_false(self):
        result = score_row(
            self.row(
                psi="",
                viewport="",
                schema="",
                builder="unreachable",
                strong_reviews_flag="1",
            )
        )
        self.assertEqual(result, {"score_v2_a": 0, "score_v2_b": 0, "segment": ""})


if __name__ == "__main__":
    unittest.main()
