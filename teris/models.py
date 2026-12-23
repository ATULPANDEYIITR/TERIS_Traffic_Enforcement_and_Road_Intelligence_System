"""Strict, privacy-conscious input models for TERIS."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from math import isfinite
from typing import Any, Mapping
import re


class EventValidationError(ValueError):
    """Raised when a traffic observation does not match the input contract."""


_ALLOWED_FIELDS = {
    "event_id",
    "timestamp",
    "road_segment",
    "vehicle_token",
    "vehicle_type",
    "observed_speed_kph",
    "speed_limit_kph",
    "signal_state",
    "crossed_signal",
    "helmet_worn",
    "seatbelt_worn",
    "evidence_confidence",
}
_REQUIRED_FIELDS = {"event_id", "timestamp", "road_segment", "vehicle_token"}
_EVENT_ID_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,63}$")
_VEHICLE_TOKEN_PATTERN = re.compile(r"^(?:(?:tok_|anon_)[A-Fa-f0-9]{16,64}|demo-[A-Za-z0-9][A-Za-z0-9._:-]{5,60})$")
_VEHICLE_TYPES = {"two_wheeler", "car", "truck", "bus", "van", "other"}


def _required_text(value: Any, field: str, max_length: int) -> str:
    if not isinstance(value, str):
        raise EventValidationError(f"{field} must be a string")
    value = value.strip()
    if not value:
        raise EventValidationError(f"{field} cannot be empty")
    if len(value) > max_length:
        raise EventValidationError(f"{field} exceeds {max_length} characters")
    try:
        value.encode("utf-8")
    except UnicodeEncodeError as exc:
        raise EventValidationError(f"{field} contains invalid Unicode text") from exc
    return value


def _optional_number(value: Any, field: str, minimum: float, maximum: float) -> float | None:
    if value is None or value == "":
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise EventValidationError(f"{field} must be a number")
    try:
        result = float(value)
    except (OverflowError, ValueError) as exc:
        raise EventValidationError(f"{field} must be between {minimum:g} and {maximum:g}") from exc
    if not isfinite(result) or not minimum <= result <= maximum:
        raise EventValidationError(f"{field} must be between {minimum:g} and {maximum:g}")
    return result


def _optional_bool(value: Any, field: str, default: bool | None = None) -> bool | None:
    if value is None or value == "":
        return default
    if not isinstance(value, bool):
        raise EventValidationError(f"{field} must be true, false, or null")
    return value


def _timestamp(value: Any) -> datetime:
    if not isinstance(value, str):
        raise EventValidationError("timestamp must be an ISO 8601 string with a timezone")
    text = value.strip()
    if len(text) > 64:
        raise EventValidationError("timestamp exceeds 64 characters")
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError as exc:
        raise EventValidationError("timestamp must be a valid ISO 8601 timestamp") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise EventValidationError("timestamp must include a timezone offset")
    return parsed.astimezone(timezone.utc)


@dataclass(frozen=True, slots=True)
class TrafficEvent:
    """A single observation identified only by a pseudonymous vehicle token."""

    event_id: str
    timestamp: datetime
    road_segment: str
    vehicle_token: str
    observed_speed_kph: float | None = None
    speed_limit_kph: float | None = None
    signal_state: str | None = None
    crossed_signal: bool = False
    helmet_worn: bool | None = None
    seatbelt_worn: bool | None = None
    evidence_confidence: float = 1.0
    vehicle_type: str | None = None

    @classmethod
    def from_mapping(cls, payload: Mapping[str, Any]) -> "TrafficEvent":
        if not isinstance(payload, Mapping):
            raise EventValidationError("each event must be a JSON object or CSV row")

        unknown = set(payload) - _ALLOWED_FIELDS
        if unknown:
            raise EventValidationError(f"unknown field(s): {', '.join(sorted(map(str, unknown)))}")
        missing = _REQUIRED_FIELDS - set(payload)
        if missing:
            raise EventValidationError(f"missing required field(s): {', '.join(sorted(missing))}")

        event_id = _required_text(payload["event_id"], "event_id", 64)
        vehicle_token = _required_text(payload["vehicle_token"], "vehicle_token", 64)
        if not _EVENT_ID_PATTERN.fullmatch(event_id):
            raise EventValidationError("event_id may contain only letters, digits, dot, underscore, colon, and hyphen")
        if not _VEHICLE_TOKEN_PATTERN.fullmatch(vehicle_token):
            raise EventValidationError("vehicle_token must be an opaque token: tok_/anon_ plus 16-64 hex characters, or a demo- token; never supply a registration plate or personal identifier")

        vehicle_type = payload.get("vehicle_type")
        if vehicle_type is not None and vehicle_type != "":
            vehicle_type = _required_text(vehicle_type, "vehicle_type", 32).lower()
            if vehicle_type not in _VEHICLE_TYPES:
                raise EventValidationError("vehicle_type must be two_wheeler, car, truck, bus, van, other, or null")
        else:
            vehicle_type = None

        road_segment = _required_text(payload["road_segment"], "road_segment", 120)
        if any(ord(char) < 32 or 0x7F <= ord(char) <= 0x9F for char in road_segment):
            raise EventValidationError("road_segment contains control characters")

        observed_speed = _optional_number(payload.get("observed_speed_kph"), "observed_speed_kph", 0, 400)
        speed_limit = _optional_number(payload.get("speed_limit_kph"), "speed_limit_kph", 5, 200)
        if (observed_speed is None) != (speed_limit is None):
            raise EventValidationError("observed_speed_kph and speed_limit_kph must be provided together")

        signal_state = payload.get("signal_state")
        if signal_state is not None and signal_state != "":
            signal_state = _required_text(signal_state, "signal_state", 8).upper()
            if signal_state not in {"RED", "AMBER", "GREEN"}:
                raise EventValidationError("signal_state must be RED, AMBER, GREEN, or null")
        else:
            signal_state = None

        crossed_signal = _optional_bool(payload.get("crossed_signal"), "crossed_signal", False)
        helmet_worn = _optional_bool(payload.get("helmet_worn"), "helmet_worn")
        seatbelt_worn = _optional_bool(payload.get("seatbelt_worn"), "seatbelt_worn")
        confidence = payload.get("evidence_confidence", 1.0)
        if isinstance(confidence, bool) or not isinstance(confidence, (int, float)):
            raise EventValidationError("evidence_confidence must be a number between 0 and 1")
        try:
            confidence = float(confidence)
        except (OverflowError, ValueError) as exc:
            raise EventValidationError("evidence_confidence must be a number between 0 and 1") from exc
        if not isfinite(confidence) or not 0 <= confidence <= 1:
            raise EventValidationError("evidence_confidence must be a number between 0 and 1")

        return cls(
            event_id=event_id,
            timestamp=_timestamp(payload["timestamp"]),
            road_segment=road_segment,
            vehicle_token=vehicle_token,
            vehicle_type=vehicle_type,
            observed_speed_kph=observed_speed,
            speed_limit_kph=speed_limit,
            signal_state=signal_state,
            crossed_signal=crossed_signal,
            helmet_worn=helmet_worn,
            seatbelt_worn=seatbelt_worn,
            evidence_confidence=confidence,
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "event_id": self.event_id,
            "timestamp": self.timestamp.isoformat().replace("+00:00", "Z"),
            "road_segment": self.road_segment,
            "vehicle_token": self.vehicle_token,
            "vehicle_type": self.vehicle_type,
            "observed_speed_kph": self.observed_speed_kph,
            "speed_limit_kph": self.speed_limit_kph,
            "signal_state": self.signal_state,
            "crossed_signal": self.crossed_signal,
            "helmet_worn": self.helmet_worn,
            "seatbelt_worn": self.seatbelt_worn,
            "evidence_confidence": self.evidence_confidence,
        }
