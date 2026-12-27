from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from contextlib import redirect_stdout, redirect_stderr
from io import StringIO

from teris.cli import main
from teris.io import load_events, paths_refer_to_same_file
from teris.models import EventValidationError


ROOT = Path(__file__).resolve().parents[1]


class InputTests(unittest.TestCase):
    def test_loads_sample_dataset(self):
        events = load_events(ROOT / "data" / "sample_events.json")
        self.assertEqual(len(events), 4)

    def test_rejects_duplicate_event_ids(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "events.json"
            path.write_text(json.dumps({"events": [
                {"event_id": "DUP", "timestamp": "2026-12-23T08:00:00Z", "road_segment": "A", "vehicle_token": "tok_0123456789abcdef"},
                {"event_id": "DUP", "timestamp": "2026-12-23T08:01:00Z", "road_segment": "A", "vehicle_token": "tok_abcdef0123456789"},
            ]}), encoding="utf-8")
            with self.assertRaisesRegex(EventValidationError, "duplicate event_id"):
                load_events(path)

    def test_loads_csv_booleans_and_numbers(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "events.csv"
            path.write_text(
                "event_id,timestamp,road_segment,vehicle_token,observed_speed_kph,speed_limit_kph,crossed_signal\n"
                "CSV-1,2026-12-23T08:00:00Z,Segment-A,tok_0123456789abcdef,75,60,false\n",
                encoding="utf-8",
            )
            loaded = load_events(path)
            self.assertEqual(loaded[0].observed_speed_kph, 75)
            self.assertFalse(loaded[0].crossed_signal)

    def test_rejects_csv_extra_columns(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "events.csv"
            path.write_text(
                "event_id,timestamp,road_segment,vehicle_token\nE-1,2026-12-23T08:00:00Z,A,t1,unexpected\n",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(EventValidationError, "more values"):
                load_events(path)

    def test_rejects_duplicate_json_object_keys(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "events.json"
            path.write_text(
                '[{"event_id":"E-1","event_id":"E-2","timestamp":"2026-12-23T08:00:00Z","road_segment":"A","vehicle_token":"tok_0123456789abcdef"}]',
                encoding="utf-8",
            )
            with self.assertRaisesRegex(EventValidationError, "duplicate key: event_id"):
                load_events(path)

    def test_rejects_extremely_large_numeric_integer_without_traceback(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "events.json"
            huge = "9" * 1000
            path.write_text(
                '[{"event_id":"E-1","timestamp":"2026-12-23T08:00:00Z","road_segment":"A",'
                '"vehicle_token":"tok_0123456789abcdef","observed_speed_kph":' + huge + ',"speed_limit_kph":60}]',
                encoding="utf-8",
            )
            with self.assertRaisesRegex(EventValidationError, "observed_speed_kph must be between"):
                load_events(path)

    def test_rejects_json_integer_exceeding_python_parser_limit(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "events.json"
            huge = "9" * 5000
            path.write_text(
                '[{"event_id":"E-1","timestamp":"2026-12-23T08:00:00Z","road_segment":"A",'
                '"vehicle_token":"tok_0123456789abcdef","evidence_confidence":' + huge + '}]',
                encoding="utf-8",
            )
            with self.assertRaisesRegex(EventValidationError, "invalid JSON value"):
                load_events(path)

    def test_rejects_non_standard_json_nan(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "events.json"
            path.write_text(
                '[{"event_id":"E-1","timestamp":"2026-12-23T08:00:00Z","road_segment":"A","vehicle_token":"tok_0123456789abcdef","evidence_confidence":NaN}]',
                encoding="utf-8",
            )
            with self.assertRaisesRegex(EventValidationError, "not permitted"):
                load_events(path)

    def test_rejects_csv_row_with_missing_cells(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "events.csv"
            path.write_text(
                "event_id,timestamp,road_segment,vehicle_token,vehicle_type\n"
                "E-1,2026-12-23T08:00:00Z,A,tok_0123456789abcdef\n",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(EventValidationError, "fewer values than the header"):
                load_events(path)

    def test_rejects_malformed_quoted_csv(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "events.csv"
            path.write_text(
                'event_id,timestamp,road_segment,vehicle_token\nE-1,"2026-12-23T08:00:00Z,A,tok_0123456789abcdef\n',
                encoding="utf-8",
            )
            with self.assertRaisesRegex(EventValidationError, "invalid CSV structure"):
                load_events(path)

    def test_rejects_csv_header_with_duplicate_names_after_trimming(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "events.csv"
            path.write_text(
                "event_id, event_id,timestamp,road_segment,vehicle_token\n",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(EventValidationError, "duplicate column names"):
                load_events(path)

    def test_paths_refer_to_same_file_for_hard_link(self):
        with tempfile.TemporaryDirectory() as directory:
            original = Path(directory) / "original.json"
            alias = Path(directory) / "alias.json"
            original.write_text("{}", encoding="utf-8")
            try:
                alias.hardlink_to(original)
            except (OSError, NotImplementedError):
                self.skipTest("hard links are not supported in this environment")
            self.assertTrue(paths_refer_to_same_file(original, alias))


class CliTests(unittest.TestCase):
    def test_demo_writes_report(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "report.json"
            stdout = StringIO()
            with redirect_stdout(stdout):
                code = main(["demo", "--output", str(output)])
            report = json.loads(output.read_text(encoding="utf-8"))
            self.assertEqual(code, 0)
            self.assertEqual(report["summary"]["total_events"], 4)
            self.assertIn("Report written", stdout.getvalue())


    def test_validate_config_reports_version(self):
        stdout = StringIO()
        with redirect_stdout(stdout):
            code = main(["validate-config"])
        self.assertEqual(code, 0)
        self.assertIn("Valid rule configuration 1.0.0", stdout.getvalue())

    def test_custom_rule_config_changes_demo_report(self):
        payload = {
            "schema_version": "1.0",
            "rules_version": "2.0.0",
            "minimum_evidence_confidence": 0.8,
            "speed_severity": {"high_ratio": 1.4, "critical_ratio": 1.8},
            "time_bucket_minutes": 15,
            "enabled_rules": {"speeding": False, "red_light": True, "helmet": True, "seatbelt": True},
        }
        with tempfile.TemporaryDirectory() as directory:
            config = Path(directory) / "rules.json"
            output = Path(directory) / "report.json"
            config.write_text(json.dumps(payload), encoding="utf-8")
            code = main(["demo", "--config", str(config), "--output", str(output)])
            report = json.loads(output.read_text(encoding="utf-8"))
        self.assertEqual(code, 0)
        self.assertEqual(report["configuration"]["rules_version"], "2.0.0")
        self.assertFalse(report["configuration"]["enabled_rules"]["speeding"])
        self.assertEqual(report["configuration"]["time_bucket_minutes"], 15)
        self.assertEqual(report["summary"]["candidate_flags"], 2)

    def test_cli_confidence_override_takes_precedence_over_config(self):
        payload = {
            "schema_version": "1.0",
            "rules_version": "1.0.0",
            "minimum_evidence_confidence": 0.99,
            "speed_severity": {"high_ratio": 1.25, "critical_ratio": 1.5},
            "time_bucket_minutes": 60,
            "enabled_rules": {"speeding": True, "red_light": True, "helmet": True, "seatbelt": True},
        }
        with tempfile.TemporaryDirectory() as directory:
            config = Path(directory) / "rules.json"
            output = Path(directory) / "report.json"
            config.write_text(json.dumps(payload), encoding="utf-8")
            code = main(["demo", "--config", str(config), "--min-confidence", "0.7", "--output", str(output)])
            report = json.loads(output.read_text(encoding="utf-8"))
        self.assertEqual(code, 0)
        self.assertEqual(report["configuration"]["effective_minimum_evidence_confidence"], 0.7)

    def test_intelligence_cli_writes_privacy_minimized_review_queue(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "intelligence.json"
            code = main(["intelligence", str(ROOT / "data" / "sample_events.json"), "--top", "2", "--output", str(output)])
            brief = json.loads(output.read_text(encoding="utf-8"))
        self.assertEqual(code, 0)
        self.assertEqual(brief["review_queue"]["total_items"], 3)
        self.assertEqual(brief["review_queue"]["returned_items"], 2)
        self.assertEqual(brief["review_queue"]["omitted_items"], 1)
        self.assertTrue(all("vehicle_token" not in item for item in brief["review_queue"]["items"]))
        self.assertTrue(brief["road_segment_hotspots"])
        self.assertIn("not a probability", brief["methodology"]["score_interpretation"])

    def test_intelligence_cli_rejects_invalid_top_limit(self):
        stderr = StringIO()
        with redirect_stderr(stderr):
            with self.assertRaises(SystemExit) as raised:
                main(["intelligence", str(ROOT / "data" / "sample_events.json"), "--top", "0"])
        self.assertEqual(raised.exception.code, 2)

    def test_validate_prints_count(self):
        stdout = StringIO()
        with redirect_stdout(stdout):
            code = main(["validate", str(ROOT / "data" / "sample_events.json")])
        self.assertEqual(code, 0)
        self.assertIn("Valid: 4 event(s)", stdout.getvalue())

    def test_invalid_input_returns_actionable_error(self):
        stderr = StringIO()
        with redirect_stderr(stderr):
            code = main(["analyze", "/does/not/exist.json"])
        self.assertEqual(code, 2)
        self.assertIn("cannot access input file", stderr.getvalue())

    def test_output_cannot_overwrite_input(self):
        source = ROOT / "data" / "sample_events.json"
        stderr = StringIO()
        with redirect_stderr(stderr):
            code = main(["analyze", str(source), "--output", str(source)])
        self.assertEqual(code, 2)
        self.assertIn("must not overwrite the input", stderr.getvalue())

    def test_output_cannot_overwrite_input_through_hard_link(self):
        source = ROOT / "data" / "sample_events.json"
        with tempfile.TemporaryDirectory() as directory:
            alias = Path(directory) / "input-alias.json"
            try:
                alias.hardlink_to(source)
            except (OSError, NotImplementedError):
                self.skipTest("hard links are not supported in this environment")
            stderr = StringIO()
            with redirect_stderr(stderr):
                code = main(["analyze", str(source), "--output", str(alias)])
            self.assertEqual(code, 2)
            self.assertIn("must not overwrite the input", stderr.getvalue())


class EntrypointTests(unittest.TestCase):
    def test_script_entrypoint_reports_version(self):
        result = subprocess.run(
            [sys.executable, str(ROOT / "main.py"), "--version"],
            cwd=ROOT,
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "TERIS 1.3.0")

    def test_script_entrypoint_validates_sample(self):
        result = subprocess.run(
            [sys.executable, str(ROOT / "main.py"), "validate", str(ROOT / "data" / "sample_events.json")],
            cwd=ROOT,
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Valid: 4 event(s)", result.stdout)

    def test_script_entrypoint_demo_writes_report(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "report.json"
            result = subprocess.run(
                [sys.executable, str(ROOT / "main.py"), "demo", "--output", str(output)],
                cwd=ROOT,
                text=True,
                capture_output=True,
                check=False,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue(output.is_file())
            report = json.loads(output.read_text(encoding="utf-8"))
            self.assertEqual(report["schema_version"], "1.2")
            self.assertEqual(report["engine_version"], "1.3.0")
            self.assertEqual(report["summary"]["total_events"], 4)
            self.assertEqual(report["summary"]["candidate_flags"], 4)


if __name__ == "__main__":
    unittest.main()
