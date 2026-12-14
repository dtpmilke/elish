# E190: Adreno power ordering and real Qualcomm SMMU interface

Live read only: on EL the installed qcpep, qcsmmu and QCDX hashes match the
archived binaries. PnP exposes the Qualcomm SMMU device interface on exactly
QCOM DEV_2509 instance 1 (MMU1); the ICB entry on PEP0 is also exposed.
A published ICB interface does not show that the underlying arbiter initialized.
In this boot QCDX is stopped, Basic Display is active and no IORT was visible.

Power: the original MMU1._PS0 takes the GPU-specific GCC votes, requests CX,
polls, then always writes AHB even after the CX timeout. The candidate instead
checks usable reads and CX power before that write, and checks the AHB branch
and CX before reporting ready. XPS0 exposes the last result without touching
registers. _PS3 and the PEP, DSI and other scopes were not changed. The actual
offline AML has all bytes outside the MMU1 scope preserved from the capture,
apart from table length/checksum. The emulator ran ready, CX timeout, invalid
read and AHB timeout; this is not a hardware validation.
ELSHGPU-E190-mmu1-only.offline.aml SHA256:
2c5e9a8d0089a144bc4da1ba78a4beedc2766da7802c32bd02c5c01320f70096.

Memory: the exact QCDX selects the board SMMU target and queries proprietary
v2 C178BD17-15DC-4145-A907-61327EC6284D (version 2, 0x1a0 bytes), with
fallback v1 FBF4F730-5D06-4B12-A3E3-83BD94ED1A45 (version 1, 0x198 bytes).
The installed qcsmmu publishes v1. The PnP class 9833C712 is target discovery,
not the callable interface GUID. The new ARM64 query binder verifies the
MMU1 PDO, uses the documented KMDF interface request, and dereferences
immediately. It calls no private memory operations. It compiled with
WDK /analyze /W4 /WX, but was not run on the tablet.
SHA256 82A7C5EBB883273B5CB3E7144286B46DD1545A17A88ABD5FE9A3839F73B78B12.

Remaining: validate the actual board-correct PEP/ICB transport and real
GraphicsGmuPT create/map/completion at the installed provider. Do not equate
an SMMU interface reference with a context-bank lease, or cast the vendor's
context to a Windows HAL IOMMU domain. The AML only changes the MMU power
precondition; it does not repair the incompatible PEP interconnect topology.
No tablet reboot, package installation, or GPU binding occurred this turn.

## Minimal temporary image

Mu-elish-E190-mmu1-guard-OFFLINE.img SHA-256:
7cf6ae0532f19963792741b73e89768e3238a2904f05d73688715636e3f55.
repack-e190.py checks the exact E190 and SSD3, moves the existing AHB enable
inside the CX success branch with the same AML length, and verifies the
LZMA/gzip round trip and the original Android ramdisk. iasl independently
decoded the new _PS0 with AHB only in the success branch. Inner placements,
non-ACPI content, and other AML scopes are unchanged; outer container
sizes/checksums were rebuilt. This is intentionally the shorter edit, not
the expanded XPS0/status-readback AML. PEP still uses the old global ICB
tables; do not mistake this image for an Adreno fix. Not sent to the tablet.
