# Release exclusions and hygiene policy

## Contract

`RELEASE-EXCLUSIONS.json` is the single policy source for pre-publication
hygiene boundaries. It requires manual review before any public release and
defines the path terms, sensitive text patterns, protected zones, and binary /
firmware extensions that the automated text heuristic must not treat as a
complete safety proof.

The current release text scan is implemented by
`audit-release-hygiene.ps1`. It scans only `release/`, does not open
`secrets/`, and loads its binary / firmware extension exclusions directly from
this policy. `verify-release-exclusions.ps1` checks that linkage. The scan
reports the known `BatterySerialNumber` identifier without a value as a
non-leak API name. The policy deliberately keeps binary and firmware review
separate because text heuristics cannot prove their provenance, embedded
metadata, or signing state.

## Enforced invariants

- The release gate remains `manual-review-required`.
- Protected zones are excluded from automated reads.
- Firmware and binary extensions are explicitly listed rather than silently
  treated as ordinary text.
- Path-name and text-pattern rules remain machine-readable and reviewable.

This policy closes the documentation gap only. It does not approve a public
release, inspect protected zones, validate signatures, or replace human review.
