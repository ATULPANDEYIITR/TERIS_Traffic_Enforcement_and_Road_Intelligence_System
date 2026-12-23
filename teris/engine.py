"""Explainable traffic-event screening and road-level aggregation."""

from __future__ import annotations

from collections import Counter
from datetime import date, datetime, time, timezone
from typing import Any, Iterable

from .config import RuleConfig
from .models import TrafficEvent

ENGINE_VERSION = "1.2.0"
DISCLAIMER = (
    "Decision support only. A flagged observation is not proof of an offence. "
    "A trained human reviewer must inspect the original evidence and applicable law "
    "before any enforcement action. Time-window analytics use UTC timestamps."
)


def _speed_severity(observed: float, limit: float, config: RuleConfig) -> str:
    ratio = observed / limit
    if ratio >= config.critical_speed_ratio:
        return "critical"
    if ratio >= config.high_speed_ratio:
        return "high"
    return "moderate"


def _time_bucket(timestamp: datetime, bucket_minutes: int) -> str:
    """Floor an aware UTC timestamp to a stable UTC minute bucket."""
    total_minutes = (timestamp.date().toordinal() - 1) * 1440 + timestamp.hour * 60 + timestamp.minute
    bucket_start = total_minutes - (total_minutes % bucket_minutes)
    day_number, minute_of_day = divmod(bucket_start, 1440)
    bucket_date = date.fromordinal(day_number + 1)
    start = datetime.combine(
        bucket_date,
        time(hour=minute_of_day // 60, minute=minute_of_day % 60),
        tzinfo=timezone.utc,
    )
    return start.isoformat().replace("+00:00", "Z")


def assess_event(
    event: TrafficEvent,
    minimum_confidence: float | None = None,
    rule_config: RuleConfig | None = None,
) -> dict[str, Any]:
    """Return explainable candidate flags; never determine guilt or issue penalties."""
    config = rule_config or RuleConfig()
    effective_confidence = config.minimum_evidence_confidence if minimum_confidence is None else minimum_confidence
    if not 0 <= effective_confidence <= 1:
        raise ValueError("minimum_confidence must be between 0 and 1")

    violations: list[dict[str, Any]] = []
    if config.enable_speeding and event.observed_speed_kph is not None and event.speed_limit_kph is not None:
        if event.observed_speed_kph > event.speed_limit_kph:
            violations.append({
                "rule_id": "SPEED-001",
                "type": "speeding",
                "severity": _speed_severity(event.observed_speed_kph, event.speed_limit_kph, config),
                "observed": event.observed_speed_kph,
                "threshold": event.speed_limit_kph,
                "explanation": "Observed speed is above the supplied road-segment speed limit.",
            })

    if config.enable_red_light and event.signal_state == "RED" and event.crossed_signal:
        violations.append({
            "rule_id": "SIGNAL-001",
            "type": "red_light_crossing_candidate",
            "severity": "high",
            "observed": "RED signal with crossing indicator",
            "threshold": "No crossing while signal is RED",
            "explanation": "The supplied signal state and crossing indicator match the red-light screening rule.",
        })

    if config.enable_helmet and event.vehicle_type == "two_wheeler" and event.helmet_worn is False:
        violations.append({
            "rule_id": "SAFETY-001",
            "type": "helmet_not_detected",
            "severity": "moderate",
            "observed": False,
            "threshold": True,
            "explanation": "The observation indicates that a helmet was not detected for an event classified as a two-wheeler.",
        })

    if config.enable_seatbelt and event.vehicle_type == "car" and event.seatbelt_worn is False:
        violations.append({
            "rule_id": "SAFETY-002",
            "type": "seatbelt_not_detected",
            "severity": "moderate",
            "observed": False,
            "threshold": True,
            "explanation": "The observation indicates that a seatbelt was not detected for an event classified as a car.",
        })

    review_priority = (
        "priority_review" if event.evidence_confidence >= effective_confidence
        else "low_confidence_manual_review"
    )
    return {
        "event_id": event.event_id,
        "timestamp": event.timestamp.isoformat().replace("+00:00", "Z"),
        "time_window_utc": _time_bucket(event.timestamp, config.time_bucket_minutes),
        "road_segment": event.road_segment,
        "vehicle_token": event.vehicle_token,
        "vehicle_type": event.vehicle_type,
        "evidence_confidence": event.evidence_confidence,
        "review_priority": review_priority if violations else "no_candidate_flag",
        "human_review_required": bool(violations),
        "violation_count": len(violations),
        "violations": violations,
    }


def _coverage_metric(applicable: int, observed: int) -> dict[str, Any]:
    return {
        "applicable_events": applicable,
        "observed_events": observed,
        "missing_events": applicable - observed,
        "coverage_percent": round(observed / applicable * 100, 2) if applicable else None,
    }


def _data_quality(events: list[TrafficEvent]) -> dict[str, Any]:
    total = len(events)
    speed_observed = sum(event.observed_speed_kph is not None and event.speed_limit_kph is not None for event in events)
    signal_observed = sum(event.signal_state is not None for event in events)
    class_observed = sum(event.vehicle_type is not None for event in events)
    two_wheeler_events = [event for event in events if event.vehicle_type == "two_wheeler"]
    car_events = [event for event in events if event.vehicle_type == "car"]
    helmet_observed = sum(event.helmet_worn is not None for event in two_wheeler_events)
    seatbelt_observed = sum(event.seatbelt_worn is not None for event in car_events)
    return {
        "total_events": total,
        "field_coverage": {
            "speed_measurement": _coverage_metric(total, speed_observed),
            "signal_state": _coverage_metric(total, signal_observed),
            "vehicle_type": _coverage_metric(total, class_observed),
            "helmet_observation": _coverage_metric(len(two_wheeler_events), helmet_observed),
            "seatbelt_observation": _coverage_metric(len(car_events), seatbelt_observed),
        },
        "notes": [
            "Equipment observation coverage is calculated only for events with an applicable classified vehicle type.",
            "A null observation is unknown and is not treated as evidence of a violation.",
        ],
    }


def build_report(
    events: Iterable[TrafficEvent],
    minimum_confidence: float | None = None,
    rule_config: RuleConfig | None = None,
) -> dict[str, Any]:
    config = rule_config or RuleConfig()
    effective_confidence = config.minimum_evidence_confidence if minimum_confidence is None else minimum_confidence
    if not 0 <= effective_confidence <= 1:
        raise ValueError("minimum_confidence must be between 0 and 1")
    event_list = list(events)
    if not event_list:
        raise ValueError("at least one event is required")

    assessments = [assess_event(event, effective_confidence, config) for event in event_list]
    violation_types: Counter[str] = Counter()
    severity_counts: Counter[str] = Counter()
    road_segment_counts: dict[str, dict[str, int]] = {}
    time_window_counts: dict[str, dict[str, int]] = {}
    for assessment in assessments:
        segment = assessment["road_segment"]
        segment_counts = road_segment_counts.setdefault(
            segment, {"event_count": 0, "flagged_event_count": 0, "candidate_flag_count": 0}
        )
        segment_counts["event_count"] += 1
        if assessment["human_review_required"]:
            segment_counts["flagged_event_count"] += 1
        segment_counts["candidate_flag_count"] += assessment["violation_count"]

        bucket = assessment["time_window_utc"]
        bucket_counts = time_window_counts.setdefault(
            bucket, {"event_count": 0, "flagged_event_count": 0, "candidate_flag_count": 0}
        )
        bucket_counts["event_count"] += 1
        if assessment["human_review_required"]:
            bucket_counts["flagged_event_count"] += 1
        bucket_counts["candidate_flag_count"] += assessment["violation_count"]

        for violation in assessment["violations"]:
            violation_types[violation["type"]] += 1
            severity_counts[violation["severity"]] += 1

    flagged_events = sum(item["human_review_required"] for item in assessments)
    total_flags = sum(violation_types.values())
    return {
        "schema_version": "1.2",
        "engine_version": ENGINE_VERSION,
        "generated_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "disclaimer": DISCLAIMER,
        "configuration": {
            **config.to_dict(),
            "effective_minimum_evidence_confidence": effective_confidence,
        },
        "summary": {
            "total_events": len(assessments),
            "flagged_events": flagged_events,
            "unflagged_events": len(assessments) - flagged_events,
            "candidate_flags": total_flags,
            "human_review_required": flagged_events > 0,
        },
        "data_quality": _data_quality(event_list),
        "aggregates": {
            "by_violation_type": dict(sorted(violation_types.items())),
            "by_severity": dict(sorted(severity_counts.items())),
            "by_road_segment": {key: road_segment_counts[key] for key in sorted(road_segment_counts)},
            "by_time_window_utc": {key: time_window_counts[key] for key in sorted(time_window_counts)},
        },
        "events": assessments,
    }
