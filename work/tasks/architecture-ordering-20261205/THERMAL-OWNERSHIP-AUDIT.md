# Thermal / EPSS ownership guard

The existing auxiliary hash gate already proves that release/D4/
`release-staging` are the same read-only baseline and that `thermal-ctl`,
`thermal-ctl2`, and `thermal-ctl3` are distinct variants. The missing invariant
was ownership: `thermal-ctl3` can write EPSS state when `ThermCtl=1`, while
`elishpep` deployment must first disable `elishepss` and force `ThermCtl=0`.

`THERMAL-OWNERSHIP.json` and `verify-thermal-ownership.ps1` now enforce those
static precondition texts and keep both source/deployment paths explicitly
`not-executed`. The manifest now enumerates four potential writers
(`thermal-ctl3`, legacy `elishepss`, `elishpep`, and pre-Windows
`EpssPerfDxe`), requires `maxConcurrentWriters=1`, and records the unresolved
`ExitBootServices → Windows` handoff. This is still a policy guard, not proof
that either runtime owner is supported; `driver.elishtsens` remains unresolved
until the product chooses one EPSS owner. The deploy script was inspected only
as text and was not run.
