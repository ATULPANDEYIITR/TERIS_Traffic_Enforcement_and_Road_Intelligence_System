from __future__ import annotations

import unittest

from teris.engine import build_report
from teris.intelligence import build_intelligence
from teris.models import TrafficEvent


def observation(event_id: str, segment: str, timestamp: str, **updates) -> TrafficEvent:
    payload = {
        "event_id": event_id,
        "timestamp": timestamp,
        "road_segment": segment,
        "vehicle_token": "tok_0123456789abcdef",
        "vehicle_type": "car",
        "observed_speed_kph": 60,
        "speed_limit_kph": 60,
        "seatbelt_worn": True,
        "evidence_confidence": 0.95,
    }
    payload.update(updates)
    return TrafficEvent.from_mapping(payload)


class OperationalIntelligenceTests(unittest.TestCase):
    def test_review_queue_ranks_severity_and_omits_vehicle_tokens(self):
        report = build_report([
            observation("E-1", "Central Road", "2026-12-27T08:00:00Z",
                        observed_speed_kph=100, speed_limit_kph=50),
            observation("E-2", "Market Road", "2026-12-27T08:05:00Z",
                        observed_speed_kph=70, speed_limit_kph=60),
        ])
        brief = build_intelligence(report)
        items = brief["review_queue"]["items"]
        self.assertEqual(items[0]["event_id"], "E-1")
        self.assertEqual(items[0]["highest_severity"], "critical")
        self.assertEqual(items[0]["severity_score"], 100)
        self.assertTrue(all("vehicle_token" not in item for item in items))

    def test_low_confidence_requires_verification_without_suppressing_candidate(self):
        report = build_report([
            observation("E-1", "Central Road", "2026-12-27T08:00:00Z",
                        observed_speed_kph=70, speed_limit_kph=60, evidence_confidence=0.2),
        ])
        item = build_intelligence(report)["review_queue"]["items"][0]
        self.assertEqual(item["evidence_review_status"], "verification_required")
        self.assertEqual(item["triage_tier"], "routine")
        self.assertEqual(item["review_priority"], "low_confidence_manual_review")
        self.assertEqual(len(item["candidate_details"]), 1)

    def test_multiple_candidates_add_to_explainable_score(self):
        report = build_report([
            observation("E-1", "Central Road", "2026-12-27T08:00:00Z",
                        observed_speed_kph=100, speed_limit_kph=50, seatbelt_worn=False),
        ])
        item = build_intelligence(report)["review_queue"]["items"][0]
        self.assertEqual(item["severity_score"], 130)
        self.assertEqual(item["candidate_flag_count"], 2)
        self.assertEqual(item["triage_tier"], "urgent")

    def test_segment_hotspots_include_rates_and_small_sample_warning(self):
        report = build_report([
            observation("E-1", "A Road", "2026-12-27T08:00:00Z",
                        observed_speed_kph=100, speed_limit_kph=50),
            observation("E-2", "A Road", "2026-12-27T08:05:00Z"),
            observation("E-3", "B Road", "2026-12-27T08:10:00Z",
                        observed_speed_kph=70, speed_limit_kph=60),
        ])
        hotspots = build_intelligence(report)["road_segment_hotspots"]
        self.assertEqual(hotspots[0]["road_segment"], "A Road")
        self.assertEqual(hotspots[0]["flagged_event_rate_percent"], 50.0)
        self.assertTrue(all(item["small_sample_warning"] for item in hotspots))

    def test_time_window_hotspots_use_candidate_severity(self):
        report = build_report([
            observation("E-1", "A Road", "2026-12-27T08:01:00Z",
                        observed_speed_kph=100, speed_limit_kph=50),
            observation("E-2", "B Road", "2026-12-27T09:01:00Z",
                        observed_speed_kph=70, speed_limit_kph=60),
        ])
        windows = build_intelligence(report)["time_window_hotspots_utc"]
        self.assertEqual(windows[0]["time_window_utc"], "2026-12-27T08:00:00Z")
        self.assertEqual(windows[0]["severity_score"], 100)

    def test_low_field_coverage_creates_data_quality_alert(self):
        report = build_report([
            observation("E-1", "A Road", "2026-12-27T08:01:00Z", signal_state=None),
            observation("E-2", "A Road", "2026-12-27T08:02:00Z", signal_state="GREEN"),
        ])
        alerts = build_intelligence(report)["data_quality_alerts"]
        signal_alert = next(item for item in alerts if item["field"] == "signal_state")
        self.assertEqual(signal_alert["coverage_percent"], 50.0)
        self.assertEqual(signal_alert["attention_level"], "high")
        self.assertEqual(signal_alert["missing_events"], 1)

    def test_unapplicable_equipment_coverage_does_not_raise_zero_percent_alert(self):
        report = build_report([
            observation("E-1", "A Road", "2026-12-27T08:01:00Z", vehicle_type="truck"),
        ])
        alerts = build_intelligence(report)["data_quality_alerts"]
        self.assertNotIn("helmet_observation", {item["field"] for item in alerts})
        self.assertNotIn("seatbelt_observation", {item["field"] for item in alerts})

    def test_queue_limit_reports_omitted_count_without_changing_total(self):
        report = build_report([
            observation("E-1", "A Road", "2026-12-27T08:01:00Z", observed_speed_kph=70, speed_limit_kph=60),
            observation("E-2", "A Road", "2026-12-27T08:02:00Z", observed_speed_kph=80, speed_limit_kph=60),
            observation("E-3", "A Road", "2026-12-27T08:03:00Z", observed_speed_kph=90, speed_limit_kph=60),
        ])
        brief = build_intelligence(report, top_n=2)
        self.assertEqual(brief["review_queue"]["total_items"], 3)
        self.assertEqual(brief["review_queue"]["returned_items"], 2)
        self.assertEqual(brief["review_queue"]["omitted_items"], 1)

    def test_invalid_top_limit_is_rejected(self):
        report = build_report([observation("E-1", "A Road", "2026-12-27T08:01:00Z")])
        for value in (0, 1001, True, 1.5):
            with self.subTest(value=value):
                with self.assertRaisesRegex(ValueError, "top_n"):
                    build_intelligence(report, top_n=value)

    def test_invalid_candidate_severity_is_rejected(self):
        report = build_report([
            observation("E-1", "A Road", "2026-12-27T08:01:00Z", observed_speed_kph=70, speed_limit_kph=60),
        ])
        report["events"][0]["violations"][0]["severity"] = "extreme"
        with self.assertRaisesRegex(ValueError, "unsupported candidate severity"):
            build_intelligence(report)


if __name__ == "__main__":
    unittest.main()
