# `data/xe` semantic boundary

`data/xe` is physically one source-class prefix, but its 23 top-level trees do
not have one architectural role. `DATA-XE-BOUNDARY.json` is a semantic overlay:
it classifies each current top-level directory without moving files or changing
the existing nested Git trees.

Important boundaries:

- `elish-boot` is a protected boot-artifact tree, not a source authority.
- `elish-fw` is vendor firmware/configuration, not an ordinary driver source.
- `elish-link`, `elish-ssh`, and `elish-tools` are tools/transport layers.
- `elish-release` and `elish-touch-release` are release artifacts, separate from
  `release/` and not automatically canonical.
- `elish-src` is an external UEFI shadow; `elish-windows` is a separate Git tree.
- `elish-power`, `elish-gpio`, `elish-touch-test`, and `elish-cpuidle` contain
  experiments/evidence/artifacts rather than one canonical subsystem tree.

The historical subset `elish-cpuidle`/`elish-power`/`elish-touch-test` is also
covered by `HISTORICAL-TREES.json` and `verify-historical-trees.ps1`; that gate
does not execute `fix-idle.ps1`, install a driver, or promote any artifact.

`verify-data-xe-boundary.ps1` checks that every current immediate child of
`data/xe` appears exactly once in the manifest and that no stale manifest entry
survives. It is an inventory/coverage gate, not permission to deploy or delete.
