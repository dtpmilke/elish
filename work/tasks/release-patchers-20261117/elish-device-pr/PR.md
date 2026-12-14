# Add initial Xiaomi Pad 5 Pro (elish) UEFI support

## Device Information

- **Name:** Xiaomi Pad 5 Pro
- **Codename:** `elish`
- **SoC:** Qualcomm Snapdragon 870 (`SM8250-AC`, Kona)

## Proof

Pending a photo of this DEBUG build at BDS on the tablet.

## Checklist

* [ ] Have the Changes been Tested?
* [ ] Has the Source Code been Cleaned Up?
* [ ] Does the Device Reach atleast the BDS Stage?
* [x] Do you own the Device?

## Scope

This adds the initial AArch64 platform package, build configuration, memory and configuration maps, and firmware-volume definitions for elish. Device ACPI tables will be covered separately after the initial UEFI build is validated.

An earlier elish firmware and ACPI bring-up booted Windows on the test tablet. The Windows-side work is available separately. Touch input and Wi-Fi were observed on the tablet. Bluetooth radio and the Windows Bluetooth stack came up on an earlier image. Those observations belong to the earlier Windows bring-up. [Windows sources and build instructions](https://github.com/localuser/elish/blob/pr/verified-elish-fixes/README.md).
