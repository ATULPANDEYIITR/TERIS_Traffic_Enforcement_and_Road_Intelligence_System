# TERIS - Traffic Enforcement and Road Intelligence System

TERIS is a local, privacy-conscious traffic observation screening prototype. It validates structured road observations, raises explainable candidate flags, and summarizes patterns by road segment, rule and severity. It supports trained human review; it does not replace it.

**Important:** a candidate flag is not proof of an offence. TERIS does not identify people, recognize registration plates, issue challans or fines, collect payments, or connect to live camera or enforcement systems. An authorized human reviewer must check the original evidence, sensor calibration, signage and applicable law before taking any action.

## Features

- Python 3.11+ batch analysis for JSON and CSV, with no third-party runtime dependencies.
- Strict validation for required fields, timezone-aware timestamps, numeric ranges, confidence values, unknown fields, duplicate JSON keys, non-finite JSON numbers and malformed CSV.
- Explainable candidate rules for speeding, red-light crossing, helmet observations and seatbelt observations.
- Vehicle-class-aware equipment screening. Unknown vehicle classes do not trigger helmet or seatbelt flags.
- Confidence-based review triage. Low-confidence candidates remain in the report and are marked for manual review.
- Aggregates by candidate type, severity and road segment, with machine-readable JSON output.
- C++17 edge-side speed screening utility with bounded numeric inputs and native tests.
- Synthetic demonstration data, automated tests, GitHub Actions CI and a non-root Docker image.

## Requirements

- Python 3.11 or newer.
- CMake 3.20 or newer and a C++17 compiler for the optional native utility.
- Docker for the optional container workflow.

## Quick start

Run from the repository root:

```bash
python main.py --version
python main.py validate data/sample_events.json
python main.py demo
```

To save a demo report:

```bash
python -c "from pathlib import Path; Path('reports').mkdir(exist_ok=True)"
python main.py demo --output reports/demo-report.json
```

Analyze your own observations:

```bash
python main.py analyze path/to/events.json --output reports/analysis.json
python main.py analyze path/to/events.csv --min-confidence 0.85
```

The report is written to stdout unless `--output` is provided. The output directory must already exist. TERIS returns exit code `0` for successful commands and `2` for invalid input or I/O errors. Equivalent module invocation:

```bash
python -m teris demo
```

## Input format

JSON may be an array of event objects or an object containing only an `events` array. CSV uses the same field names as the JSON object. Each event must include the required fields below.

| Field | Type | Requirement |
|---|---|---|
| `event_id` | string | Required; unique per input file, maximum 64 characters. |
| `timestamp` | ISO 8601 string | Required; include `Z` or a timezone offset. Reports normalize it to UTC. |
| `road_segment` | string | Required; 1-120 characters. |
| `vehicle_token` | string | Required; production tokens use `tok_` or `anon_` followed by 16-64 hexadecimal characters. Synthetic demo tokens use `demo-`. Never use a registration plate or personal identifier. |

Optional fields:

| Field | Type | Requirement |
|---|---|---|
| `vehicle_type` | enum or null | `two_wheeler`, `car`, `truck`, `bus`, `van`, or `other`. Equipment rules are skipped when class is unknown or not applicable. |
| `observed_speed_kph` | number or null | 0-400. Must be supplied with `speed_limit_kph`. |
| `speed_limit_kph` | number or null | 5-200. Must be supplied with `observed_speed_kph`. |
| `signal_state` | `RED`, `AMBER`, `GREEN`, or null | Optional. |
| `crossed_signal` | boolean | Defaults to `false`. |
| `helmet_worn` | boolean or null | `false` creates a candidate flag only for `two_wheeler`. |
| `seatbelt_worn` | boolean or null | `false` creates a candidate flag only for `car`. |
| `evidence_confidence` | number | 0-1, defaults to `1.0`. Used only to prioritize review. |

Example:

