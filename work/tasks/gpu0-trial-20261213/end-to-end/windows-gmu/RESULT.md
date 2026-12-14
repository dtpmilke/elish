# Windows-native baseline and GMU mapping candidate

Built elish_gmu_wdk_map.c as ARM64 with WDK 26100 and /analyze, /W4 /WX.
SHA-256 95BDC34E418F38B05506EC9605CB220B3E485CA3E634B9963A6C69D545CEFEA9.
It uses dedicated locked MDL memory, maps only the four predetermined
GMU firmware/HFI addresses using Windows IOMMU, and releases only after
unmap and domain flush. It deliberately cannot attach or change a stream.
The caller must establish an exclusive, coherent Windows-managed domain
for SID 5 / CB 3 and a held-reset lease. The archived QCOM registry/AML
identifies that usage, not Windows HAL ownership. No IORT ACPI table was
found in the checksum-valid static FD/FV table scan for E190; runtime
installation of an IORT table is not ruled out. A guarded Windows platform
probe was built and its firmware enumeration smoke-tested only on x64.
Read the tablet's live firmware table and PnP state before selecting a
mapping transport. No integration into a live driver, boot, or installation.

Candidates to reduce board workarounds:
- Touch: current NT36523 driver uses a proprietary Novatek SPI protocol and
  presents HID through Windows. Archived installer manually created service
  and ROOT NVTBB records. Prefer rewriting installation as a proper
  catalog-signed ARM64 package from DriverStore with the inbox HID/KMDF
  bridge; do not bind HidSpi to the chip merely because it uses SPI.
  The existing INF has no catalog, copies to dirid 12, and the current
  binary reads a hardcoded service registry path. A packaging migration
  therefore also requires moving settings (Panel, logs) to supported keys.
- USB: distinguish inbox xHCI/USB classes from connector/PHY/PD control.
  No UCSI match in the archived AML search. The board DTS uses Qualcomm
  PMIC/PHY; do not invent a UCSI-compatible ID. Current qcpmictcc disable
  is a boot/peripheral workaround; capture current USB stack and test
  host/data/charging first.
- Wi-Fi: retain QCA6390 driver and firmware; remove the ad hoc PCIe reset
  retry only after normal cold boots and resume pass with no resets.
- Audio: Windows endpoint services do not configure the board DSP and
  CS35L41 amplifier chain. Keep the board-specific kernel layer and
  validate physical playback/recording; use inbox audio above it.
- Graphics: Basic Display is a stock recovery path, not acceleration.
  Keep default TDR instead of masking faults. Verify explicit Qualcomm
  adapter draw/readback (software flag alone is insufficient), then
  separately verify panel, resume, Wi-Fi/USB, and first controllable race.
