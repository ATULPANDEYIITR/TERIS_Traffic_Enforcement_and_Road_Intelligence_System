from __future__ import annotations

import unittest

from teris.models import EventValidationError, TrafficEvent


VALID_EVENT = {
    "event_id": "E-1",
    "timestamp": "2026-12-23T08:00:00+05:30",
    "road_segment": "Segment A",
    "vehicle_token": "tok_1",
}


class TrafficEventTests(unittest.TestCase):
    def test_normalizes_timestamp_to_utc(self):
        event = TrafficEvent.from_mapping(VALID_EVENT)
        self.assertEqual(event.timestamp.isoformat(), "2026-12-23T02:30:00+00:00")

    def test_rejects_timezone_free_timestamp(self):
        with self.assertRaisesRegex(EventValidationError, "timezone"):
            TrafficEvent.from_mapping({**VALID_EVENT, "timestamp": "2026-12-23T08:00:00"})

    def test_requires_speed_fields_as_a_pair(self):
        with self.assertRaisesRegex(EventValidationError, "provided together"):
            TrafficEvent.from_mapping({**VALID_EVENT, "observed_speed_kph": 80})

    def test_rejects_unknown_fields(self):
        with self.assertRaisesRegex(EventValidationError, "unknown field"):
            TrafficEvent.from_mapping({**VALID_EVENT, "registration_plate": "AB12CD3456"})

    def test_requires_pseudonymous_vehicle_token_prefix(self):
        with self.assertRaisesRegex(EventValidationError, "tok_, anon_, or demo- prefix"):
            TrafficEvent.from_mapping({**VALID_EVENT, "vehicle_token": "UP32AB1234"})

    def test_rejects_non_finite_confidence(self):
        with self.assertRaisesRegex(EventValidationError, "between 0 and 1"):
            TrafficEvent.from_mapping({**VALID_EVENT, "evidence_confidence": float("nan")})

    def test_rejects_boolean_as_speed(self):
        with self.assertRaisesRegex(EventValidationError, "must be a number"):
            TrafficEvent.from_mapping({**VALID_EVENT, "observed_speed_kph": True, "speed_limit_kph": 60})


if __name__ == "__main__":
    unittest.main()