```json
{
  "events": [
    {
      "event_id": "EVT-0001",
      "timestamp": "2026-12-23T08:15:00+05:30",
      "road_segment": "Ring Road / Segment-C",
      "vehicle_token": "tok_7d31a2e4c6f809ab",
      "vehicle_type": "car",
      "observed_speed_kph": 74,
      "speed_limit_kph": 60,
      "signal_state": "GREEN",
      "crossed_signal": false,
      "helmet_worn": null,
      "seatbelt_worn": true,
      "evidence_confidence": 0.94
    }
  ]
}
```

Input is limited to 10 MiB and 50,000 events per file. Only `.json` and `.csv` files are accepted. Duplicate JSON object keys, `NaN`/`Infinity`, duplicate or empty CSV headers, malformed quoted CSV and rows with missing or extra cells are rejected. Unknown input fields are rejected so unexpected data is not silently carried into output reports. Token format validation does not prove anonymization: generate random tokens that cannot be reversed or linked without separately protected mapping data, and never use identifiers or registration plates as token material.

## Candidate rules and review behavior

| Rule ID | Candidate condition | Severity |
|---|---|---|
| `SPEED-001` | Observed speed is greater than the supplied speed limit. | Moderate, high or critical based on the speed-to-limit ratio. |
| `SIGNAL-001` | Signal state is `RED` and the crossing indicator is `true`. | High. |
| `SAFETY-001` | `vehicle_type` is `two_wheeler` and `helmet_worn` is `false`. | Moderate. |
| `SAFETY-002` | `vehicle_type` is `car` and `seatbelt_worn` is `false`. | Moderate. |

Road-segment aggregates report three separate measures: `event_count` counts all input observations for the segment, `flagged_event_count` counts observations with at least one candidate, and `candidate_flag_count` counts all candidate rules matched. The rule set is a demonstration baseline, not a statement of applicable law. Configure road limits and enforcement criteria from authoritative, jurisdiction-specific sources before any operational use. Unknown vehicle classes and unknown helmet or seatbelt observations are not inferred as violations.

All candidate flags require human review. `TERIS_MIN_CONFIDENCE` or `--min-confidence` changes only review priority; it never hides low-confidence candidates or authorizes automated action.

## Configuration

TERIS reads the `TERIS_MIN_CONFIDENCE` environment variable directly. It does not automatically load `.env` files. Copy `.env.example` to `.env` only if you use an environment loader of your own.

| Variable | Default | Meaning |
|---|---:|---|
| `TERIS_MIN_CONFIDENCE` | `0.80` | Threshold from 0 to 1 for prioritizing human review. The CLI `--min-confidence` option overrides it. |

No credentials, API keys, external services or database are required.

## Architecture

```text
JSON / CSV input
       |
       v
Bounded file reader and schema validation
       |
       v
TrafficEvent model (UTC timestamps, opaque tokens, vehicle class)
       |
       v
Explainable candidate rules (Python engine)
       |
       +----> Confidence-based human-review triage
       |
       v
Rule / severity / road-segment aggregation
       |
       v
JSON report (stdout or atomic file replacement)

C++17 edge utility: bounded speed input -> candidate screen -> JSON result
```

- `teris/models.py`: strict event model and field validation.
- `teris/io.py`: bounded JSON/CSV ingestion and atomic report output.
- `teris/engine.py`: explainable candidate rules and report aggregation.
- `teris/cli.py`: command-line interface.
- `main.cpp`: small C++17 speed-screening utility for edge-side integration experiments.
- `tests/`: model, engine, input and command-line tests.

## Tests and build

Install the development linter with `python -m pip install ruff`, then run:

```bash
ruff check .
python -m compileall -q main.py teris tests
python -m unittest discover -s tests -v
python main.py validate data/sample_events.json
python main.py demo --output /tmp/teris-report.json
```

Build and test the C++17 utility:

