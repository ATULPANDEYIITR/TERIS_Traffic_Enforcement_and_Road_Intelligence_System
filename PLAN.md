# TERIS implementation plan

## Definition of done

- [x] Preserve the original repository state before editing (backup branch created; tag creation remains blocked).
- [x] Define the project's scope as privacy-conscious traffic-event screening and road-segment aggregation.
- [x] Provide a documented JSON and CSV input contract with strict validation.
- [x] Implement explainable speeding, red-light, helmet and seatbelt candidate rules.
- [x] Keep every candidate subject to human review; never issue fines or determine guilt.
- [x] Provide confidence-based review triage without silently dropping low-confidence events.
- [x] Produce machine-readable reports with road-segment, rule and severity aggregates.
- [x] Provide a C++17 edge speed-screening utility with validation and native self-tests.
- [x] Add unit, input, integration and command-line tests.
- [x] Add CI for Ruff linting, Python versions and the C++ build/test pipeline.
- [x] Add container packaging, a configuration example, security guidance and contribution instructions.
- [x] Document architecture, usage, configuration, deployment, limitations and troubleshooting.
- [x] Run the local Python test suite, sample validation, CLI demo, C++ build and CTest suite.
- [x] Publish the tested implementation to the default branch with a fast-forward-only update.
- [x] Verify GitHub Actions completed successfully on Python 3.11, 3.12 and 3.13 and the C++17 job.
- [ ] Verify a fresh Git clone and remote shell-based Git operations from a network-enabled Git environment.
- [ ] Create the requested `backup-before-agent` Git tag; the available GitHub connector does not expose tag creation.
- [ ] Verify a container image build/run using Docker; Docker is unavailable in this execution environment.

## Prioritized milestones

1. **M1 - Working screening engine:** completed. Strict event parsing, explainable candidate rules, report aggregation and CLI.
2. **M2 - Native utility and quality:** completed. C++17 edge speed screening, automated tests and validation/error coverage.
3. **M3 - Delivery and security:** completed in repository. CI, non-root container image, data-handling guidance, input limits and safe report writing.
4. **M4 - Remote verification:** GitHub publication and Actions CI completed. Fresh-clone, Docker runtime and Git tag verification remain pending due to execution/connector limitations.

## Scope decisions

- Python is the primary batch-analysis workflow because it provides robust standard-library JSON/CSV handling.
- C++17 is retained as a small edge-side speed-screening utility; it is not a second full application implementation.
- No live camera integration, face/plate recognition, identity lookup, automated challan/fine issue, payment collection, or external data transfer is added.
- Synthetic sample observations are used because no operational dataset or legal/rule configuration was supplied.
