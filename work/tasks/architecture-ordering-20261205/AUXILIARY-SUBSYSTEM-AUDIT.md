# Auxiliary subsystem duplicate and authority audit

## Scope

This slice covers three same-name clusters that were visible in the workspace
inventory but were not separate modules in the source registry: `elishipcc`,
`PcieInitDxe`, and `elishtsens`. The audit is offline and hash-based. It does
not assert signing, deployment, device ownership, or live UEFI authority.

## Findings

### `driver.elishipcc`

The three copies of `elishipcc.c`, `elishipcc.inf`, and `build.sh` are
byte-equivalent. The code is not an isolated audio helper: it maps the IPCC
bridge at `0x408000`, translates DSP signals to legacy GLINK/SMP2P GSIVs, and
shares the IPCC interrupt `GSIV 0x105` with `qcpep`. `Mode`, `NoIrq`, `OwnAop`,
and route registry values change ownership and interrupt behavior. The ACPI
SSDT and PEP/qcpep relationship is therefore part of the contract.

Result: keep one logical source cluster, but leave authority
`candidate-unresolved` until the ACPI/PEP caller and public package boundary
are explicitly chosen. No release copy exists in the current `release/` tree.

### `uefi.pcieinitdxe`

The base `PcieInitDxe.c` in `data/share/src`, the Windows UEFI shadow, and the
two old `elish-release` source copies are byte-equivalent. Their INF files are
also equivalent. The separate `data/share/PcieInitDxe.c` and
`data/xe/elish-wifi/PcieInitDxe/PcieInitDxe.c` are an equivalent BT-enabled
variant; the file drives GPIO21 in addition to the base GPIO20/PERST sequence.

The active work variants are not interchangeable: `wifi-gpio20` writes GPIO20
configuration `0x3C3`, `wifi-u1` adds a 300 ms WLAN_EN power cycle, and
`wifi-wlaon` adds WLAON/QFPROM handling. Their INF files remain equivalent, but
their C sources are not. `release/uefi` contains patch overlays, not a local
canonical `PcieInitDxe` source tree.

Result: keep the base, BT variant, and each experiment as separate evidence;
authority remains `active-investigation` and no local canonical path is
declared.

### `driver.elishtsens`

The release source, `d4-tsens`, and `release-staging` are byte-equivalent
read-only TSENS implementations; their INF files are also equivalent. The
`thermal-ctl`, `thermal-ctl2`, and `thermal-ctl3` sources differ from that
baseline and add thermal-stage behavior. In particular, `thermal-ctl3` can
take ownership of EPSS writes when `ThermCtl=1`, so it is not a harmless source
refresh of the read-only driver.

Result: preserve the release/D4 baseline and thermal candidates as distinct
variants. Authority remains `unresolved` until the supported thermal policy and
the EPSS state owner are chosen. No package or signed artifact was changed.

### `driver.cs35probe`

The probe source, INF, build script, stubs, and install helper are byte-equivalent
between `data/share/src/cs35probe` and the Windows tree. This is a diagnostic
KMDF/SPB probe for eight CS35L41 amplifiers on ACPI `ELSH3541`; it records probe
results and is not the WaveRT driver or a public release package.

Result: keep the two exact copies as one candidate cluster, but leave authority
`candidate-unresolved` until its diagnostic-only lifecycle and package boundary
are explicitly decided.

### `uefi.touchprobe`

The v5 `TouchProbe.c`, INF, and the v3/v4 historical sources are byte-equivalent
between `data/share/src/TouchProbe` and the Windows UEFI tree. The code is a
pre-Windows SPI probe for NT36523 over GPIO/QUP resources; it is a diagnostic
UEFI component, not the `nvtbb` Windows driver and not a release source.

Result: keep the exact copies and versioned probe sources separate from the
touch production module; authority remains `active-investigation`.

### `driver.elishdod`

`elishdod` is a separate KMDOD display-only implementation with its own build
entrypoint and a `elish_bl.cxx` backlight integration. It is not equivalent to
the qcdx GPU patchers or to the WDM `elishbl` driver. No matching release source
or second local implementation was found in this slice.

Result: register it as `candidate-unresolved`; do not infer that its backlight
code replaces `elishbl` or that its build script is a safe release entrypoint.

## Machine evidence

`AUXILIARY-SUBSYSTEMS.json` records the exact equivalence and separation
relations. `verify-auxiliary-subsystems.ps1` checks every listed file and fails
if an equivalence group drifts or a declared experiment becomes identical to
its baseline. The manifest now covers six modules, including the three source
clusters above.
