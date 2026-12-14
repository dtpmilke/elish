# `elishbat` charging experiment family audit

## Result

The `chg-*` branches are two related but non-interchangeable families, not a
single duplicate set:

```text
diagnostic: chg-probe → chg-probe2 → chg-probe3
                               │
control:    chg-ctl → chg-ctl2 → chg-ctl3 → chg-ctl4 → chg-ctl5 → chg-ctl6
                                                                      │
                                                                      └─ exact source export → release/drivers/elishbat
```

The relationship and current hashes are recorded in `CHG-FAMILY.json` and
guarded by `verify-chg-family.ps1`. The gate checks source SHA-256, line count,
report presence, declared lineage tokens, exact local-to-release equivalence,
and the package caller texts. It does not execute any build, install, signing,
device, KD, or package script.

## Ownership and authority

- `chg-probe*` are historical diagnostic probes. Their reports document
  read-only SPMI probing; no current package caller was found in the scoped
  caller search.
- `chg-ctl` through `chg-ctl5` are lineage predecessors. They remain preserved
  evidence because their reports and outputs document intermediate behavior;
  no deletion or replacement claim is made.
- `chg-ctl6` is the active local candidate recorded by the existing
  `driver.elishbat` registry entry. Its source is SHA-256 identical to
  `release/drivers/elishbat/elishbat.c`.
- `work/dev/pack1/pack-push.ps1` and `pack-install.ps1` are the concrete
  package callers for `elishbat-chgctl6.sys`; installation maps it to the
  `elishbat` service and `elishbat.sys`. This proves consumption of the
  `chg-ctl6` artifact path, not device success or signing validity.

The registry authority remains `unresolved`: exact source equivalence and a
caller chain do not by themselves settle product ownership or authorize
deleting historical experiments.

The generated `.toolchain` cache was handled separately from source lineage:
`chg-ctl5/.toolchain` was byte-equivalent to `chg-ctl6/.toolchain` (1098 files)
and was moved out of the active branch into the recoverable task quarantine.
`build-chgctl5.ps1` reconstructs the selected cache from the two read-only
`data/share/winsdk` nupkg inputs; `verify-toolchain-cache.ps1` guards this
invariant. No driver source or artifact was removed.

## Safety boundary

Only source/report/package-script text and SHA-256 metadata were inspected.
No `work/dev/signed` contents, secrets, device, boot/BCD, signing, or live KD
state was touched.
