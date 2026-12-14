# EL end-to-end GPU acceptance chain, Dec 13 2026

1. Correct board and startup: REV_0D1E, verified E190 image and Basic Display fallback. Reproduced QCDX StartDevice failure and Code 43; no stable acceleration.
2. Interconnect and hardware power: live CMD DB has no SN14/SN15, qcpep ICB initialization returned 0 and did not register its arbiter. Board-native paths: GPU configuration SN11/CN0; memory MC0/SH0/ACV; PCIe and USB excluded from the GPU config packet. No demonstrated Windows owner that will hold CX/GX without clashing with the platform PEP. Do not replace the global PEP with the CPU-only lab module.
3. MMU1, GMU and secure firmware: PDO identities and parts of archive HFI are known. Require the owner of real GMU IOMMU mappings, valid PIL memory ownership, successful ZAP/PAS LOAD/AUTH, and proper unwind. Earlier merged run accepted HFI then failed later; an ACK is not a healthy GPU.
4. HFI BW/performance: builder in a003-elish.py creates the two-resource GPU configuration variant using live CMD DB metadata and historical observed values. DDR rows are identical to the two acknowledged QCDX A003s. Wait policy is an explicit unproven input, and compatibility with the current GMU/PIL combination must be verified. The script writes no packets and does not install.
5. Rendering: once power, clocks, IOMMU, firmware and interrupts pass, require successful draw/readback on the physical DXGI adapter LUID, not WARP. Then run repeated rendering and sleep/resume, record device removal and TDR.
6. Built-in output: independently require interactive windows and present under the panel's verified mode with no visible flicker, plus working Wi-Fi/USB/audio and rollback. A render-only driver cannot close the built-in display issue by itself.

Fastest credible real-hardware route: preserve the vendor WDDM/display stack while confirming a board-correct, isolated interconnect/power path, then run the rest of the above chain. An early fail or BSOD must halt rather than trigger automatic retries.

