# Platform subsystem audit

Scope: offline source/variant ownership only. No patcher, signing helper,
deployment script, device, boot, BCD, or live KD action was executed.

## `driver.elishepss`

- `data/share/elishepss`, `data/xe/elish-epss`, and the Windows shadow contain
  byte-identical `elishepss.c` and `build.sh` (three-way hash groups).
- Authority remains `unresolved`: `elishtsens` thermal variants and `elishpep`
  can also write or arbitrate EPSS state. No canonical path is selected.

## `uefi.epssperfdxe`

- `data/share/EpssPerfDxe` and the Windows UEFI shadow are byte-identical in
  both `EpssPerfDxe.c` and `EpssPerfDxe.inf`.
- This is a separate pre-Windows handoff boundary: it writes EPSS at the
  `ExitBootServices` event, while `driver.elishepss` owns the Windows timer and
  service parameters.
- Authority remains `unresolved`; the split prevents a UEFI source from being
  mistaken for the Windows driver, but does not select an owner or deployment.

## `driver.qcgpio`

- The four INF copies are byte-identical; the patcher in `data/xe/elish-gpio`
  is byte-identical to the Windows patcher shadow.
- The two vendor `qcgpio.sys` copies are byte-identical. The
  `qcgpio.patched.sys` artifact is explicitly kept separate from that baseline.
- Authority is `candidate-unresolved`: the manifest records the SM8250 patch
  boundary but does not claim a supported package or deployed binary.

## `platform.qcpep-patcher`

- `gen_sm8250_fix.py` is shared byte-for-byte with the older d3c investigation.
- `work/dev/d3-pep/gen_sm8250_fix.py` and `sm8250_fix.json` are also
  byte-for-byte equal to the registry tree; its `patch_qcpep.py` is equal to
  the d3c entrypoint but differs from `data/xe/elish-pep/patch_qcpep.py`.
  The three patch entrypoints remain explicitly separate variants. The old
  generated outputs are evidence/artifacts, not canonical inputs.
- The module is active investigation only; no signed or device authority is
  inferred.

## `platform.sensors-slpi`

- The tree is an unresolved experiment combining an SLPI firmware image,
  SCSS ACPI visibility change, qcpep patching, registry scripts, and Kona
  sensor packages/configuration.
- `PLAN-SLPI.txt` itself records unverified compatibility risks (SM8150-origin
  FastRPC pieces, elish sensor configuration gaps, and staged boot criteria).
- `pep/patch_slpi_pep.py` contains a signing-bearing helper referencing the
  protected certificate area; it was read only and must not be executed by an
  offline architecture gate.

The machine-readable manifest and hash gate are
`PLATFORM-SUBSYSTEMS.json` and `verify-platform-subsystems.ps1`. Static
consumer/caller evidence is in `PLATFORM-CALLERS-AUDIT.md`.
