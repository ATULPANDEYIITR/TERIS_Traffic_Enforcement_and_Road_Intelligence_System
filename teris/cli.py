"""Command-line interface for the TERIS screening engine."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys
from typing import Sequence

from . import __version__
from .config import RuleConfig, load_rule_config
from .engine import build_report
from .intelligence import build_intelligence
from .io import load_events, paths_refer_to_same_file, write_json_atomic


def _confidence_value(value: str) -> float:
    try:
        parsed = float(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("confidence must be a number between 0 and 1") from exc
    if not 0 <= parsed <= 1:
        raise argparse.ArgumentTypeError("confidence must be between 0 and 1")
    return parsed


def _positive_int(value: str) -> int:
    try:
        parsed = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("top must be an integer between 1 and 1000") from exc
    if not 1 <= parsed <= 1000:
        raise argparse.ArgumentTypeError("top must be an integer between 1 and 1000")
    return parsed


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="teris",
        description="Screen traffic observations and produce human-review intelligence reports.",
        epilog="TERIS flags candidates only. It does not identify people, establish guilt, or issue penalties.",
    )
    parser.add_argument("--version", action="version", version=f"TERIS {__version__}")
    commands = parser.add_subparsers(dest="command", required=True)

    analyze = commands.add_parser("analyze", help="analyze a JSON or CSV observation file")
    analyze.add_argument("input", type=Path, help="input .json or .csv file")
    analyze.add_argument("--output", "-o", type=Path, help="write report JSON to this path instead of stdout")
    analyze.add_argument("--config", type=Path, help="JSON rule configuration (defaults to config/default_rules.json)")
    analyze.add_argument("--min-confidence", type=_confidence_value, help="override the configured review-priority threshold")

    validate = commands.add_parser("validate", help="validate an input file without screening it")
    validate.add_argument("input", type=Path, help="input .json or .csv file")

    validate_config = commands.add_parser("validate-config", help="validate a JSON rule configuration")
    validate_config.add_argument("--config", type=Path, help="configuration file (defaults to config/default_rules.json)")

    demo = commands.add_parser("demo", help="run the bundled synthetic observation dataset")
    demo.add_argument("--output", "-o", type=Path, help="write report JSON to this path instead of stdout")
    demo.add_argument("--config", type=Path, help="JSON rule configuration (defaults to config/default_rules.json)")
    demo.add_argument("--min-confidence", type=_confidence_value, help="override the configured review-priority threshold")

    intelligence = commands.add_parser("intelligence", help="build a privacy-minimized review queue and hotspot brief")
    intelligence.add_argument("input", type=Path, help="input .json or .csv observation file")
    intelligence.add_argument("--output", "-o", type=Path, help="write intelligence JSON to this path instead of stdout")
    intelligence.add_argument("--config", type=Path, help="JSON rule configuration (defaults to config/default_rules.json)")
    intelligence.add_argument("--min-confidence", type=_confidence_value, help="override the configured review-priority threshold")
    intelligence.add_argument("--top", type=_positive_int, default=25, help="maximum queue and hotspot rows to return (1-1000; default: 25)")
    return parser


def _effective_confidence(explicit: float | None, config: RuleConfig) -> float:
    if explicit is not None:
        return explicit
    raw = os.environ.get("TERIS_MIN_CONFIDENCE")
    if raw is None:
        return config.minimum_evidence_confidence
    try:
        return _confidence_value(raw)
    except argparse.ArgumentTypeError as exc:
        raise ValueError(f"invalid TERIS_MIN_CONFIDENCE: {exc}") from exc


def _emit_report(report: dict, output: Path | None) -> None:
    if output is None:
        json.dump(report, sys.stdout, indent=2, ensure_ascii=False, allow_nan=False)
        sys.stdout.write("\n")
    else:
        write_json_atomic(output, report)
        print(f"Report written to {output}")


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "validate":
            events = load_events(args.input)
            print(f"Valid: {len(events)} event(s).")
            return 0
        if args.command == "validate-config":
            config = load_rule_config(args.config)
            print(f"Valid rule configuration {config.rules_version} (schema {config.schema_version}).")
            return 0

        config = load_rule_config(args.config)
        confidence = _effective_confidence(args.min_confidence, config)
        input_path = (
            Path(__file__).resolve().parent.parent / "data" / "sample_events.json"
            if args.command == "demo" else args.input
        )
        if args.output is not None and paths_refer_to_same_file(args.output, input_path):
            raise ValueError("output path must not overwrite the input file")
        events = load_events(input_path)
        report = build_report(events, confidence, config)
        output = build_intelligence(report, top_n=args.top) if args.command == "intelligence" else report
        _emit_report(output, args.output)
        return 0
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
