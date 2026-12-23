from __future__ import annotations

import unittest

from teris.config import RuleConfig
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


    def test_rule_configuration_changes_speed_severity_thresholds(self):
        config = RuleConfig(high_speed_ratio=1.4, critical_speed_ratio=1.8)
        result = assess_event(event(
            observed_speed_kph=78,
            speed_limit_kph=60,
            signal_state="GREEN",
            crossed_signal=False,
            helmet_worn=None,
            seatbelt_worn=None,
        ), rule_config=config)
        self.assertEqual(result["violations"][0]["severity"], "moderate")

    def test_disabled_rule_does_not_emit_candidate(self):
        config = RuleConfig(enable_speeding=False)
        result = assess_event(event(
            observed_speed_kph=90,
            speed_limit_kph=60,
            signal_state="GREEN",
            crossed_signal=False,
            helmet_worn=None,
            seatbelt_worn=None,
        ), rule_config=config)
        self.assertEqual(result["violation_count"], 0)

    def test_report_contains_time_window_analytics(self):
        first = event(timestamp="2026-12-23T02:02:00Z")
        second = event(event_id="E-2", timestamp="2026-12-23T02:14:00Z")
        third = event(event_id="E-3", timestamp="2026-12-23T02:17:00Z")
        config = RuleConfig(time_bucket_minutes=15)
        report = build_report([first, second, third], rule_config=config)
        buckets = report["aggregates"]["by_time_window_utc"]
        self.assertEqual(list(buckets), ["2026-12-23T02:00:00Z", "2026-12-23T02:15:00Z"])
        self.assertEqual(buckets["2026-12-23T02:00:00Z"]["event_count"], 2)
        self.assertEqual(buckets["2026-12-23T02:15:00Z"]["event_count"], 1)

    def test_report_contains_applicable_field_coverage(self):
        report = build_report([
            event(vehicle_type="two_wheeler", helmet_worn=False, seatbelt_worn=None),
            event(event_id="E-2", vehicle_type="car", helmet_worn=None, seatbelt_worn=True),
            event(event_id="E-3", vehicle_type=None, helmet_worn=None, seatbelt_worn=None),
        ])
        quality = report["data_quality"]["field_coverage"]
        self.assertEqual(quality["vehicle_type"]["coverage_percent"], 66.67)
        self.assertEqual(quality["helmet_observation"]["applicable_events"], 1)
        self.assertEqual(quality["helmet_observation"]["coverage_percent"], 100.0)
        self.assertEqual(quality["seatbelt_observation"]["applicable_events"], 1)
        self.assertEqual(quality["seatbelt_observation"]["coverage_percent"], 100.0)

    def test_rule_config_confidence_is_used_when_no_override_is_passed(self):
        config = RuleConfig(minimum_evidence_confidence=0.99)
        result = assess_event(event(evidence_confidence=0.95), rule_config=config)
        self.assertEqual(result["review_priority"], "low_confidence_manual_review")

    def test_report_records_effective_rule_config_confidence(self):
        config = RuleConfig(minimum_evidence_confidence=0.91)
        report = build_report([event()], rule_config=config)
        self.assertEqual(report["configuration"]["effective_minimum_evidence_confidence"], 0.91)

    def test_time_bucket_supports_day_spanning_windows(self):
        early = event(timestamp="2026-12-23T23:50:00Z")
        late = event(event_id="E-2", timestamp="2026-12-24T00:10:00Z")
        report = build_report([early, late], rule_config=RuleConfig(time_bucket_minutes=60))
        self.assertEqual(list(report["aggregates"]["by_time_window_utc"]), [
            "2026-12-23T23:00:00Z", "2026-12-24T00:00:00Z"
        ])

    def test_empty_report_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "at least one event"):
            build_report([])


if __name__ == "__main__":
    unittest.main()
