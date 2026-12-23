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
- [x] Add unit, input, integration and command-line tests (39 Python tests and 3 CTest cases pass locally).
- [x] Add CI for linting, Python-version compatibility and the C++ build/test pipeline.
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
- [x] Convert timezone UTC-normalization overflow at the datetime range boundaries into a validation error.
- [x] Ignore all CMake build directories, including custom build-directory names.
- [ ] Verify a fresh Git clone and remote push/tag operations from a network-enabled Git environment.
- [ ] Verify GitHub Actions completes successfully for the latest hardening commit on the pushed default branch.
- [ ] Verify a container image build using Docker; Docker is unavailable in this execution environment.

## Prioritized milestones

1. **M1 - Working screening engine:** completed. Strict event parsing, explainable candidate rules, deterministic report aggregation and CLI.
2. **M2 - Native utility and quality:** completed. C++17 edge speed screening, automated tests, validation/error coverage and explicit severity-boundary tests.
3. **M3 - Delivery and security:** completed locally. CI, non-root container image, data-handling guidance, input limits and safe report writing.
4. **M4 - Remote verification:** original implementation and documentation commits have successful GitHub Actions runs. Re-run CI for this hardening pass. Fresh-clone, Docker runtime and Git tag verification remain blocked by the execution/connector environment.

## Scope decisions

- Python is the primary batch-analysis workflow because it provides robust standard-library JSON/CSV handling.
- C++17 is retained as a small edge-side speed-screening utility; it is not a second full application implementation.
- No live camera integration, face/plate recognition, identity lookup, automated challan/fine issue, payment collection, or external data transfer is added.
- Synthetic sample observations are used because no operational dataset or legal/rule configuration was supplied.
