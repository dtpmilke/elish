# elishbat / elishbl caller audit

## elishbat

- `data/share/src/elishbat/elishbat.c` — historical base, 557 lines,
  SHA-256 `08B670E572AFA5C36A7E5BB1FC7E0EF027146ADF5987BDF91CB731A534CB0C92`.
- `work/dev/chg-ctl6/src/elishbat.c` — local candidate, 1390 lines,
  SHA-256 `05890B0AB2DCA7CD791C15B982BFA4F6FF510D0A437C069EAEFBB92B0DD51640`.
- `release/drivers/elishbat/elishbat.c` has the same SHA-256 as `chg-ctl6`,
  so the release source is a derived export of the local candidate, not the
  historical base.
- The concrete local caller chain is `work/dev/pack1/pack-push.ps1` →
  `pack-install.ps1` → service `elishbat`; the package records the signed
  `elishbat-chgctl6.sys` artifact and installs it as `elishbat.sys`.
- `data/share/src/elishbat/elishbat.c.pre-pwr` is retained as historical
  evidence, not a builder input.

## elishbl

- `data/share/src/elishbl/elishbl.c` — historical base, 246 lines,
  SHA-256 `B57B9BF53751C1106C2C0ABDF434FD0D0C65FD6FAAF76EE22C96008C1E64CD4A`.
- `work/dev/backlight2/elishbl/elishbl.c` — candidate with the documented
  callback/lock fixes, 356 lines,
  SHA-256 `B8543E7215109774B379077CD3A38E7119B6D242206A16B49BC38D77850C2359`.
- `release/drivers/elishbl/elishbl.c` — separate release source, 429 lines,
  SHA-256 `3EADDE5971317CCEC78ECF03BF7709203D676710A1A6EBA77015E1D977B6CFA7`.
  Neither equivalence to the base nor equivalence to `backlight2` is proven.
- `backlight2` has an unsigned build entrypoint and report, but no current
  package caller; it is therefore `candidate-unconsumed`, not canonical.
- The release tree has its own source plus `ElishBrightnessSync.cs` and display
  documentation. Those are release evidence, not proof that `backlight2` is
  consumed.

## Decision boundary

The two modules must not share one inferred canonical source. `elishbat` has a
verified local-to-release equivalence and a package caller; `elishbl` still
requires a product choice between the existing release source and the
unconsumed `backlight2` candidate. No source was deleted, signed, deployed, or
tested on the tablet.
