# Remaining `wifi-*` experiment boundary

The existing wireless gate covers source/package/patcher files for Bluetooth
and WLAN, while the PCIe/UEFI gates cover their documented source copies. The
remaining six `work/dev/wifi-*` directories are now explicitly separated:

- `wifi-gpio20`, `wifi-u1`, `wifi-wlaon`: registry-referenced experiment
  candidates with existing reports/source evidence.
- `wifi-diag`: diagnostic evidence only.
- `wifi-pcie-diag`: device-scope diagnostic evidence, not a package authority.
- `wifi-uefi`: UEFI build/artifact evidence, not a local runtime authority.

`verify-wifi-experiment-boundary.ps1` requires exact immediate-child coverage
and marks every entry `not-executed`. This prevents a device-oriented branch or
UEFI artifact directory from silently becoming a WLAN source/package owner.
The overlay inspects directory boundaries only; no deploy, firmware, boot, or
device script was run.
