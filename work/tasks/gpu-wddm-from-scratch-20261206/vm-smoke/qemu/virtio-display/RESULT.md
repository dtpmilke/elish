# VirtIO display-only in QEMU

The AMD64 package uses upstream virtio-win viogpudo at commit
54e1cb60bc25eb17b166ec2d8d2f81518449a4. The local INF targets the QEMU
PCI device 1AF4:1050, subsystem 1AF4:1100, revision 01. The upstream
driver sources were unchanged. Build and packaging used MSVC 14.44 and the
Windows Driver Kit. InfVerif /w and Inf2Cat for Windows 11 24H2 x64 passed.
The host build catalog is unsigned. The disposable guest signed its copy.

The first run on Windows 11 LTSC x64 26100 loaded the local package as
oem0.inf. PnPUtil reported Started for Elish lab VirtIO GPU DOD controller
and ranked the package above Microsoft Basic Display. QMP captured the
Windows region screen after reboot from head 0 of elish-vio, the only
VGA controller in the PCI inventory. The first test script stopped because
it treated PnPUtil 3010 (success with reboot required) as an error.

- [First guest PnP log](../guest-com2-20261207-101658.log)
- [PCI inventory](../qemu-pci-20261207-101658.json)
- [Windows frame from the VirtIO scanout](windows-scanout.png)
- [Build log with package hashes](build-display.log)

The test uses the display-only path of QEMU virtio-vga with 2 vCPUs,
4 GiB RAM and no network device. It covers display startup and 2D
scanout. The separate A650 driver and physical tablet were untouched.

## Repeat run

The corrected test accepted 3010 and verified PnP before painting.
COM2 recorded problem code 0, devnode status 0x0180210A (DN_STARTED)
and the VioGpuDod service. QMP screendump targeted elish-vio head 0.
The capture was 1280 × 800 and pixel samples matched all four guest-drawn
quadrants: magenta, cyan, blue and yellow.

- [Repeat guest PnP log](../guest-com2-20261207-102214.log)
- [Repeat PCI inventory](../qemu-pci-20261207-102214.json)
- [Verified VirtIO test frame](scanout.png)

## Reproduce

From the QEMU harness directory, run the package build at
virtio-display/Build-DisplayOnly.ps1. Run New-QemuProbeRetry.ps1
-VirtioDisplay from elevated PowerShell to build a disposable guest disk.
Run Start-QemuSmoke.ps1 -VirtioDisplay -Headless. Pass the new guest COM2
log to virtio-display/Watch-DisplayOnly.ps1 -SerialLog to wait for the
device state and check the colors.
