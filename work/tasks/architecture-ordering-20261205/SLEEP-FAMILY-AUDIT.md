# Sleep family architecture audit

## Result

The family is now explicitly split into three semantic layers:

1. `work/dev/aoss-stats` is the isolated candidate source for the
   `elishsleepst` driver, INF, and SYSTEM helper.
2. `work/dev/sleep-measure`, `sleep-ready`, and `sleep-verify` are tooling and
   evidence slices. They observe or prepare a device; they are not driver
   source and were not executed.
3. The sleep-related `work/dev/pack1` files are legacy consumers and install
   helpers. They are not an authority for the driver or for newer measurement
   behavior.

## Entropy found

- `work/dev/aoss-stats/elishsleepst_system.cmd` and
  `work/dev/pack1/elishsleepst_system.cmd` are duplicate helper copies. They
  are currently byte-equivalent and are hash-gated by the source registry.
- `sleep-measure` and `sleep-ready/sleep-snapshot.ps1` provide the newer
  structured observation paths, while `pack1/sleep-base-*` and `ss-*.ps1`
  provide overlapping legacy captures. No caller evidence authorizes deleting
  the older paths, so this pass records the overlap instead of silently
  choosing one.
- `sleep-ready` contains reversible `-Apply` mutation paths (power scheme,
  task, service, and Bluetooth registry). The audit treats the whole slice as
  device-scope-excluded; only its existing offline evidence is in scope.
- `sleep-verify/check_sleep.ps1` can invoke `powercfg /sleepstudy` and search
  for `elishsleepst.exe`; it is therefore a device-check tool, not an offline
  parser authority.

## Canonical boundaries

The current simplest safe arrangement is:

| Concern | Boundary | Authority state |
|---|---|---|
| Driver source | `work/dev/aoss-stats` | candidate-unresolved |
| Measurement/parser tooling | `work/dev/sleep-measure` | active offline tool |
| Readiness/snapshot tooling | `work/dev/sleep-ready` | device-scope-excluded |
| Historical/device verifier | `work/dev/sleep-verify` | device-scope-excluded |
| Legacy package consumers | selected `work/dev/pack1/*sleep*` files | consumer/history |

No deletion or migration is justified yet. The next simplification decision is
whether `sleep-measure` plus the read-only part of `sleep-ready` supersede the
legacy `pack1` observers; that requires caller/result review and is not inferred
from filename similarity.

## Safety boundary

This audit did not run PowerShell scripts, `powercfg`, registry edits, task
changes, installation helpers, signing, SSH/ADB/fastboot, live KD, or device
operations. The manifest and verifier are offline evidence only.
