from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from contextlib import redirect_stdout, redirect_stderr
from io import StringIO

from teris.cli import main
from teris.io import load_events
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
                {"event_id": "DUP", "timestamp": "2026-12-23T08:00:00Z", "road_segment": "A", "vehicle_token": "tok_1"},
                {"event_id": "DUP", "timestamp": "2026-12-23T08:01:00Z", "road_segment": "A", "vehicle_token": "tok_2"},
            ]}), encoding="utf-8")
            with self.assertRaisesRegex(EventValidationError, "duplicate event_id"):
                load_events(path)

    def test_loads_csv_booleans_and_numbers(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "events.csv"
            path.write_text(
                "event_id,timestamp,road_segment,vehicle_token,observed_speed_kph,speed_limit_kph,crossed_signal\n"
                "CSV-1,2026-12-23T08:00:00Z,Segment-A,tok_1,75,60,false\n",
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


if __name__ == "__main__":
    unittest.main()
