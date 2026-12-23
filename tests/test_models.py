from __future__ import annotations

import unittest

from teris.models import EventValidationError, TrafficEvent


VALID_EVENT = {
    "event_id": "E-1",
    "timestamp": "2026-12-23T08:00:00+05:30",
    "road_segment": "Segment A",
    "vehicle_token": "tok_0123456789abcdef",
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

    def test_rejects_non_opaque_vehicle_token(self):
        with self.assertRaisesRegex(EventValidationError, "opaque token"):
            TrafficEvent.from_mapping({**VALID_EVENT, "vehicle_token": "UP32AB1234"})

    def test_rejects_non_finite_confidence(self):
        with self.assertRaisesRegex(EventValidationError, "between 0 and 1"):
            TrafficEvent.from_mapping({**VALID_EVENT, "evidence_confidence": float("nan")})

    def test_rejects_short_or_non_hex_production_tokens(self):
        with self.assertRaisesRegex(EventValidationError, "opaque token"):
            TrafficEvent.from_mapping({**VALID_EVENT, "vehicle_token": "tok_1234"})
        with self.assertRaisesRegex(EventValidationError, "opaque token"):
            TrafficEvent.from_mapping({**VALID_EVENT, "vehicle_token": "tok_UP32AB1234567890"})

    def test_normalizes_vehicle_type(self):
        event = TrafficEvent.from_mapping({**VALID_EVENT, "vehicle_type": " CAR "})
        self.assertEqual(event.vehicle_type, "car")

    def test_rejects_unknown_vehicle_type(self):
        with self.assertRaisesRegex(EventValidationError, "vehicle_type must be"):
            TrafficEvent.from_mapping({**VALID_EVENT, "vehicle_type": "tractor"})

    def test_rejects_invalid_unicode_surrogates(self):
        with self.assertRaisesRegex(EventValidationError, "invalid Unicode"):
            TrafficEvent.from_mapping({**VALID_EVENT, "road_segment": "Road " + chr(0xD800)})

    def test_rejects_extremely_large_confidence_integer(self):
        with self.assertRaisesRegex(EventValidationError, "evidence_confidence must be a number"):
            TrafficEvent.from_mapping({**VALID_EVENT, "evidence_confidence": 10 ** 10000})

    def test_rejects_boolean_as_speed(self):
        with self.assertRaisesRegex(EventValidationError, "must be a number"):
            TrafficEvent.from_mapping({**VALID_EVENT, "observed_speed_kph": True, "speed_limit_kph": 60})


if __name__ == "__main__":
    unittest.main()
