# Historical and evidence tree audit

These trees are deliberately retained as evidence or historical experiments;
the gate does not execute their scripts and does not promote any binary.

## `elish-cpuidle`

`fix-idle.ps1` is a host power-policy helper. Its `-Apply`/`-Revert` branches
write `IDLEDISABLE`, so it is not an offline build or source authority. The
tree also contains ACPI/PEP investigation artifacts. `kd-idle.txt` is exactly
duplicated in the Windows documentation shadow; the duplicate is now one
equivalence check rather than two competing notes.

## `elish-power`

This is a mixed historical artifact tree: a fast-charge design note and ACPI
table, a backlight report, a PnP snapshot, and old output binaries. Existing
caller evidence already maps the active battery/backlight/link candidates to
their separate modules; this tree is not a replacement source or package.

## `elish-touch-test`

The README documents four WDT/idle/diagnostic `.sys` experiments and an
unapplied diff. All four selected binaries have distinct SHA-256 values. The
public touch builder remains `release/touch/build.py` under the NVTBB gate;
these files remain historical test artifacts and are not deployment inputs.

The machine-readable manifest and verifier are
`HISTORICAL-TREES.json` and `verify-historical-trees.ps1`.
