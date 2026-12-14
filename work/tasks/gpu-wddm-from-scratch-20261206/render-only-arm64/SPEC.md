# A650 render-only ARM64

Add a separate unsigned render miniport prototype. Reuse the A650 profile
and ring. Model one system-memory aperture and one serialized graphics
queue. Use Linux A6xx indirect-buffer packet layout and WDDM paging,
submit and fence callback types. A native platform provider must establish
GMU, SMMU and ownership before opening the queue.

Verify the WDK-typed aperture map, GPUVA submission and fence sequence
with an in-process backend. Test bounds, overlap, cleanup and backend
failure without touching hardware. Prepare a standalone D3D11 triangle
acceptance executable for a future hardware UMD. No installation, signing,
tablet I/O, boot operations, or display-only package changes.

## GMU/SMMU/IRQ slice

Provide an A650 engine backend with explicit power, SMMU domain, GMU
firmware/HFI and SQE bring-up boundaries. Use a mapped 32 KiB ring and
coherent fence writeback, Linux A6xx CP/IRQ registers and a CACHE_FLUSH_TS
event. Validate start, reverse cleanup, MDL map/unmap, doorbell barriers
and WDDM ISR/DPC completion with the same production backend and fake
platform resources. The native Windows provider remains gated until the
SM8250 hardware resource and secure firmware handoff are verified.

## Windows resources and DMA preparation

Cross-check Windows' archived GPU0 resource request against DSDT and the
QCDX MMIO snapshot. Validate Dxgkrnl-translated GPU and GMU memory windows
during StartDevice without mapping registers or inferring the IRQ vector.
Prepare contiguous DMA ring/fence allocation via Dxgkrnl CPU mapping
and ADL APIs, with rollback tests and separate CPU/DMA addresses. Keep
native port acquisition closed pending a verified power/firmware and
interrupt-routing contract. No tablet, deployment, signing, or live KD.

## GMU/HFI startup verification

1. Compare Linux CM3 and HFI v2 startup with saved QCDX/ACPI evidence.
   Keep the Windows firmware loader, power ownership and clock/bus votes
   behind the native port boundary.
2. Let the engine check the CM3 version-dependent ready marker and the
   HFI queue-ready flag under a finite deadline. Send the final HFI START
   only after platform setup, and require an ACK that matches the request.
3. Build the unsigned ARM64 prototype. On mocks check both CM3 markers,
   stuck CM3 and HFI, stale and failed ACKs, rollback, and a full fence
   completion after restart. No tablet disk, signing, install, or live KD.

## Windows GMU register offsets and logical ADL paging

1. Reconcile GPU-relative DWORD addresses with the Windows GMU subwindow.
   Exercise the same checked offset conversion in the GMU handshake mock.
   Keep native MMIO and firmware startup gated on platform ownership.
2. Accept contiguous logical ADLs in the paging DDI. Copy the effective
   logical address into the queue mapping, check the page range and keep
   the mapping live through WDDM fence completion. Retain the MDL path.
   Leave WDDM 3.0 capability negotiation pending native integration.
3. Report the failing startup phase and distinguish it from a CP/fence IRQ
   fault. Verify rollback, replay the saved QCDX reply and rebuild ARM64.
