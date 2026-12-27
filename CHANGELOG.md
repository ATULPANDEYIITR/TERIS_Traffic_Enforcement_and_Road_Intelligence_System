# Changelog

All notable changes to TERIS are documented here.

## [1.3.0] - 2026-12-27

### Added

- `intelligence` CLI workflow that builds a severity-weighted human-review queue from validated observations.
- Ranked road-segment and UTC time-window hotspots with event volumes, flagged rates and severity counts.
- Data-quality alerts for field coverage below 90%, plus small-sample warnings for segments with fewer than 20 observations.
- Privacy-minimized queue output that omits vehicle tokens and preserves candidate explanations, confidence review status and review reasons.
- CLI limits for review queue and hotspot output, with explicit returned/omitted queue counts.
- Unit, CLI and CI checks for ordering, privacy, scoring semantics, coverage alerts and bounded output.

### Governance

- Severity scores are disclosed as review-ordering aids, not probabilities or legal findings. All candidates remain subject to trained human review.


## [1.2.0] - 2026-12-23

### Added

- Versioned JSON rule configuration with strict schema, duplicate-key rejection, bounded file size and validation of thresholds, time buckets and rule switches.
- Configurable speeding severity ratios, rule enablement, review-confidence threshold and UTC analytics window.
- `validate-config` CLI command and `--config` support for batch and demo analysis.
- UTC time-window aggregates for event totals, flagged events and candidate flags.
- Data-quality coverage counts and percentages for speed, signal state, vehicle class and class-applicable helmet/seatbelt observations.
- Regression tests for configuration validation, rule switches, override precedence, time buckets and coverage calculations.

### Improved

- Include the active rule configuration in each report for reproducibility.
- Bundle the default rule file in the Docker image.
- Document configuration precedence, coverage denominators and UTC time-window behavior.

## [1.1.1] - 2026-12-23

### Fixed

- Replace the legacy top-level hello-world script with the actual TERIS CLI entry point.
- Add subprocess integration tests for the documented script commands so packaging and CI validate the real user entry point.
- Convert UTC timestamp normalization overflows at the datetime range boundaries into a clear validation error.
- Verify the report engine version as part of the end-to-end CI check.

## [1.1.0] - 2026-12-23

### Improved

- Reject duplicate JSON keys, non-standard non-finite JSON constants, malformed CSV rows and invalid Unicode text.
- Require opaque hexadecimal production vehicle tokens and add explicit vehicle-class validation.
- Apply helmet candidate screening only to events classified as two-wheelers and seatbelt candidate screening only to events classified as cars. Unknown vehicle classes do not trigger equipment rules.
- Report per-road-segment event, flagged-event and candidate-flag counts separately.
- Prevent report output from overwriting an input file through hard links.
- Extend regression tests and make CI validate the generated report structure and known synthetic counts.
- Handle malformed quoted CSV and extremely large numeric inputs as actionable validation errors instead of uncaught exceptions.

## [1.0.0] - 2026-12-23

### Added

- Python JSON/CSV event ingestion with strict field, timestamp, numeric, boolean and duplicate-ID validation.
- Explainable candidate screening for speeding, red-light crossing, helmet and seatbelt observations.
- Confidence-based review prioritization, human-review safeguards and road/rule/severity aggregates.
- JSON report output with atomic file replacement and a synthetic demonstration dataset.
- C++17 edge speed-screening utility with argument validation and CTest coverage.
- Python unit and CLI test suites, GitHub Actions CI, Docker packaging, security guidance and contributor instructions.
