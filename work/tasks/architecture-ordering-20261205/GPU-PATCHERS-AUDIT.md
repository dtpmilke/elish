# GPU patchers entrypoint audit

The registry previously exposed only the qcdx patcher even though the offline
release-patchers slice contains five independently verified families.

| Family | Entry point | Status | Boundary |
|---|---|---|---|
| qcdx | `work/dev/release-patchers/qcdx/apply_chain.py` | active offline patcher | p1/p2 chain, covered by `verify-patch-chain.ps1` |
| qcpep | `work/dev/release-patchers/qcpep/patch_qcpep_chain.py` | active offline patcher | vendor original → merged unsigned output |
| dsdt | `work/dev/release-patchers/dsdt/patch_dsdt_chain.py` | active offline patcher | live DSDT evidence → dcvs1/h0on AML |
| qcwlan | `work/dev/release-patchers/qcwlan/patch_qcwlan.py` | active offline patcher | vendor WLAN input → unsigned patched output |
| Bluetooth | `data/xe/elish-bt/*-patch/patch_*.py` | reference patcher | qcuart/qca6390 input/output gates |

The master report records independent offline acceptance and byte/hash checks
for all five families. The manifest intentionally does not list `signed/`,
device state, or a deployment caller. Acceptance outputs remain evidence and
are not promoted to source or release authority.

The qcdx p1/p2 graph has the stronger dedicated 35-edge gate. The other four
families retain report-backed entrypoint coverage here; a future improvement
can add per-family structural gates without changing their authority status.
