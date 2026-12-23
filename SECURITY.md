# Security and responsible use

TERIS is a local, rule-based decision-support prototype. It does not connect to roadside cameras, government registries, payment systems, or enforcement networks. It does not identify people, issue notices, impose penalties, or determine guilt.

## Data handling

- For production-like records, use randomly generated `tok_` or `anon_` tokens followed by 16-64 hexadecimal characters. The `demo-` prefix is intended only for synthetic examples.
- Token syntax validation is not anonymization and cannot prove that a value is non-identifying. Never derive a token from a registration plate, name, phone number, account ID or other personal identifier.
- Never place registration plates, names, addresses, face images, biometric templates, or other direct identifiers in input files.
- Keep source evidence in an appropriately access-controlled system. TERIS reports contain event tokens and should be protected as operational data.
- Use synthetic data for development and demonstrations.
- Supply `vehicle_type` only when the upstream classification is reliable. TERIS applies helmet screening only to `two_wheeler` events and seatbelt screening only to `car` events; unknown classes are not inferred.

## Human review

Every candidate flag is a prompt for trained human review. Reviewers must inspect source evidence, sensor calibration, timestamp integrity, signage and applicable law before considering any action. Low-confidence candidates remain visible and are marked for manual review; the confidence threshold does not discard events. The supplied evidence-confidence value is not a calibrated probability of an offence.

## Reporting a vulnerability

Do not publish exploit details or sensitive operational data in a public issue. Contact the repository owner through a private GitHub security advisory where that feature is available. Include reproduction steps, affected versions and impact. Do not include real personal or vehicle identifiers.
