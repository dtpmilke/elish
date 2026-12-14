# EL ARM64 REV_0D1E, 13 Dec 2026, second authorized attempt

Marker 00:36:53.9756935 +04. SetupAPI selected oem7.inf, requested no reboot. The old interrupted preflight never created an ETL, was disarmed by an exclusive marker, and did not switch the device.
- DxgKrnl 138 at 00:36:59.260015 and 139 at 00:36:59.470755, same thread/context: StartDevice status 0xC0000001 after 210.740 ms.
- DxgKrnl 549 follows, then exact REV_0D1E Kernel-PnP 830 at 00:36:59.471077, Code 43 and ProblemStatus 0. Kernel-PnP 860 confirms QCDX Code 43.
- Both circular log sessions stopped with RC0. Vendor trace contains 52 QCDX events, 50 on the main thread. All 50 event IDs and their payloads match the 12 Dec REV_0D1E trace byte-for-byte. No 0xE1A1000F marker; the same external signature does not prove the particular return branch inside qcpep.
- Local SYSTEM restore completed with result 0, BasicDisplay selected, probe returned no problem with DN_STARTED, and the temporary task was removed. No reboot, registry policy change, firmware change, or third activation. No D3D acceleration demonstrated.

The stock trace is now reproducible, but another unchanged run will not distinguish the ICB return paths. A future diagnostic should observe whether /icb/arbiter is registered, whether creating GPU_PEP_DDI_QUERY succeeds, and the resulting node count, before changing BCM names or testing D3D11.
