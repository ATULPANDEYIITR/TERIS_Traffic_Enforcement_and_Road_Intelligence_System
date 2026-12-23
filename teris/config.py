"""Validated, versioned TERIS rule configuration."""

from __future__ import annotations

from dataclasses import dataclass
import json
from math import isfinite
from pathlib import Path
import re
from typing import Any


MAX_CONFIG_BYTES = 64 * 1024
DEFAULT_CONFIG_PATH = Path(__file__).resolve().parent.parent / "config" / "default_rules.json"
_VERSION_PATTERN = re.compile(r"^\d+\.\d+\.\d+$")
_TOP_LEVEL_FIELDS = {
    "schema_version",
    "rules_version",
    "minimum_evidence_confidence",
    "speed_severity",
    "time_bucket_minutes",
    "enabled_rules",
}
_RULE_FIELDS = {"high_ratio", "critical_ratio"}
_ENABLED_RULE_FIELDS = {"speeding", "red_light", "helmet", "seatbelt"}


class RuleConfigError(ValueError):
    """Raised when a rule configuration is invalid or unsafe to load."""


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise RuleConfigError(f"configuration contains duplicate key: {key}")
        result[key] = value
    return result


def _reject_constant(value: str) -> None:
    raise RuleConfigError(f"configuration contains non-finite number: {value}")


def _bounded_number(value: Any, field: str, minimum: float, maximum: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise RuleConfigError(f"{field} must be a finite number")
    try:
        number = float(value)
    except (OverflowError, ValueError) as exc:
        raise RuleConfigError(f"{field} must be between {minimum:g} and {maximum:g}") from exc
    if not isfinite(number) or not minimum <= number <= maximum:
        raise RuleConfigError(f"{field} must be between {minimum:g} and {maximum:g}")
    return number


@dataclass(frozen=True, slots=True)
class RuleConfig:
    schema_version: str = "1.0"
    rules_version: str = "1.0.0"
    minimum_evidence_confidence: float = 0.8
    high_speed_ratio: float = 1.25
    critical_speed_ratio: float = 1.5
    time_bucket_minutes: int = 60
    enable_speeding: bool = True
    enable_red_light: bool = True
    enable_helmet: bool = True
    enable_seatbelt: bool = True

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "rules_version": self.rules_version,
            "minimum_evidence_confidence": self.minimum_evidence_confidence,
            "speed_severity": {
                "high_ratio": self.high_speed_ratio,
                "critical_ratio": self.critical_speed_ratio,
            },
            "time_bucket_minutes": self.time_bucket_minutes,
            "enabled_rules": {
                "speeding": self.enable_speeding,
                "red_light": self.enable_red_light,
                "helmet": self.enable_helmet,
                "seatbelt": self.enable_seatbelt,
            },
        }


def load_rule_config(path: str | Path | None = None) -> RuleConfig:
    """Load a strict JSON rule file; no implicit environment or remote config is used."""
    source = Path(path) if path is not None else DEFAULT_CONFIG_PATH
    try:
        raw = source.read_bytes()
    except OSError as exc:
        raise OSError(f"cannot access rule configuration '{source}': {exc.strerror or exc}") from exc
    if len(raw) > MAX_CONFIG_BYTES:
        raise RuleConfigError(f"rule configuration exceeds {MAX_CONFIG_BYTES // 1024} KiB")
    if not raw:
        raise RuleConfigError("rule configuration is empty")
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise RuleConfigError("rule configuration must be UTF-8 encoded") from exc
    try:
        payload = json.loads(text, object_pairs_hook=_unique_object, parse_constant=_reject_constant)
    except RuleConfigError:
        raise
    except (json.JSONDecodeError, ValueError, RecursionError) as exc:
        raise RuleConfigError(f"invalid rule configuration JSON: {exc}") from exc

    if not isinstance(payload, dict):
        raise RuleConfigError("rule configuration must be a JSON object")
    unknown = set(payload) - _TOP_LEVEL_FIELDS
    missing = _TOP_LEVEL_FIELDS - set(payload)
    if unknown:
        raise RuleConfigError(f"unknown configuration field(s): {', '.join(sorted(unknown))}")
    if missing:
        raise RuleConfigError(f"missing configuration field(s): {', '.join(sorted(missing))}")

    schema_version = payload["schema_version"]
    rules_version = payload["rules_version"]
    if schema_version != "1.0":
        raise RuleConfigError("schema_version must be '1.0'")
    if not isinstance(rules_version, str) or not _VERSION_PATTERN.fullmatch(rules_version):
        raise RuleConfigError("rules_version must use semantic version format MAJOR.MINOR.PATCH")

    confidence = _bounded_number(payload["minimum_evidence_confidence"], "minimum_evidence_confidence", 0, 1)

    speed = payload["speed_severity"]
    if not isinstance(speed, dict):
        raise RuleConfigError("speed_severity must be a JSON object")
    if set(speed) != _RULE_FIELDS:
        raise RuleConfigError("speed_severity must contain exactly high_ratio and critical_ratio")
    high_ratio = _bounded_number(speed["high_ratio"], "speed_severity.high_ratio", 1.000001, 10)
    critical_ratio = _bounded_number(speed["critical_ratio"], "speed_severity.critical_ratio", 1.000001, 10)
    if critical_ratio <= high_ratio:
        raise RuleConfigError("speed_severity.critical_ratio must be greater than high_ratio")

    bucket = payload["time_bucket_minutes"]
    if isinstance(bucket, bool) or not isinstance(bucket, int) or not 1 <= bucket <= 1440:
        raise RuleConfigError("time_bucket_minutes must be an integer between 1 and 1440")

    enabled = payload["enabled_rules"]
    if not isinstance(enabled, dict) or set(enabled) != _ENABLED_RULE_FIELDS:
        raise RuleConfigError("enabled_rules must contain exactly speeding, red_light, helmet and seatbelt")
    if any(not isinstance(value, bool) for value in enabled.values()):
        raise RuleConfigError("every enabled_rules value must be true or false")

    return RuleConfig(
        schema_version=schema_version,
        rules_version=rules_version,
        minimum_evidence_confidence=confidence,
        high_speed_ratio=high_ratio,
        critical_speed_ratio=critical_ratio,
        time_bucket_minutes=bucket,
        enable_speeding=enabled["speeding"],
        enable_red_light=enabled["red_light"],
        enable_helmet=enabled["helmet"],
        enable_seatbelt=enabled["seatbelt"],
    )
