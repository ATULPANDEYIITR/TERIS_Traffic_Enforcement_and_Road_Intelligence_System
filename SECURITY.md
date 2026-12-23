# Security and responsible use

TERIS is a local, rule-based decision-support prototype. It does not connect to roadside cameras, government registries, payment systems, or enforcement networks. It does not identify people, issue notices, impose penalties, or determine guilt.

## Data handling

- Use pseudonymous `vehicle_token` values prefixed with `tok_`, `anon_`, or `demo-`.
- Never place registration plates, names, addresses, face images, biometric templates, or other direct identifiers in input files.
- Keep source evidence in an appropriately access-controlled system. TERIS reports contain event tokens and should be protected as operational data.
- Use synthetic data for development and demonstrations.

## Human review

Every candidate flag is a prompt for trained human review. Reviewers must inspect source evidence, sensor calibration, timestamp integrity, signage and applicable law before considering any action. Low-confidence candidates remain visible and are marked for manual review; the confidence threshold does not discard events.

## Reporting a vulnerability

Do not publish exploit details or sensitive operational data in a public issue. Contact the repository owner through a private GitHub security advisory where that feature is available. Include reproduction steps, affected versions and impact. Do not include real personal or vehicle identifiers.
