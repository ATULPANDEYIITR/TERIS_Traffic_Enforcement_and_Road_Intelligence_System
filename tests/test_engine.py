from __future__ import annotations

import unittest

from teris.engine import assess_event, build_report
from teris.models import TrafficEvent


def event(**updates):
    payload = {
        "event_id": "E-1",
        "timestamp": "2026-12-23T08:00:00Z",
        "road_segment": "Segment A",
        "vehicle_token": "tok_1",
        "observed_speed_kph": 80,
        "speed_limit_kph": 60,
        "signal_state": "RED",
        "crossed_signal": True,
        "helmet_worn": False,
        "seatbelt_worn": False,
        "evidence_confidence": 0.95,
    }
    payload.update(updates)
    return TrafficEvent.from_mapping(payload)


class EngineTests(unittest.TestCase):
    def test_flags_all_matching_rules(self):
        result = assess_event(event())
        self.assertEqual(result["violation_count"], 4)
        self.assertTrue(result["human_review_required"])
        self.assertEqual(result["review_priority"], "priority_review")
        self.assertEqual(
            {item["type"] for item in result["violations"]},
            {"speeding", "red_light_crossing_candidate", "helmet_not_detected", "seatbelt_not_detected"},
        )

    def test_speed_limit_boundary_is_not_flagged(self):
        result = assess_event(event(observed_speed_kph=60, speed_limit_kph=60, signal_state="GREEN", crossed_signal=False, helmet_worn=None, seatbelt_worn=None))
        self.assertEqual(result["violation_count"], 0)

    def test_low_confidence_is_not_silently_discarded(self):
        result = assess_event(event(evidence_confidence=0.2), minimum_confidence=0.8)
        self.assertEqual(result["review_priority"], "low_confidence_manual_review")
        self.assertTrue(result["human_review_required"])

    def test_report_aggregates_candidate_flags(self):
        report = build_report([event(), event(event_id="E-2", helmet_worn=None, seatbelt_worn=None)])
        self.assertEqual(report["summary"]["total_events"], 2)
        self.assertEqual(report["summary"]["flagged_events"], 2)
        self.assertEqual(report["aggregates"]["by_violation_type"]["speeding"], 2)
        self.assertIn("human reviewer", report["disclaimer"])

    def test_empty_report_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "at least one event"):
            build_report([])


if __name__ == "__main__":
    unittest.main()
