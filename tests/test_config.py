from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from teris.config import RuleConfigError, load_rule_config


class RuleConfigTests(unittest.TestCase):
    def test_loads_bundled_configuration(self):
        config = load_rule_config()
        self.assertEqual(config.rules_version, "1.0.0")
        self.assertEqual(config.time_bucket_minutes, 60)
        self.assertTrue(config.enable_speeding)
        self.assertTrue(config.enable_seatbelt)

    def test_loads_custom_valid_configuration(self):
        payload = {
            "schema_version": "1.0",
            "rules_version": "2.1.0",
            "minimum_evidence_confidence": 0.9,
            "speed_severity": {"high_ratio": 1.4, "critical_ratio": 1.8},
            "time_bucket_minutes": 15,
            "enabled_rules": {"speeding": True, "red_light": False, "helmet": True, "seatbelt": False},
        }
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "rules.json"
            path.write_text(json.dumps(payload), encoding="utf-8")
            config = load_rule_config(path)
        self.assertEqual(config.rules_version, "2.1.0")
        self.assertEqual(config.minimum_evidence_confidence, 0.9)
        self.assertEqual(config.high_speed_ratio, 1.4)
        self.assertEqual(config.critical_speed_ratio, 1.8)
        self.assertEqual(config.time_bucket_minutes, 15)
        self.assertFalse(config.enable_red_light)
        self.assertFalse(config.enable_seatbelt)

    def test_rejects_unknown_top_level_key(self):
        payload = load_rule_config().to_dict()
        payload["disable_all_safety"] = True
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "rules.json"
            path.write_text(json.dumps(payload), encoding="utf-8")
            with self.assertRaisesRegex(RuleConfigError, "unknown configuration field"):
                load_rule_config(path)

    def test_rejects_duplicate_json_keys(self):
        raw = '{"schema_version":"1.0","schema_version":"1.0"}'
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "rules.json"
            path.write_text(raw, encoding="utf-8")
            with self.assertRaisesRegex(RuleConfigError, "duplicate key"):
                load_rule_config(path)

    def test_rejects_non_finite_configuration_number(self):
        raw = load_rule_config().to_dict()
        raw["minimum_evidence_confidence"] = float("nan")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "rules.json"
            path.write_text(json.dumps(raw), encoding="utf-8")
            with self.assertRaisesRegex(RuleConfigError, "non-finite number"):
                load_rule_config(path)

    def test_rejects_critical_ratio_not_above_high_ratio(self):
        payload = load_rule_config().to_dict()
        payload["speed_severity"]["critical_ratio"] = 1.25
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "rules.json"
            path.write_text(json.dumps(payload), encoding="utf-8")
            with self.assertRaisesRegex(RuleConfigError, "greater than high_ratio"):
                load_rule_config(path)

    def test_rejects_invalid_time_bucket(self):
        payload = load_rule_config().to_dict()
        payload["time_bucket_minutes"] = True
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "rules.json"
            path.write_text(json.dumps(payload), encoding="utf-8")
            with self.assertRaisesRegex(RuleConfigError, "integer between 1 and 1440"):
                load_rule_config(path)

    def test_rejects_non_boolean_rule_toggle(self):
        payload = load_rule_config().to_dict()
        payload["enabled_rules"]["helmet"] = 1
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "rules.json"
            path.write_text(json.dumps(payload), encoding="utf-8")
            with self.assertRaisesRegex(RuleConfigError, "must be true or false"):
                load_rule_config(path)

    def test_rejects_unsupported_schema_version(self):
        payload = load_rule_config().to_dict()
        payload["schema_version"] = "9.0"
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "rules.json"
            path.write_text(json.dumps(payload), encoding="utf-8")
            with self.assertRaisesRegex(RuleConfigError, "schema_version must be"):
                load_rule_config(path)


if __name__ == "__main__":
    unittest.main()