```bash
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build --parallel
ctest --test-dir build --output-on-failure
./build/teris-edge --version
./build/teris-edge --screen-speed 75 60
```

On Windows, run `build/Release/teris-edge.exe` after a Visual Studio CMake build, or use the executable path generated by your compiler.

GitHub Actions runs Ruff linting, Python compilation and tests on Python 3.11, 3.12 and 3.13. It also validates the sample dataset, executes the end-to-end demo and checks known report counts, then builds the C++ utility and runs CTest.

## Container

Build and run the synthetic demo:

```bash
docker build -t teris:local .
docker run --rm teris:local demo
```

Create a report directory first. Analyze a local file by mounting the input directory read-only and writing the report to a separate mounted output directory:

```bash
mkdir -p reports
docker run --rm \\
  -v "$PWD/data:/input:ro" \\
  -v "$PWD/reports:/output" \\
  teris:local analyze /input/sample_events.json --output /output/report.json
```

PowerShell equivalent:

```powershell
New-Item -ItemType Directory -Force reports | Out-Null
docker run --rm `
  --mount "type=bind,source=$((Resolve-Path .\\data).Path),target=/input,readonly" `
  --mount "type=bind,source=$((Resolve-Path .\\reports).Path),target=/output" `
  teris:local analyze /input/sample_events.json --output /output/report.json
```

The image runs as a non-root user. On Linux, a bind-mounted output directory must be writable by the container UID; pass `--user "$(id -u):$(id -g)"` to run with the host UID/GID when needed. On Windows Docker Desktop, check mounted folder permissions if report creation fails. The application does not start a network listener.

## Deployment and operations

TERIS is a batch CLI tool. The repository includes a reproducible container build, but no cloud deployment target, hosted API, database, or live URL is configured. Run it in an access-controlled environment with protected input and report storage. Do not deploy it as an automated enforcement authority.

## Privacy, security and limitations

- Use synthetic observations for development and demonstrations.
- Do not submit personal data, plate numbers, face images, biometric data or camera footage.
- A pseudonymous token is still linkable data; protect it and any mapping table separately. The input pattern checks token shape only and does not prove anonymization.
- Sensor confidence is not a calibrated probability of guilt or correctness.
- Thresholds and legal criteria require jurisdiction-specific validation and governance.
- No model training, computer vision, identity resolution, live sensor acquisition or enforcement integration is included.

See [SECURITY.md](SECURITY.md) for data-handling and vulnerability reporting guidance.

## Troubleshooting

| Problem | Resolution |
|---|---|
| `input file is empty` | Supply a non-empty JSON array or CSV file with a header. |
| `timestamp must include a timezone offset` | Use ISO 8601 with a timezone, such as `2026-12-23T08:15:00+05:30`. |
| `timestamp is outside the supported UTC date range` | Choose a timestamp and offset that can be represented after conversion to UTC. |
| `vehicle_token must be an opaque token` | Use a random `tok_` or `anon_` prefix followed by 16-64 hex characters; do not derive it from identifiers. |
| `invalid CSV structure` | Check quoting, delimiters and row widths. Every row must have exactly the number of cells defined by the header. |
| Speed fields validation fails | Supply both `observed_speed_kph` and `speed_limit_kph`, within the documented ranges. |
| CSV boolean validation fails | Use `true`, `false`, `1`, `0`, `yes` or `no`; blank optional values are treated as unknown. |
| `output directory does not exist` | Create the destination directory before using `--output`. TERIS does not create directories automatically. |
| `JSON object contains duplicate key` | Remove the duplicated field from the JSON object. |
| `vehicle_type must be...` | Use `two_wheeler`, `car`, `truck`, `bus`, `van`, `other`, or omit the field when unknown. |
| CMake cannot find a compiler | Install a C++17-capable compiler and CMake 3.20+, then re-run configuration. |

## License

No license has been added or changed. All rights remain as set by the repository owner.
