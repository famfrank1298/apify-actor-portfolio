"""Unit tests for USASpending Recompete Radar payload and filtering."""

from __future__ import annotations

import unittest
from datetime import date

from src.recompete import (
    build_spending_payload,
    classify_recompete_window,
    filter_and_normalize_awards,
)


class TestUsaspendingRecompete(unittest.TestCase):
    def test_build_spending_payload(self) -> None:
        payload = build_spending_payload(
            today=date(2026, 12, 5),
            naics_codes=["541512"],
            keywords=["cloud"],
            min_days_to_expiration=30,
            max_days_to_expiration=180,
            min_award_amount=250000,
        )
        self.assertEqual(payload["filters"]["naics_codes"], ["541512"])
        self.assertEqual(payload["filters"]["keywords"], ["cloud"])
        self.assertEqual(payload["filters"]["award_amounts"], [{"lower_bound": 250000.0}])
        self.assertEqual(payload["filters"]["time_period"][0]["end_date"], "2027-06-03")

    def test_invalid_day_range_raises(self) -> None:
        with self.assertRaises(ValueError):
            build_spending_payload(
                today=date(2026, 12, 5),
                min_days_to_expiration=200,
                max_days_to_expiration=90,
            )

    def test_filter_and_normalize_awards(self) -> None:
        today = date(2026, 12, 5)
        rows = [
            {
                "Award ID": "AWD-SOON",
                "Recipient Name": "Alpha Corp",
                "Award Amount": 500000,
                "Start Date": "2023-01-01",
                "End Date": "2027-02-03",  # 60 days from 2026-12-05
                "Awarding Agency": "Department of Energy",
                "Awarding Sub Agency": "Office of Science",
                "NAICS Code": "541512",
                "PSC Code": "D307",
                "Description": "IT Modernization",
                "generated_internal_id": "CONT_AWD_SOON",
            },
            {
                "Award ID": "AWD-EXPIRED",
                "Recipient Name": "Expired Corp",
                "Award Amount": 900000,
                "Start Date": "2021-01-01",
                "End Date": "2026-10-01",  # Already expired
                "Awarding Agency": "DOD",
                "NAICS Code": "541512",
            },
            {
                "Award ID": "AWD-TOO-SMALL",
                "Recipient Name": "Small Corp",
                "Award Amount": 25000,  # Below 100k threshold
                "Start Date": "2025-01-01",
                "End Date": "2027-03-05",
                "Awarding Agency": "GSA",
                "NAICS Code": "541512",
            },
            {
                "Award ID": "AWD-LATER",
                "Recipient Name": "Beta LLC",
                "Award Amount": 1200000,
                "Start Date": "2024-01-01",
                "End Date": "2027-05-04",  # 150 days from 2026-12-05
                "Awarding Agency": "VA",
                "NAICS Code": "541512",
                "generated_internal_id": "CONT_AWD_LATER",
            },
        ]

        results = filter_and_normalize_awards(
            rows,
            today=today,
            min_days_to_expiration=30,
            max_days_to_expiration=365,
            min_award_amount=100000,
        )
        self.assertEqual(len(results), 2)
        self.assertEqual(results[0]["awardId"], "AWD-SOON")
        self.assertEqual(results[0]["daysUntilExpiration"], 60)
        self.assertEqual(results[0]["recompeteWindow"], "0-90d")
        self.assertEqual(results[1]["awardId"], "AWD-LATER")
        self.assertEqual(results[1]["recompeteWindow"], "91-180d")
        self.assertEqual(classify_recompete_window(300), "181-365d")
        self.assertEqual(classify_recompete_window(450), "365d+")


if __name__ == "__main__":
    unittest.main()
