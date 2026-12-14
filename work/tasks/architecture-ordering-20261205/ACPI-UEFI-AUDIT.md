# ACPI / UEFI boundary audit

## ACPI

- `data/xe/elish-windows/acpi` is the broad local source/tool tree: 61 files in
  the current read-only inventory, including v7/v8b DSDT/SSDT variants and
  I2C/IPCC/GPU patchers.
- `release/acpi` is a reduced public slice containing a README, one BT SSDT
  and a DSDT patch. `release/acpi/elish-SSDT_BT.asl` is byte-equivalent to
  `data/xe/elish-windows/acpi/v7/elish-SSDT_BT.asl`:
  SHA-256 `03AEE8211ADD83D0BD5DAACFFF46870B4106894FAC9CE5768A2F4FC9E9E0A7C9`.
- The release slice is therefore a selected export, not a complete mirror of
  the broad ACPI tree. The manifest keeps the boundary explicit and does not
  infer that the DSDT patch represents the whole v7/v8b chain.

## UEFI

- The comparable text/source subsets of `data/xe/elish-src` and
  `data/xe/elish-windows/uefi` contain 12 common files; all 12 have equal
  SHA-256. The Windows tree has 14 additional selected text/source files,
  including `PcieInitDxe`, `EpssPerfDxe`, `TouchProbe`, decompiled ACPI and
  `msd_patch.py`; the source tree has 5 local helper files.
- Representative equal files are `elish.dsc`, `MemoryMapLib.c`, and
  `ConfigurationMapLib.c`. `PcieInitDxe.c` exists only in the Windows UEFI
  shadow in this comparison.
- Project documentation identifies the live Mu-Silicium tree in external WSL
  (`~/Mu-Silicium`) as the authority and calls the C: copies stale/slices.
  This audit preserves that authority statement; it does not promote either
  local copy to canonical or attempt to export the WSL tree.
- The local blob inventory does provide SHA-256 evidence for four built images
  (`data/xe/elish-windows/blobs/MANIFEST.sha256`), and the public README records
  baseline `4bd8ae83bf37de41777f19e0777db70f59383a6d`. This proves local blob
  integrity only; it does not bind the images to all Mu-Silicium submodule
  commits, `Mu_Basecore.diff`, or a unique export/build identity.

## Decision boundary

The machine gate checks the observed subset/superset relationship and the
release BT equivalence. It does not compare binary/AML blobs, choose between
UEFI variants, or touch boot/BCD/boot_b. A future migration needs an explicit
WSL export decision and a separately reviewed ACPI/UEFI build contract. The
machine manifest now records that PcieInitDxe/Wi-Fi choice as `unapproved`, with
only `external-export` and `local-shadow-evidence-only` allowed states.
