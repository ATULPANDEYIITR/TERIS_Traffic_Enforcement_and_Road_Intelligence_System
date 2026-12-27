# TERIS implementation plan

## Definition of done

- [x] Preserve the original repository state before editing (backup branch created; tag capability pending).
- [x] Define the project's scope as privacy-conscious traffic-event screening and road-segment aggregation.
- [x] Provide a documented JSON and CSV input contract with strict validation.
- [x] Implement explainable speeding, red-light, helmet and seatbelt candidate rules.
- [x] Keep every candidate subject to human review; never issue fines or determine guilt.
- [x] Provide confidence-based review triage without silently dropping low-confidence events.
- [x] Produce machine-readable reports with road-segment, rule and severity aggregates.
- [x] Provide a C++17 edge speed-screening utility with validation and native self-tests.
- [x] Add unit, input, integration and command-line tests (42 Python tests and 3 CTest cases pass locally).
- [x] Add CI for Ruff linting, Python versions and the C++ build/test pipeline.
- [x] Add container packaging, a configuration example, security guidance and contributor instructions.
- [x] Document architecture, usage, configuration, deployment, limitations and troubleshooting.
- [x] Run the local Python test suite, sample validation, CLI demo, C++ build and CTest suite.
- [x] Reject duplicate JSON keys, non-standard non-finite JSON constants, malformed CSV rows and invalid Unicode.
- [x] Make helmet and seatbelt screening conditional on known applicable vehicle classes.
- [x] Separate per-segment event counts, flagged-event counts and candidate-flag counts.
- [x] Protect input files from report output through hard-link aliases and extend regression coverage.
- [x] Verify generated report schema and expected demo counts in CI.
- [x] Convert very large numeric JSON values into validation errors instead of uncaught exceptions.
- [x] Add stricter CSV parser error handling and reject incomplete/malformed quoted rows.
- [x] Add explicit Python and C++ severity-threshold boundary tests.
- [x] Convert UTC timestamp boundary overflows into clear validation errors.
- [x] Test the actual top-level CLI script with subprocess checks for version, validation and report generation.
- [x] Add a strict, versioned JSON rule configuration with validated severity ratios, rule switches and time-bucket settings.
- [x] Add CLI configuration loading, validation and documented precedence for confidence overrides.
- [x] Add UTC time-window aggregates with event, flagged-event and candidate-flag counts.
- [x] Add applicable-field coverage metrics for speed, signal, vehicle type, helmet and seatbelt observations.
- [x] Verify configuration parsing, rule toggles, custom thresholds, override precedence, time buckets and coverage metrics with regression tests.
- [ ] Verify a fresh Git clone and remote push/tag operations from a network-enabled Git environment.
- [ ] Verify GitHub Actions completes successfully for the latest 1.2.0 commit on the pushed default branch.
- [ ] Verify a container image build using Docker; Docker is unavailable in this execution environment.

## TERIS 1.3.0 operational intelligence milestone

- [x] Build a separate operational intelligence brief without changing the existing analysis-report contract.
- [x] Add severity-weighted review ordering with explicit evidence-quality verification status.
- [x] Rank road segments and UTC time windows using counts, rates and severity summaries.
- [x] Warn on low-volume segment samples and incomplete field coverage.
- [x] Omit vehicle tokens from the review-queue export.
- [x] Add bounded CLI output, regression tests and CI assertions for the intelligence workflow.
- [ ] Verify the new GitHub Actions Python matrix and C++ build on the review branch.
- [ ] Validate deployment and Docker runtime in a suitable environment before any operational rollout.

## Prioritized milestones

1. **M1 - Working screening engine:** completed. Strict event parsing, explainable candidate rules, deterministic report aggregation and CLI.
2. **M2 - Native utility and quality:** completed. C++17 edge speed screening, automated tests, validation/error coverage and explicit severity-boundary tests.
3. **M3 - Delivery and security:** completed locally. CI, non-root container image, data-handling guidance, input limits and safe report writing.
4. **M4 - Remote verification:** 1.1.1 entry-point fix and previous commits have successful GitHub Actions runs. The 1.2.0 configuration, time-window and data-quality work has passed local Python/C++ checks; remote CI, fresh-clone, Docker runtime and Git tag verification remain pending.

## Scope decisions

- Python is the primary batch-analysis workflow because it provides robust standard-library JSON/CSV handling.
- C++17 is retained as a small edge-side speed-screening utility; it is not a second full application implementation.
- No live camera integration, face/plate recognition, identity lookup, automated challan/fine issue, payment collection, or external data transfer is added.
- Synthetic sample observations are used because no operational dataset or legal/rule configuration was supplied.
