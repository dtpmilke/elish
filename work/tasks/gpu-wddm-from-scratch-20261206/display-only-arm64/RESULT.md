# A650 ARM64 display-only v0.4

## POST framebuffer and PDO evidence

- Saved E1ck KD trace [APDO return](../../display-scout-20261114/kd-out-e1ck.log#L4189)
  records status 0 for DeviceHandle ffff87813da88030. The descriptor contains
  width 0x640, height 0xA00, pitch 0x1900, format 0x16 (X8R8G8B8),
  physical address 0x9C000000 and target ID 0xFFFFFFFF. The caller maps
  to qcdxkm8250 + 0x293720, and the saved stack at lines 4266-4287 is
  within Dxgkrnl StartDevice. This is direct evidence of QCDX receiving POST.
- [Saved ACPI](../../display-scout-20261114/acpi/live.dsl#L67416) shows
  GPU0 with QCOM253A. [Saved PnP inventory](../../baseline-audit-20261112/error-devices-soid3.txt#L40)
  associates QCDX with ACPI\VEN_QCOM&DEV_253A&SUBSYS_MTP08250&REV_0D1E\0.
  This corroborates GPU0 as the QCDX PDO. The trace lacks a direct
  DeviceHandle-to-PDO dump for that call.
- [Fallback inventory](../../baseline-audit-20261112/full-soid3.txt#L71)
  lists ROOT\BASICDISPLAY\0000 and ACPI\QCOQCOXA\0 separately. The saved
  captures do not establish which fallback devnode receives POST.
- Archived UEFI marks 0x9C000000 as Display Reserved at
  work/tasks/release-patchers-20261117/elish-device-pr/source/Platforms/Xiaomi/elishPkg/Library/MemoryMapLib/MemoryMapLib.c:17.
  [Linux Elish DTS](https://android.googlesource.com/kernel/common/%2B/0049f04c7dfe977a0f8f6935071db3416e641837/arch/arm64/boot/dts/qcom/sm8250-xiaomi-elish-common.dtsi)
  independently describes 1600 x 2560 and a 6400-byte pitch.
  The driver accepts the address only from Dxgkrnl. There is no hardcoded fallback.

## Fixed-mode VidPN

The driver offers one 32-bit 1600 x 2560 source mode, a preferred target
and monitor mode, and source 0 to target 0 with identity transformations.
The target reuses the already programmed POST scanout. Pixel clock and
refresh are unspecified. Cofunctional enumeration preserves pivots and
pinned modes. Commit validates the topology and both pinned modes,
including D3DDDI_ID_ALL. Present waits for a successful commit and
skips writes while the source is hidden.

[Full offline log](vidpn-validation.log) shows:

- Native framebuffer backend with mocked Dxgkrnl and MMIO mapping:
  StartDevice = 0x00000000, one source and one target.
- Monitor recommendation, cofunctional enumeration, pinning of both
  modes, CommitVidPn, active path update and source visibility succeeded.
  PresentDisplayOnly = 0x00000000. All 4,096,000 pixels matched and
  framebuffer row padding stayed intact.
- Wrong mode, missing pinned target, rotated path, two-path topology,
  present before commit, hidden output, powered-off commit, and teardown
  were exercised.
- validate-all passed including ARM64 and AMD64 builds, /analyze,
  InfVerif, Inf2Cat and strict ApiValidator.

## Runtime boundary

The unsigned INF still uses synthetic ROOT\ELISHA6XX. No installation,
live KD, firmware changes, or tablet access were made. The saved QCDX
handoff does not establish that Windows will pass the same descriptor to
the new driver or that it can use the synthetic devnode on hardware.
Resume still requires a new Start to reacquire the framebuffer.

From the task root, run `validate-all.ps1` to repeat. The ARM64 artifacts are
under [package](package).

## Package SHA-256

- elisha6xx.cat 922AA603C482E4A782E98FE0E537A8C6FD7EA5ADA4885767751774F5A29CEEB0
- ElishA6xx.inf E29BA6F89A8B6EA83D4A4F6060665FB77CB10B1C942705F6CC586EAA72C36A0F
- ElishA6xx.sys 5E9FA3728733B70AEE465065C60A2C7E30DF6928BB50F6BDAA61A31BC57595D0
