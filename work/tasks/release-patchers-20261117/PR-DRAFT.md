# Add elish UEFI, Wi-Fi, display, touch, and Bluetooth sources

This adds sources and reproducible build instructions for the Xiaomi Pad 5 Pro Windows on ARM bring-up.

- Use 32-bit ChipInfo output buffers before assigning the 16-bit ACPI fields. The tested UEFI build reported `SOID = 0x164` in the live DSDT.
- Reproduce the unsigned Wi-Fi patch from the original `qcwlan6800sc81.sys` with input and output hash checks.
- Generate the K81 panel configuration from a local UEFI XML with a verified input and output hash. The internal panel displayed an image in E1cp.
- Build the NT36523 touchscreen driver using a local WDK and firmware from the user's Android image. Touch input was confirmed on the earlier signed build.
- Reproduce the QCA6390 UART, HCI, and NVM patches. The radio and Bluetooth stack came up in the November 2 test.
- Document local inputs, hardware validation, and how to send the SOID fix to Mu-Silicium from a fork.

The Wi-Fi, display, and Bluetooth outputs match the local reference files byte for byte. The touchscreen firmware arrays match the prior generated header. The new ARM64 driver built successfully and still needs a tablet test. The UEFI patch applies to the preserved baseline source.
