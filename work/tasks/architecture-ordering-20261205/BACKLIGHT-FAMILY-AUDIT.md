# `elishbl` backlight family audit

## Result

The family contains a historical base, two experimental generations, and a
release-equivalent local bundle:

```text
data/share/src/elishbl ─→ work/dev/backlight ─→ work/dev/backlight2

work/dev/backlight3/elishbl.c ── exact SHA-256 ── release/drivers/elishbl/elishbl.c
work/dev/backlight3/ElishBrightnessSync.cs ─ exact SHA-256 ─ release companion
```

`BACKLIGHT-FAMILY.json` records seven files, two documented lineage edges, and
two exact equivalence checks. `verify-backlight-family.ps1` checks only hashes,
line counts, reports, caller text, and the existence/state of live scripts; it
does not execute them.

## Ownership and callers

- `data/share/src/elishbl/elishbl.c` is a 246-line historical base.
- `work/dev/backlight` is a 290-line first experiment copied from the base.
- `work/dev/backlight2` is a 356-line candidate with the documented callback,
  lock and unload fixes. Its report explicitly calls it a candidate and the
  existing power audit records no current package caller; it is not canonical.
- `work/dev/backlight3` is source-equivalent to the release driver and its
  companion C# source is also exact-equivalent, but its bundle contains live
  deploy/test scripts. Exact equivalence does not prove that this local bundle
  is the supported package owner.
- `pack1/inventory.ps1` and `pack1/post-boot.ps1` observe the `elishbl` service;
  these are health/observation callers, not proof of a source-to-package
  consumption path for `backlight2` or `backlight3`.

The existing registry authority remains `unresolved`. No source, binary,
signed artifact, or live script was deleted, executed, signed, deployed, or
tested on the tablet.

## Safety boundary

`deploy_bl3.ps1`, `update_bl3_live.ps1`, `test_bl3_live.ps1`, and
`fix_win_bl3.sh` are explicitly marked `not-executed`. The audit inspected their
text only to identify the live/device boundary.
