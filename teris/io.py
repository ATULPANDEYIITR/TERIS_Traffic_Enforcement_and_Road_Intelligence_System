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


def _reject_duplicate_json_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise EventValidationError(f"JSON object contains duplicate key: {key}")
        result[key] = value
    return result


def _reject_json_constant(value: str) -> None:
    raise EventValidationError(f"JSON numeric constant {value} is not permitted; use a finite number")


def paths_refer_to_same_file(first: str | Path, second: str | Path) -> bool:
    left = Path(first)
    right = Path(second)
    try:
        if left.resolve() == right.resolve():
            return True
        return left.exists() and right.exists() and os.path.samefile(left, right)
    except (OSError, RuntimeError):
        return left.absolute() == right.absolute()


def _csv_scalar_rows(text: str) -> list[dict[str, Any]]:
    try:
        reader = csv.DictReader(io.StringIO(text, newline=""), strict=True)
        if not reader.fieldnames:
            raise EventValidationError("CSV file must contain a header row")
        reader.fieldnames = [name.strip() for name in reader.fieldnames]
        if any(not name for name in reader.fieldnames):
            raise EventValidationError("CSV header contains an empty column name")
        if len(reader.fieldnames) != len(set(reader.fieldnames)):
            raise EventValidationError("CSV header contains duplicate column names")

        rows: list[dict[str, Any]] = []
        bool_fields = {"crossed_signal", "helmet_worn", "seatbelt_worn"}
        number_fields = {"observed_speed_kph", "speed_limit_kph", "evidence_confidence"}
        for row in reader:
            line_number = reader.line_num
            if None in row:
                raise EventValidationError(f"CSV row {line_number} has more values than the header")
            if any(value is None for value in row.values()):
                raise EventValidationError(f"CSV row {line_number} has fewer values than the header")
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
    except csv.Error as exc:
        raise EventValidationError(f"invalid CSV structure: {exc}") from exc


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
            decoded = json.loads(
                text,
                object_pairs_hook=_reject_duplicate_json_keys,
                parse_constant=_reject_json_constant,
            )
        except EventValidationError:
            raise
        except json.JSONDecodeError as exc:
            raise EventValidationError(f"invalid JSON at line {exc.lineno}, column {exc.colno}: {exc.msg}") from exc
        except ValueError as exc:
            raise EventValidationError(f"invalid JSON value: {exc}") from exc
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
