from __future__ import annotations

import unittest

from teris.engine import assess_event, build_report
from teris.models import TrafficEvent


def event(**updates):
    payload = {
        "event_id": "E-1",
        "timestamp": "2026-12-23T08:00:00Z",
        "road_segment": "Segment A",
        "vehicle_token": "tok_0123456789abcdef",
        "vehicle_type": "car",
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
        self.assertEqual(result["violation_count"], 3)
        self.assertTrue(result["human_review_required"])
        self.assertEqual(result["review_priority"], "priority_review")
        self.assertEqual(
            {item["type"] for item in result["violations"]},
            {"speeding", "red_light_crossing_candidate", "seatbelt_not_detected"},
        )

    def test_speed_limit_boundary_is_not_flagged(self):
        result = assess_event(event(observed_speed_kph=60, speed_limit_kph=60, signal_state="GREEN", crossed_signal=False, helmet_worn=None, seatbelt_worn=None))
        self.assertEqual(result["violation_count"], 0)

    def test_speed_severity_thresholds(self):
        high = assess_event(event(
            observed_speed_kph=75,
            speed_limit_kph=60,
            signal_state="GREEN",
            crossed_signal=False,
            helmet_worn=None,
            seatbelt_worn=None,
        ))
        critical = assess_event(event(
            observed_speed_kph=90,
            speed_limit_kph=60,
            signal_state="GREEN",
            crossed_signal=False,
            helmet_worn=None,
            seatbelt_worn=None,
        ))
        self.assertEqual(high["violations"][0]["severity"], "high")
        self.assertEqual(critical["violations"][0]["severity"], "critical")

    def test_low_confidence_is_not_silently_discarded(self):
        result = assess_event(event(evidence_confidence=0.2), minimum_confidence=0.8)
        self.assertEqual(result["review_priority"], "low_confidence_manual_review")
        self.assertTrue(result["human_review_required"])

    def test_report_aggregates_candidate_flags(self):
        report = build_report([event(), event(event_id="E-2", helmet_worn=None, seatbelt_worn=None)])
        self.assertEqual(report["summary"]["total_events"], 2)
        self.assertEqual(report["summary"]["flagged_events"], 2)
        self.assertEqual(report["aggregates"]["by_violation_type"]["speeding"], 2)
        self.assertEqual(report["aggregates"]["by_road_segment"]["Segment A"], {
            "event_count": 2, "flagged_event_count": 2, "candidate_flag_count": 5
        })
        self.assertIn("human reviewer", report["disclaimer"])

    def test_helmet_rule_requires_two_wheeler_classification(self):
        result = assess_event(event(
            vehicle_type="two_wheeler",
            observed_speed_kph=60,
            speed_limit_kph=60,
            signal_state="GREEN",
            crossed_signal=False,
        ))
        self.assertEqual([item["type"] for item in result["violations"]], ["helmet_not_detected"])

    def test_seatbelt_rule_requires_car_classification(self):
        result = assess_event(event(
            vehicle_type="truck",
            observed_speed_kph=60,
            speed_limit_kph=60,
            signal_state="GREEN",
            crossed_signal=False,
            helmet_worn=None,
        ))
        self.assertEqual(result["violation_count"], 0)

    def test_unknown_vehicle_class_does_not_trigger_equipment_rules(self):
        result = assess_event(event(
            vehicle_type=None,
            observed_speed_kph=60,
            speed_limit_kph=60,
            signal_state=None,
            crossed_signal=False,
        ))
        self.assertEqual(result["violation_count"], 0)

    def test_empty_report_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "at least one event"):
            build_report([])


if __name__ == "__main__":
    unittest.main()
