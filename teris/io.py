"""Bounded input and atomic output helpers."""

from __future__ import annotations

import csv
import io
import json
import os
import tempfile
from pathlib import Path
from typing import Any

from .models import EventValidationError, TrafficEvent

MAX_INPUT_BYTES = 10 * 1024 * 1024
MAX_EVENTS = 50_000


def _csv_scalar_rows(text: str) -> list[dict[str, Any]]:
    reader = csv.DictReader(io.StringIO(text, newline=""))
    if not reader.fieldnames:
        raise EventValidationError("CSV file must contain a header row")
    if len(reader.fieldnames) != len(set(reader.fieldnames)):
        raise EventValidationError("CSV header contains duplicate column names")
    rows: list[dict[str, Any]] = []
    bool_fields = {"crossed_signal", "helmet_worn", "seatbelt_worn"}
    number_fields = {"observed_speed_kph", "speed_limit_kph", "evidence_confidence"}
    for line_number, row in enumerate(reader, start=2):
        if None in row:
            raise EventValidationError(f"CSV row {line_number} has more values than the header")
        converted: dict[str, Any] = {}
        for key, raw in row.items():
            value = raw.strip() if isinstance(raw, str) else raw
            if value == "":
                converted[key] = None
            elif key in bool_fields:
                lowered = value.lower()
                if lowered in {"true", "1", "yes"}:
                    converted[key] = True
                elif lowered in {"false", "0", "no"}:
                    converted[key] = False
                else:
                    raise EventValidationError(f"CSV row {line_number}: {key} must be true or false")
            elif key in number_fields:
                try:
                    converted[key] = float(value)
                except ValueError as exc:
                    raise EventValidationError(f"CSV row {line_number}: {key} must be numeric") from exc
            else:
                converted[key] = value
        rows.append(converted)
    return rows


def load_events(path: str | Path) -> list[TrafficEvent]:
    source = Path(path)
    try:
        with source.open("rb") as handle:
            raw = handle.read(MAX_INPUT_BYTES + 1)
    except OSError as exc:
        raise OSError(f"cannot access input file '{source}': {exc.strerror or exc}") from exc
    if len(raw) > MAX_INPUT_BYTES:
        raise EventValidationError(f"input exceeds the {MAX_INPUT_BYTES // (1024 * 1024)} MiB limit")
    if not raw:
        raise EventValidationError("input file is empty")

    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise EventValidationError("input must be UTF-8 encoded") from exc

    suffix = source.suffix.lower()
    if suffix == ".json":
        try:
            decoded = json.loads(text)
        except json.JSONDecodeError as exc:
            raise EventValidationError(f"invalid JSON at line {exc.lineno}, column {exc.colno}: {exc.msg}") from exc
        except RecursionError as exc:
            raise EventValidationError("JSON nesting is too deep") from exc
        if isinstance(decoded, dict) and set(decoded) == {"events"}:
            rows = decoded["events"]
        elif isinstance(decoded, list):
            rows = decoded
        else:
            raise EventValidationError("JSON input must be an array of events or an object containing only an 'events' array")
    elif suffix == ".csv":
        rows = _csv_scalar_rows(text)
    else:
        raise EventValidationError("supported input formats are .json and .csv")

    if not isinstance(rows, list):
        raise EventValidationError("events must be an array")
    if not rows:
        raise EventValidationError("input must contain at least one event")
    if len(rows) > MAX_EVENTS:
        raise EventValidationError(f"input exceeds the {MAX_EVENTS:,} event limit")

    events: list[TrafficEvent] = []
    seen_ids: set[str] = set()
    for index, row in enumerate(rows, start=1):
        try:
            event = TrafficEvent.from_mapping(row)
        except EventValidationError as exc:
            raise EventValidationError(f"event {index}: {exc}") from exc
        if event.event_id in seen_ids:
            raise EventValidationError(f"event {index}: duplicate event_id '{event.event_id}'")
        seen_ids.add(event.event_id)
        events.append(event)
    return events


def write_json_atomic(path: str | Path, payload: Any) -> None:
    destination = Path(path)
    parent = destination.parent
    if not parent.exists() or not parent.is_dir():
        raise OSError(f"output directory does not exist: '{parent}'")
    temporary_name: str | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", newline="\n", dir=parent,
            prefix=f".{destination.name}.", suffix=".tmp", delete=False,
        ) as handle:
            temporary_name = handle.name
            json.dump(payload, handle, indent=2, ensure_ascii=False, allow_nan=False)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary_name, destination)
    except (OSError, TypeError, ValueError):
        if temporary_name is not None:
            try:
                os.unlink(temporary_name)
            except OSError:
                pass
        raise
