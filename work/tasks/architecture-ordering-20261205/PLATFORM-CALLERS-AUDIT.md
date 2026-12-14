# Platform caller audit

Scope: static/offline references only. A reference is a consumer or historical
dependency, not proof that the referenced binary is supported or deployed.

## EPSS

| Consumer/reference | Role | Boundary |
|---|---|---|
| `release/display/README.md` | documents `elishepss\Parameters` | release documentation consumer |
| `data/xe/elish-windows/docs/NOTES.md` | records the historical Windows service and UEFI predecessor | evidence, not current authority |
| `work/dev/thermal-ctl3/src/elishtsens.c` | checks `elishepss Start` and may own `EPSS +0x320` when `ThermCtl=1` | competing writer/policy candidate |
| `work/dev/elishpep/scripts/deploy_elishpep.ps1` | refuses deployment unless `elishepss` is disabled and `ThermCtl=0` | explicit two-writer guard |

Conclusion: the source copies have a clear content identity, but callers encode
mutually exclusive ownership modes. No canonical runtime owner is selected.

## qcgpio

| Consumer/reference | Role | Boundary |
|---|---|---|
| `data/xe/elish-windows/docs/audio-apr/APR_PLAN.md` | assumes TLMM belongs to qcgpio and discusses direct-MMIO bypass | unverified audio integration assumption |
| `data/xe/elish-windows/docs/NOTES.md` | records qcgpio 0x124 risk in a Bluetooth/SM8250 experiment | historical failure evidence |
| `data/xe/elish-gpio/patch_qcgpio.py` | transforms the vendor baseline into an SM8250 patched artifact | patcher, not package authority |

Conclusion: the INF and patcher shadows are equivalent, but no supported
consumer/package boundary proves that `qcgpio.patched.sys` replaces the vendor
baseline.

## qcpep patchers

| Consumer/reference | Role | Boundary |
|---|---|---|
| `work/dev/release-patchers/qcpep/patch_qcpep_chain.py` | consumes `data/xe/elish-pep` stage1 input and its fix JSON | current reproducible offline chain |
| `data/xe/elish-windows/docs/AUDIO-ADSP-PLAN.md` | names `elish-pep/patch_qcpep.py` as an audio patch layer | older audio-specific variant |
| `data/xe/elish-windows/docs/AUDIO-IPCC-PLAN.md` | layers IPCC changes over qcpep patching | separate experimental downstream |
| `work/dev/qcpep-merged/merge.py` and `verify.py` | consume the `work/dev/d3-pep` base and compare a merged variant | offline derived variant, not package authority |

Conclusion: `data/xe/elish-pep` is a real input to the current offline chain,
but that does not make its standalone patcher the canonical owner. The
release-patchers chain remains the only explicitly named orchestrator here.

## SLPI/sensors

| Consumer/reference | Role | Boundary |
|---|---|---|
| `data/xe/elish-sensors/PLAN-SLPI.txt` | proposes staged registry, PEP, ACPI and package steps | unresolved experiment |
| `data/xe/elish-windows/docs/AUDIO-ADSP-PLAN.md` | keeps SCSS/SLPI hidden in the ADSP plan | conflicting platform policy |
| `data/xe/elish-sensors/pep/patch_slpi_pep.py` | produces a SLPI-specific qcpep variant and contains signing code | protected, not executed |
| `data/xe/elish-sensors/reg/apply_slpi_reg.ps1` | would write staged device registry state | protected/device step, not executed |

Conclusion: there is no verified supported caller chain. The SCSS visibility
conflict and unverified firmware/package compatibility keep this tree in
`unresolved` state.
