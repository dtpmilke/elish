# Wireless subsystem audit

Scope: offline source/package/patcher boundaries only. Certificate files,
signing helpers, device state, boot images and live KD were not read or run.

## Bluetooth

- The vendor `qcbtfmuart8250.inf` and `qcbtfmuart8250.sys` are byte-identical
  to the local `data/xe/elish-bt` copies. This proves a preserved baseline, not
  that the baseline is correct for QCA6390.
- QCA6390 work is layered: `patch_qcuart.py`, `patch_qca6390.py`, optional
  `patch_ibs.py`, and the NVM patch are separate transformations. The public
  `release/bluetooth/patch_bluetooth.py` is a different wrapper/entrypoint.
- `work/dev/bt-d3` is a separate power-management experiment. It documents the
  actual registry key read by the decomposed driver, but its hypothesis still
  needs device evidence.
- Authority remains `unresolved`: the release patcher is public, while the
  driver/firmware/package combination and suspend/resume behavior are not one
  verified canonical source.

## WLAN

- The Kona `qcwlan8250` package, the Microsoft Update `qcwlan6800sc81` package,
  the `qcw-pkg` qcwlan8350 candidate, and the patched `qcw-patch` artifact are
  distinct inputs. Their INF and binary hashes are intentionally separated.
- `release/wifi/patch_qcwlan.py` and the newer
  `work/dev/release-patchers/qcwlan/patch_qcwlan.py` are different entrypoints;
  the release wrapper is not silently treated as the working patcher.
- Wi-Fi also depends on the separately audited `elishpcie` and `PcieInitDxe`
  boundaries, plus firmware/BDF selection under `data/xe/elish-wifi`.
- Authority is `active-investigation`: the notes record successful historical
  operation, but firmware choice, cold calibration, DMA coherency, UEFI variant
  and retry behavior are not a single reproducible public package contract.

The machine-readable manifest and gate are
`WIRELESS-SUBSYSTEMS.json` and `verify-wireless-subsystems.ps1`.
