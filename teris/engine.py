"""Explainable traffic-event screening and road-level aggregation."""

from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone
from typing import Any, Iterable

from .models import TrafficEvent

RULE_VERSION = "1.1.1"
DISCLAIMER = (
    "Decision support only. A flagged observation is not proof of an offence. "
    "A trained human reviewer must inspect the original evidence and applicable law "
    "before any enforcement action."
)


def _speed_severity(observed: float, limit: float) -> str:
    ratio = observed / limit
    if ratio >= 1.5:
        return "critical"
    if ratio >= 1.25:
        return "high"
    return "moderate"


def assess_event(event: TrafficEvent, minimum_confidence: float = 0.8) -> dict[str, Any]:
    """Return explainable candidate flags; never determine guilt or issue penalties."""
    if not 0 <= minimum_confidence <= 1:
        raise ValueError("minimum_confidence must be between 0 and 1")

    violations: list[dict[str, Any]] = []
    if event.observed_speed_kph is not None and event.speed_limit_kph is not None:
        if event.observed_speed_kph > event.speed_limit_kph:
            violations.append({
                "rule_id": "SPEED-001",
                "type": "speeding",
                "severity": _speed_severity(event.observed_speed_kph, event.speed_limit_kph),
                "observed": event.observed_speed_kph,
                "threshold": event.speed_limit_kph,
                "explanation": "Observed speed is above the supplied road-segment speed limit.",
            })

    if event.signal_state == "RED" and event.crossed_signal:
        violations.append({
            "rule_id": "SIGNAL-001",
            "type": "red_light_crossing_candidate",
            "severity": "high",
            "observed": "RED signal with crossing indicator",
            "threshold": "No crossing while signal is RED",
            "explanation": "The supplied signal state and crossing indicator match the red-light screening rule.",
        })

    if event.vehicle_type == "two_wheeler" and event.helmet_worn is False:
        violations.append({
            "rule_id": "SAFETY-001",
            "type": "helmet_not_detected",
            "severity": "moderate",
            "observed": False,
            "threshold": True,
            "explanation": "The observation indicates that a helmet was not detected for an event classified as a two-wheeler.",
        })

    if event.vehicle_type == "car" and event.seatbelt_worn is False:
        violations.append({
            "rule_id": "SAFETY-002",
            "type": "seatbelt_not_detected",
            "severity": "moderate",
            "observed": False,
            "threshold": True,
            "explanation": "The observation indicates that a seatbelt was not detected for an event classified as a car.",
        })

    review_priority = (
        "priority_review" if event.evidence_confidence >= minimum_confidence
        else "low_confidence_manual_review"
    )
    return {
        "event_id": event.event_id,
        "timestamp": event.timestamp.isoformat().replace("+00:00", "Z"),
        "road_segment": event.road_segment,
        "vehicle_token": event.vehicle_token,
        "vehicle_type": event.vehicle_type,
        "evidence_confidence": event.evidence_confidence,
        "review_priority": review_priority if violations else "no_candidate_flag",
        "human_review_required": bool(violations),
        "violation_count": len(violations),
        "violations": violations,
    }


def build_report(events: Iterable[TrafficEvent], minimum_confidence: float = 0.8) -> dict[str, Any]:
    if not 0 <= minimum_confidence <= 1:
        raise ValueError("minimum_confidence must be between 0 and 1")
    event_list = list(events)
    if not event_list:
        raise ValueError("at least one event is required")

    assessments = [assess_event(event, minimum_confidence) for event in event_list]
    violation_types: Counter[str] = Counter()
    severity_counts: Counter[str] = Counter()
    road_segment_counts: dict[str, dict[str, int]] = {}
    for assessment in assessments:
        segment = assessment["road_segment"]
        segment_counts = road_segment_counts.setdefault(
            segment, {"event_count": 0, "flagged_event_count": 0, "candidate_flag_count": 0}
        )
        segment_counts["event_count"] += 1
        if assessment["human_review_required"]:
            segment_counts["flagged_event_count"] += 1
        segment_counts["candidate_flag_count"] += assessment["violation_count"]
        for violation in assessment["violations"]:
            violation_types[violation["type"]] += 1
            severity_counts[violation["severity"]] += 1

    flagged_events = sum(item["human_review_required"] for item in assessments)
    total_flags = sum(violation_types.values())
    return {
        "schema_version": "1.1",
        "engine_version": RULE_VERSION,
        "generated_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "disclaimer": DISCLAIMER,
        "configuration": {"minimum_evidence_confidence": minimum_confidence},
        "summary": {
            "total_events": len(assessments),
            "flagged_events": flagged_events,
            "unflagged_events": len(assessments) - flagged_events,
            "candidate_flags": total_flags,
            "human_review_required": flagged_events > 0,
        },
        "aggregates": {
            "by_violation_type": dict(sorted(violation_types.items())),
            "by_severity": dict(sorted(severity_counts.items())),
            "by_road_segment": {key: road_segment_counts[key] for key in sorted(road_segment_counts)},
        },
        "events": assessments,
    }
