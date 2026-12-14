# License and attribution boundary

This is an offline policy gate, not publication approval. It scans the
declared release/upstream roots for retained license and notice files and
checks the release attribution documents that explicitly require preservation.

Current evidence:

- the declared inventory currently contains 18 license-like files: 1 under
  `release`, 17 under `data/share/drv`, and 0 under the vendor audio root;
- `release/touch/README.md` retains NT36523 attribution and GPL-2.0-or-later;
- `release/CONTRIBUTING.md` requires preserving upstream copyright/license
  notices;
- no replacement plus caller-absence proof exists for these files.

`verify-license-boundaries.ps1` enforces these counts as a drift check and
reports `DeletionCandidates=0` and `ManualReview=required`. The zero-count
vendor audio root is intentional evidence of the current tree, not proof that
the vendor package is complete. This gate must not be interpreted as a
redistribution or binary-provenance approval.
