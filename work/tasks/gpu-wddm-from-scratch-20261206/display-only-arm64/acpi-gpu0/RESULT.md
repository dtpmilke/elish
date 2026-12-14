# Elish A650 ACPI GPU0 display-only v0.5

The unsigned ARM64 package binds exactly
`ACPI\VEN_QCOM&DEV_253A&SUBSYS_MTP08250&REV_0D1E`. Its associated service
is `ElishA650Gpu0`. The ID comes from the
[saved QCDX PnP inventory](../../../baseline-audit-20261112/error-devices-soid3.txt#L40).
The synthetic ROOT and AMD64 packages are separate.

The ACPI variant emits `ELISH_GPU0_POST` kernel debug messages on
callback absence, acquisition, descriptor rejection, allocation or map
failure, successful mapping, and return of the POST descriptor on release.
Records include PDO, Dxgkrnl device handle during acquisition and mapping,
status, dimensions, pitch, pixel format, physical address, target ID,
ACPI ID and mapped length. The messages use
[DbgPrintEx with the IHVVIDEO component](https://learn.microsoft.com/en-us/windows-hardware/drivers/debugger/reading-and-filtering-debugging-messages).

## Offline results

- [Build log](build.log): ARM64 native PE, /analyze, InfVerif /w and /h,
  Inf2Cat and strict ApiValidator passed. The linked binary imports
  DbgPrintEx and uses DxgkInitializeDisplayOnlyDriver.
- [INF match test](inf-mock.log): the staged INF matched the archived
  GPU0 HardwareID and a case-insensitive equivalent. REV_011E,
  revision-free compatible IDs, QCOQCOXA, Basic Display, ROOT and VirtIO
  fixtures were rejected.
- [DDI mock test](driver-mock.log): tested POST diagnostics at the
  success and failure branches. The mock PDO went through StartDevice,
  fixed 1600 x 2560 VidPN commit and PresentDisplayOnly. Start and present
  returned 0x00000000. All 4,096,000 pixels matched, with row padding intact.
  The trace numbers are mock values. Mocks exercise ID matching and driver
  callbacks without running Windows driver ranking or rebinding GPU0.

The package and catalog are unsigned. No package was installed and the
tablet was untouched. The archived QCDX handoff supports the choice of
hardware ID. Actual POST delivery to this driver remains unverified.

## Reproduce

From the task root, run `build-offline.ps1 -AcpiGpu0`, then
`display-only-arm64/acpi-gpu0/Test-Binding.ps1` and `tests/run-tests.ps1`.

## Package SHA-256

- elisha650gpu0.cat 4E51FFD6A1325BE4FA9D61539828DD28DFDA7A4F908379F5A3BBCFCB82CC9BEA
- ElishA650Gpu0.inf 02A0151AA9F0F5AA4AAF1063E61DEB5925BAFBB37D24AD70D8885A55A64DE649
- ElishA650Gpu0.sys 2763E5F5822BB2D15F094F826E67AF24AB9AA8A83D17737A0C9DE9FF6EC09430
