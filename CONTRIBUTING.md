# Contributing

## Local checks

```bash
ruff check .
python -m compileall -q main.py teris tests
python -m unittest discover -s tests -v
python main.py validate data/sample_events.json
python main.py demo --output /tmp/teris-report.json
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build --parallel
ctest --test-dir build --output-on-failure
```

## Change requirements

- Keep the runtime dependency-free unless a new dependency is justified and reviewed.
- Add tests for new rules, validation paths, and user-visible CLI behavior.
- Keep rules explainable and versioned. Do not turn a screening flag into an automated enforcement decision.
- Do not add personal identifiers, biometric matching, plate recognition, or penalty/payment workflows.
- Keep vehicle-class applicability explicit for equipment rules; unknown classes must not be inferred.
- Treat token prefixes as format checks only, not proof of anonymization.
- Preserve strict validation, bounded input sizes, deterministic aggregation, and safe file output.
- Ensure timestamp normalization errors are reported as validation failures rather than uncaught runtime exceptions.
- Update the README and CHANGELOG when CLI behavior or the input contract changes.

Use Conventional Commit messages, for example `feat: add lane-occupancy screening rule` or `fix: reject invalid CSV confidence values`.
