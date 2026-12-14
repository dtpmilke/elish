# Fix Kona ChipInfo output widths in ACPI updates

### Changes

Pass protocol-typed temporary variables to `GetChipFamily` and `GetModemSupport`. Convert the returned values to `UINT16` for the existing two-byte `SDFE` and `SIDM` AML updates.

### Reason

Both ChipInfo outputs are four bytes on ARM64. The old casts let the protocol write four bytes through pointers to two-byte locals, potentially overwriting neighboring stack data. On an elish (Xiaomi Pad 5 Pro) bring-up build, the live Windows DSDT reported `SOID = 0` before the buffer-width fix and `SOID = 0x164` afterward.

### Checklist

* [x] Have the Changes been Tested?
* [x] Has the Source Code been Cleaned Up?

The patch applies cleanly to the current base. A targeted ARM64 Clang compile against the upstream ChipInfo headers checked both protocol calls and the two-byte AML values. The tablet observation comes from an earlier elish build using the same buffer-width fix. A full UEFI build and boot of this revision are pending.
