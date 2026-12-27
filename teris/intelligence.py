"""Operational review queues and road-segment intelligence derived from TERIS reports.

Scores are transparent ordering aids for trained reviewers. They are not probabilities,
findings of guilt, or automated enforcement decisions.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping
from datetime import datetime, timezone
from math import isfinite
from typing import Any

INTELLIGENCE_VERSION = "1.0.0"
SEVERITY_WEIGHTS = {"critical": 100, "high": 60, "moderate": 30}
SEVERITY_ORDER = {"critical": 3, "high": 2, "moderate": 1}
LOW_COVERAGE_THRESHOLD = 90.0
SMALL_SAMPLE_THRESHOLD = 20


def _require_mapping(value: Any, label: str) -> Mapping[str, Any]:
    if not isinstance(value, Mapping):
        raise ValueError(f"{label} must be an object")
    return value


def _rate(numerator: int, denominator: int) -> float:
    return round(numerator / denominator * 100, 2) if denominator else 0.0


def _rank_segments(counts: dict[str, dict[str, Any]], top_n: int) -> list[dict[str, Any]]:
    rows = []
    for name, item in counts.items():
        events = item["event_count"]
        rows.append({
            "road_segment": name,
            "event_count": events,
            "flagged_event_count": item["flagged_event_count"],
            "candidate_flag_count": item["candidate_flag_count"],
            "flagged_event_rate_percent": _rate(item["flagged_event_count"], events),
            "candidate_flags_per_100_events": round(item["candidate_flag_count"] / events * 100, 2),
            "severity_score": item["severity_score"],
            "severity_counts": dict(sorted(item["severity_counts"].items())),
            "highest_severity": item["highest_severity"],
            "small_sample_warning": events < SMALL_SAMPLE_THRESHOLD,
        })
    rows.sort(key=lambda row: (
        -row["severity_score"], -row["flagged_event_rate_percent"],
        -row["flagged_event_count"], -row["event_count"], row["road_segment"],
    ))
    return [{"rank": index, **row} for index, row in enumerate(rows[:top_n], start=1)]


def _rank_windows(counts: dict[str, dict[str, Any]], top_n: int) -> list[dict[str, Any]]:
    rows = []
    for window, item in counts.items():
        events = item["event_count"]
        rows.append({
            "time_window_utc": window,
            "event_count": events,
            "flagged_event_count": item["flagged_event_count"],
            "candidate_flag_count": item["candidate_flag_count"],
            "flagged_event_rate_percent": _rate(item["flagged_event_count"], events),
            "severity_score": item["severity_score"],
            "severity_counts": dict(sorted(item["severity_counts"].items())),
        })
    rows.sort(key=lambda row: (
        -row["severity_score"], -row["flagged_event_rate_percent"],
        -row["event_count"], row["time_window_utc"],
    ))
    return [{"rank": index, **row} for index, row in enumerate(rows[:top_n], start=1)]


def build_intelligence(report: Mapping[str, Any], top_n: int = 25) -> dict[str, Any]:
    """Build a privacy-minimized review brief from a validated TERIS analysis report."""
    if isinstance(top_n, bool) or not isinstance(top_n, int) or not 1 <= top_n <= 1000:
        raise ValueError("top_n must be an integer between 1 and 1000")
    report = _require_mapping(report, "report")
    summary = _require_mapping(report.get("summary"), "report.summary")
    configuration = _require_mapping(report.get("configuration"), "report.configuration")
    events = report.get("events")
    if not isinstance(events, list) or not events:
        raise ValueError("report.events must be a non-empty array")

    confidence_threshold = configuration.get("effective_minimum_evidence_confidence", 0.8)
    if (
        isinstance(confidence_threshold, bool)
        or not isinstance(confidence_threshold, (int, float))
        or not isfinite(float(confidence_threshold))
        or not 0 <= confidence_threshold <= 1
    ):
        raise ValueError("report confidence threshold must be between 0 and 1")

    queue: list[dict[str, Any]] = []
    segment_counts: dict[str, dict[str, Any]] = {}
    window_counts: dict[str, dict[str, Any]] = {}

    for index, raw_event in enumerate(events):
        event = _require_mapping(raw_event, f"report.events[{index}]")
        event_id, timestamp = event.get("event_id"), event.get("timestamp")
        segment, time_window = event.get("road_segment"), event.get("time_window_utc")
        violations, confidence = event.get("violations"), event.get("evidence_confidence")
        if not all(isinstance(value, str) and value for value in (event_id, timestamp, segment, time_window)):
            raise ValueError(f"report.events[{index}] is missing event identity or time/segment fields")
        if not isinstance(violations, list):
            raise ValueError(f"report.events[{index}].violations must be an array")
        if (
            isinstance(confidence, bool)
            or not isinstance(confidence, (int, float))
            or not isfinite(float(confidence))
            or not 0 <= confidence <= 1
        ):
            raise ValueError(f"report.events[{index}].evidence_confidence must be between 0 and 1")

        segment_item = segment_counts.setdefault(segment, {
            "event_count": 0, "flagged_event_count": 0, "candidate_flag_count": 0,
            "severity_score": 0, "severity_counts": Counter(), "highest_severity": None,
        })
        window_item = window_counts.setdefault(time_window, {
            "event_count": 0, "flagged_event_count": 0, "candidate_flag_count": 0,
            "severity_score": 0, "severity_counts": Counter(),
        })
        segment_item["event_count"] += 1
        window_item["event_count"] += 1

        details = []
        score = 0
        severity_values = []
        for violation_index, raw_violation in enumerate(violations):
            violation = _require_mapping(raw_violation, f"report.events[{index}].violations[{violation_index}]")
            severity = violation.get("severity")
            if severity not in SEVERITY_WEIGHTS:
                raise ValueError(f"unsupported candidate severity: {severity!r}")
            rule_id, candidate_type, explanation = (
                violation.get("rule_id"), violation.get("type"), violation.get("explanation")
            )
            if not all(isinstance(value, str) and value for value in (rule_id, candidate_type, explanation)):
                raise ValueError("candidate rule_id, type and explanation must be non-empty strings")
            details.append({
                "rule_id": rule_id, "type": candidate_type, "severity": severity, "explanation": explanation,
            })
            score += SEVERITY_WEIGHTS[severity]
            severity_values.append(severity)
            segment_item["severity_counts"][severity] += 1
            window_item["severity_counts"][severity] += 1

        candidate_count = len(details)
        if candidate_count:
            segment_item["flagged_event_count"] += 1
            segment_item["candidate_flag_count"] += candidate_count
            segment_item["severity_score"] += score
            window_item["flagged_event_count"] += 1
            window_item["candidate_flag_count"] += candidate_count
            window_item["severity_score"] += score
            highest = max(severity_values, key=lambda value: SEVERITY_ORDER[value])
            current = segment_item["highest_severity"]
            if current is None or SEVERITY_ORDER[highest] > SEVERITY_ORDER[current]:
                segment_item["highest_severity"] = highest

            low_confidence = confidence < confidence_threshold
            high_severity = any(value in {"critical", "high"} for value in severity_values)
            reasons = ["candidate flags always require trained human review"]
            if high_severity:
                reasons.append("one or more high/critical candidates are present")
            if low_confidence:
                reasons.append("evidence confidence is below the configured review threshold")
            queue.append({
                "event_id": event_id,
                "timestamp": timestamp,
                "road_segment": segment,
                "triage_tier": "urgent" if high_severity else "routine",
                "severity_score": score,
                "highest_severity": highest,
                "candidate_flag_count": candidate_count,
                "evidence_confidence": round(float(confidence), 4),
                "evidence_review_status": "verification_required" if low_confidence else "threshold_met",
                "review_priority": event.get("review_priority", "manual_review"),
                "review_reasons": reasons,
                "candidate_details": details,
            })

    queue.sort(key=lambda item: (
        -item["severity_score"], -item["candidate_flag_count"],
        item["evidence_confidence"], item["timestamp"], item["event_id"],
    ))

    data_quality = _require_mapping(report.get("data_quality", {}), "report.data_quality")
    coverage = _require_mapping(data_quality.get("field_coverage", {}), "report.data_quality.field_coverage")
    coverage_alerts = []
    for field, raw_metric in coverage.items():
        metric = _require_mapping(raw_metric, f"field coverage for {field}")
        percent = metric.get("coverage_percent")
        if percent is None:
            continue
        if isinstance(percent, bool) or not isinstance(percent, (int, float)) or not isfinite(float(percent)):
            raise ValueError(f"field coverage for {field} has an invalid percentage")
        if percent < LOW_COVERAGE_THRESHOLD:
            coverage_alerts.append({
                "field": field,
                "coverage_percent": round(float(percent), 2),
                "missing_events": metric.get("missing_events"),
                "applicable_events": metric.get("applicable_events"),
                "attention_level": "high" if percent < 70 else "review",
                "message": "Check source availability and sensor/data collection quality; missing observations remain unknown.",
            })
    coverage_alerts.sort(key=lambda item: (item["coverage_percent"], item["field"]))

    returned_queue = queue[:top_n]
    now = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    return {
        "schema_version": "1.0",
        "intelligence_version": INTELLIGENCE_VERSION,
        "generated_at": now,
        "source_report": {
            "engine_version": report.get("engine_version"),
            "generated_at": report.get("generated_at"),
            "total_events": summary.get("total_events", len(events)),
            "flagged_events": summary.get("flagged_events", len(queue)),
            "candidate_flags": summary.get("candidate_flags"),
        },
        "review_queue": {
            "total_items": len(queue),
            "returned_items": len(returned_queue),
            "omitted_items": len(queue) - len(returned_queue),
            "items": returned_queue,
        },
        "road_segment_hotspots": _rank_segments(segment_counts, top_n),
        "time_window_hotspots_utc": _rank_windows(window_counts, top_n),
        "data_quality_alerts": coverage_alerts,
        "methodology": {
            "severity_weights": dict(SEVERITY_WEIGHTS),
            "low_coverage_alert_below_percent": LOW_COVERAGE_THRESHOLD,
            "small_segment_sample_below_events": SMALL_SAMPLE_THRESHOLD,
            "confidence_threshold": confidence_threshold,
            "score_interpretation": "Severity-weighted review ordering aid only; not a probability, legal finding or measure of guilt.",
            "privacy": "Vehicle tokens and raw identity data are not copied into this intelligence brief.",
            "human_review": "Every candidate remains subject to trained human review before any operational decision.",
        },
    }
