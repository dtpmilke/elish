# Elish A650 render-only ARM64 v0.5

The unsigned package binds synthetic ROOT\ELISHA650RENDER. The production
engine sequences platform power, SMMU domain and boot DMA mappings,
GMU firmware startup, HFI startup and SQE bootstrap. CM3 readiness, HFI
queue readiness and HFI START response each have a 10 ms polling budget.
The SQE port wait remains bounded at 100 ms. Stages unwind in reverse.
SMMU map/unmap and IOTLB synchronization are provided by the platform port.

The CP backend programs A650 CP_RB_BASE and CP_RB_CNTL for a 32 KiB ring,
stages the type-7 IB and CACHE_FLUSH_TS fence writeback event, publishes the
ring memory, and writes CP_RB_WPTR. On a relevant RBBM interrupt it acks the
status and checks coherent writeback against the active sequence before
notifying Dxgkrnl. WDDM receives the original submission ID through the
ISR and DPC. CP errors and out-of-range writebacks fault the queue.
Stopping disarms interrupts, synchronizes the ISR, flushes DPCs and
quiesces the engine before releasing its SMMU domain.

References:
[redacted]
[redacted]
[Linux A6xx register map](https://raw.githubusercontent.com/torvalds/linux/master/drivers/gpu/drm/msm/registers/adreno/a6xx.xml),
and [WDDM completion notification](https://learn.microsoft.com/en-us/windows-hardware/drivers/display/submitting-a-command-buffer).

## Verified offline

- [Build log](engine-build.log): native ARM64 PE, MSVC /analyze,
  InfVerif /w and /h, Inf2Cat and strict ApiValidator passed.
- [Mock log](engine-mock.log): the actual WDDM table and engine backend
  used mocked power, firmware, SMMU, DMA and MMIO. The flow covered HFI
  timeout and rollback, successful retry, SMMU mapping, ring wrap,
  publication barrier and doorbell, fence writeback, IRQ, DPC and query.
  WDDM submission 71 completed. Shared, stale and duplicate interrupts
  caused no false completion. Simulated CP error faulted submission 72,
  and a failed teardown kept the domain until a successful retry.
- The previous CPU-simulated triangle still passed. The separate
  [ARM64 hardware triangle](triangle/out/arm64/triangle.exe) remains
  available for a future D3D11 UMD.

## Windows resource and DMA preflight

The [archived E1g GPU0 node](../../gpu-ring-probe-20261111/e1g/kd-devnode.txt#L5)
is QCDX REV_011E. Its resource request records GPU 0x03D00000/0x40000,
GMU parent 0x03D60000/0x3F000 and interrupt 0x14C. A separate
[QCDX context dump](../../gpu-ring-probe-20261111/H-dump.txt#L113) contains
both MMIO bases. The [Linux SM8250 DTS](https://code.googlesource.com/linux/torvalds/linux/+/3e7aeb78ab01c2c2f0e1f784e5ddec88fcd3d106/arch/arm64/boot/dts/qcom/sm8250.dtsi)
places GMU registers at 0x03D6A000, offset 0xA000 inside the parent.
The archived [XCRS variant](../../slpi-uefi-20261123/DSDT-h0on-slpi.dsl#L67887)
lists different windows, 0x02C00000/0x02C60000. The known Windows layout
is treated as a candidate, independent of the separate REV_0D1E display
INF. PnP resource presence and span are checked at StartDevice. The
parser counts IRQ resources and leaves the translated CP IRQ unassigned.

The prepared DMA helper checks the available Dxgkrnl callback table.
It uses one adapter memory object for a 32 KiB ring and a separate 4 KiB
fence page, plus a CPU mapping and a contiguous address descriptor list.
The hardware-facing address comes from the ADL, with no CPU physical or
virtual address substitution. Cleanup releases ADL, unmaps the CPU view,
then destroys the object. The helper is exercised with mocked callbacks.
[Microsoft DMA remapping and ADL contract](https://learn.microsoft.com/en-us/windows-hardware/drivers/display/iommu-dma-remapping)

[ARM64 v0.3 build](windows-io-build.log) passed /analyze, InfVerif /w and /h,
Inf2Cat and strict ApiValidator. [Mock log](windows-io-mock.log) verifies
resource matching, allocation failures and reverse rollback, then drives
the existing engine from the mocked ADL-backed ring through WDDM fence 71.

## Offline CP interrupt correlation

Linux SM8250 describes the GPU interrupt as GIC SPI 300, level high.
With the SPI offset of 32 this is GSI 332 (0x14C). Both GPU0 XCRS
variants in the saved Elish DSDT list 0x14C, as does the E1g
Windows resource request. E1g captured a removed devnode, and its
IoResList is a request rather than the allocated raw/translated pair.
It provides no translated Windows vector. Linux separately names HFI
and GMU interrupts (SPI 304/305); their routing on Windows has not been
inferred from the other ACPI entries.
[Linux SM8250 DTS](https://code.googlesource.com/linux/torvalds/linux/+/3e7aeb78ab01c2c2f0e1f784e5ddec88fcd3d106/arch/arm64/boot/dts/qcom/sm8250.dtsi)
| [Elish XCRS](../../slpi-uefi-20261123/DSDT-h0on-slpi.dsl#L67897)
| [E1g Windows request](../../gpu-ring-probe-20261111/e1g/kd-devnode.txt#L96)

The offline helper matches raw GSI 0x14C to the same descriptor in the
translated PnP list, using only two lists from the same start. The
[CP IRQ mock log](cp-irq-mock.log) checks a translated vector different
from the GSI and rejects missing, duplicate, malformed and MSI entries.
The helper passed ARM64 WDK contract compilation. The standalone
driver currently only receives Dxgkrnl's translated list. This change
does not wire an IRQ or replace the packaged v0.3 driver.
[Microsoft raw and translated resource contract](https://learn.microsoft.com/en-us/windows-hardware/drivers/kernel/irp-mn-start-device)

## GMU and HFI readiness checks

1. Reconcile startup sources. Linux distinguishes the CM3 version-dependent
   completion marker from the separate HFI queue-ready flag. HFI v2
   initializes performance/bandwidth and feature tables, starts core
   firmware, then issues START. The saved QCDX audit names Windows
   GFX_REG_CONT, GPU_CC, GPU_RSCC and PDC resources and identifies the
   CM3 result register, but it does not establish a safe Windows power
   provider for the new driver. The saved qcpil analysis is for GFXSUC/ZAP
   and does not prove a CM3 startup path.
[redacted]
[redacted]
   | [Archived Windows wake audit](../../audit-20261117/A-gmu-wake.md#L33).
2. The engine now checks either Linux CM3 marker, rejects an all-ones
   register read, waits for HFI queue-ready, requests preparation of the
   platform tables from its provider, and sends HFI v2 START itself.
   SQE startup requires a well-formed ACK with the echoed request and
   zero firmware error. Stale responses are ignored within the deadline.
   The native port still owns clocks, firmware loading, reset, mapped GMU
   register access, HFI queue transport, power/bandwidth votes and shutdown.
3. [ARM64 build](gmu-hfi-build.log) passed /analyze, InfVerif, Inf2Cat and
   strict ApiValidator. [Mocks](gmu-hfi-mock.log) cover both CM3 markers,
   stuck CM3 and HFI queue, stale-only ACK, malformed ACK, firmware error,
   reverse cleanup, and a successful restart through WDDM fence 71.
   The test replays the [archived QCDX Q1 reply](../../gmu-fwt1-20261117/logger-review/FWT4B-RUNTIME.md#L50)
   for a different request and verifies it cannot satisfy START. It is
   not an archived START ACK.

## Windows GMU register offsets and logical ADL paging

- The Windows resource parser validates the candidate GMU subwindow at
  0x03D6A000. Its bounds check resolves DTCM firmware version at +0xAFE0,
  CM3 result at +0x14070 and HFI queue status at +0x14600. The handshake
  mock uses that resolver. These offsets depend on the assigned layout.
  [KGSL register map](https://android.googlesource.com/kernel/msm/+/5f52b4ea5ee40fb018912edf008ed61ed562e535/drivers/gpu/msm/a6xx_reg.h)
  | [Windows resource and CM3 audit](../../audit-20261117/A-gmu-wake.md#L33)
  | [QCDX DTCM correlation](../../gmu-fwt1-20261117/logger-review/EXISTING-DTCM-CAPTURE.md#L25).
- The paging DDI copies a contiguous ADL's effective logical address into
  the aperture mapping. It rejects out-of-range, overflowing or
  noncontiguous ADLs. The mocked command uses a nonzero ADL offset,
  survives clearing the caller's paging arguments, and stays mapped
  after writeback until the IRQ completes fence 71. Legacy MDL mapping
  still passes. [Microsoft IOMMU DMA remapping](https://learn.microsoft.com/en-us/windows-hardware/drivers/display/iommu-dma-remapping).
- Startup reports the failing power, SMMU, CM3, HFI or SQE phase.
  Readiness timeouts return STATUS_IO_TIMEOUT. A CP/fence fault gets its
  own DPC message and faults fence 72. The unrelated QCDX HFI reply is
  replayed from the archive and ignored. Power, SMMU setup and CP/fence
  failure events are injected by the mock. The saved hardware SMMU
  fault packet has no native provider path in this build.
- [x64 mocks and ARM64 contract compilation](windows-backend-mock.log)
  and [ARM64 package validation](windows-backend-build.log) passed.

## Native boundary

The engine now parses the A650 GMU image before calling the platform power
operation. The verified 41,548-byte Elish fixture contains seven payloads
and nine reservations. The parser preserves overlapping reservations,
rejects overlapping payloads and requires each payload to fit its declared
region and a reservation. The GMU startup callback receives the validated
plan.
[A650 GMU loading reference](https://kernel.googlesource.com/pub/scm/linux/kernel/git/next/linux-next/+/eb413c99c921f34ccb49044c884d540c025990d8/drivers/gpu/drm/msm/adreno/a6xx_gmu.c)
· [Tests](gmu-fw-tests.log) · [ARM64 build](gmu-fw-build.log).

The [live GPU0 B0 resource inventory](../../clean-install-20261206/gpu-ssh/gpu0-live-resources.txt)
matches the GPU and GMU parent ranges used by the parser. The Windows preflight
now validates the Dxgkrnl register-mapping callbacks. The mapping operations
retain the original mapping bases and unwind a partial open. The
[x64 tests](mmio-map-tests.log) and [ARM64 WDK package build](mmio-map-build.log)
passed. The driver preflight does not map hardware on the tablet.

The synthetic ROOT package still has no Elish hardware binding. Even
after a successful resource and firmware preflight, ElishAcquireA650Port
returns STATUS_NOT_SUPPORTED. Native startup still needs PEP/RPMh power
and CM3 reset ownership, GMU SMMU mappings for ICACHE and HFI, and the
assigned translated CP interrupt. The driver registers as WDDM 2.0 and
has no D3D11 UMD. Native MMIO and DMA resources remain idle.

## DriverStore firmware and upload

The ARM64 INF puts `a650_gmu.bin` beside the driver at DIRID 13. The build
pins the image to the exact linux-firmware 20260221 binary and includes
the upstream license and notices. At startup preflight the driver opens
the image directory using its own driver object, reads the firmware
through a relative kernel handle at PASSIVE_LEVEL, and checks its length
and block structure before closing the handles and freeing the buffer.
[Firmware source](https://kernel.googlesource.com/pub/scm/linux/kernel/git/firmware/linux-firmware/+/refs/tags/20260221/qcom/a650_gmu.bin).

The upload callback checks every destination before writing the seven
payloads to ITCM, DTCM and ICACHE. Its caller must keep CM3 in reset and
provide a coherent CPU view of the GMU ICACHE mapping at IOVA `0x4000`.
The mock exercises the Windows copy callback on memory fixtures and
verifies that short ICACHE leaves both the MMIO and DMA buffers untouched.
[Tests](gmu-driverstore-tests.log) and [ARM64 build](gmu-driverstore-build.log).

## Tablet verification

Read-only SSH on EL showed the current Qualcomm display adapter failed
after start (Code 43). Explicit D3D11 device creation reached feature level
11.0 on two DXGI entries, both Microsoft Basic Render Driver
(`VEN_1414&DEV_008C`). No Adreno adapter was enumerated. The prototype
was not installed. No boot files, EFI, BCD or Android writes were performed.

## CM3 reset, GMU address checks and IRQ preflight

The ARM64 prototype contains a cold CM3 handoff. It validates the A650
ICACHE span and disjoint, page-aligned HFI and log ranges in the GMU
uncached window. It asserts reset, uploads the image, clears stale readiness,
programs the HFI and log addresses, and releases reset. A failed upload
leaves reset asserted. The corresponding stop operation holds reset before
the platform tears down its mappings. The platform is responsible for
CX/RPMh, GMU power and fence configuration, and the synchronized GMU SMMU
domain. A Dxgkrnl GPU ADL alone does not supply that domain.
[redacted]
· [Windows DMA remapping](https://learn.microsoft.com/en-us/windows-hardware/drivers/display/iommu-dma-remapping).

Resource preflight requires a usable level-triggered line interrupt.
The WDDM ISR dispatches on RBBM status for line interrupts. PnPUtil on EL
reported IRQ resources 115, 332, 206 and 207, including the expected CP GSI
332. This does not demonstrate delivery of a CP interrupt to the prototype.
Both Qualcomm platform drivers were running, and GPU0 remained at Code 43.
[Windows ISR contract](https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/dispmprt/nc-dispmprt-dxgkddi_interrupt_routine).

The Windows callback tests cover invalid IOVA overlap, reset retention on
upload failure and the HFI/log register values on the successful path.
The ARM64 WDK package passed validation. A temporary ARM64 D3D11 test
launched via SSH, enumerated only Microsoft Basic Render Driver and exited
with adapter rejection (3). No prototype deployment or EFI/BCD/Android
changes were made.
[Tests](cm3-start-tests.log) · [ARM64 build](cm3-start-build.log)
· [SSH D3D11](cm3-start-ssh-d3d11.log).

## HFI shared queues

The CM3 handoff now initializes the A650 HFI v2 command, response and
debug queue table in the caller's coherent 16 KiB GMU buffer. The queue
size and offsets follow the Linux A650 layout. The command writer
accounts for alignment padding before publishing a write index and
ringing the doorbell. The response reader bounds-checks the firmware
indices, message length and available words, with wrap handling.
The debug queue is initialized. Native debug draining and HFI
power/performance/bandwidth startup messages are pending.
[redacted]

[Offline tests](hfi-queues-tests.log) exercise MMIO-backed fixtures,
command padding across wrap, full-queue rejection before a doorbell,
and response rejection without advancing on invalid or short data.
[ARM64 build](hfi-queues-build.log) passed. The current native provider
still returns `STATUS_NOT_SUPPORTED` before power-up.

## End-to-end acceptance

| Stage | Current state | Hardware evidence needed |
|---|---|---|
| ACPI and binding | Existing Qualcomm KMD binds GPU0 REV_011E and reports Code 43. The new package targets synthetic ROOT. | New package binds the intended PDO and starts without disrupting the desktop or Windows boot. |
| Power | qcpep and qcsmmu are running under Windows. The new KMD has no verified owner for CX/RPMh votes and clocks. | Acquire and release power through the owning interface with GMU registers accessible across retry and teardown. |
| GMU SMMU | ICACHE/HFI/log geometry is checked. Existing GPU ADL support is for the GPU DMA path. | ICACHE, dummy, HFI and log pages are mapped in the correct GMU domain with verified visibility and synchronized teardown. |
| Firmware and HFI | DriverStore reader, CM3 reset, upload and HFI queue transport compile and pass offline checks. | Observe CM3 ready, HFI queue ready, ACKs for platform tables and features, then a matching START ACK. |
| CP and interrupts | SQE firmware staging, IB, ring and fence/ISR/DPC pass mock tests. ZAP activation and CP initialization remain open. | Submit a controlled IB and observe CP IRQ and GPU fence completion under Windows. |
| WDDM and D3D11 | Render-only prototype registers a WDDM 2.0 DDI table with paging and submission hooks. It lacks a complete allocation/context and caps contract and has no UMD. | DXGI exposes Adreno, the ARM64 triangle test opens that adapter and reads back the expected pixels. |
| Stability | No new KMD hardware run. | DWM and 3D load work without artifacts, timeouts or resets across restart and resume. |

## SQE staging and the current Windows platform drivers

The package includes the hash-pinned upstream A650 SQE image. The
archived Android image is 0.93, below the Linux A650 minimum 0.95.
The packaged upstream image has descriptor `0x016dd112`.
DriverStore preflight reads and validates both GMU and SQE images.
SQE staging strips the first container DWORD, copies into
CPU-coherent GPU-readable memory, zeroes the final page padding and
programs the low and high instruction base registers. It leaves the
SQE control register untouched. The platform supplies the DMA mapping
with CP quiesced. Secure ZAP and native CP initialization remain open.
[SQE firmware](https://kernel.googlesource.com/pub/scm/linux/kernel/git/firmware/linux-firmware/+/refs/tags/20260221/qcom/a650_sqe.fw)
· [Linux A650 SQE initialization](https://kernel.googlesource.com/pub/scm/linux/kernel/git/torvalds/linux/+/master/drivers/gpu/drm/msm/adreno/a6xx_gpu.c)
· [ARM64 build](sqe-stage-build.log) · [Offline tests](sqe-stage-tests.log).

Read-only SSH found both QCOM2509 instances and QCOM2519 healthy, with
GPU0 still Code 43. The SHA-256 of the current SMMU driver matched the
archived `qcsmmu8250-hupcf.signed.sys`. The PEP matched the archived
`qcpep8250-lpi.sys`. The HUPCF provenance check passed against the
xblfix baseline used in the earlier SMMU audit. The audit identifies
the OEM version-1 SMMU interface used by QCDX for domain TLB operations,
and shows why a successful TLB call alone is insufficient to establish
an active domain. The GMU-specific create/map/unmap and power lifetime
still need validation for the new KMD before it calls these facilities.
[OEM SMMU audit](../../audit-20261116/R2-flushtlb-cached.md)
· [HUPCF provenance](../../architecture-ordering-20261205/SMMU-HUPCF-AUDIT.json)
· [Windows runtime power management](https://learn.microsoft.com/en-us/windows-hardware/drivers/display/gpu-power-management-of-idle-and-active-power).

## GMU SMMU mapping lifetime

The prototype prepares four mappings through a domain provider while CM3
is held in reset. ICACHE starts at IOVA `0x4000`, the dummy page at
`0x60000000`, and the caller picks disjoint aligned HFI/log windows in
the uncached range. The setup initializes memory and publishes the boot
views only after successful domain synchronization. Cleanup withdraws
those views, unmaps in reverse acquisition order, and retains ownership
if an unmap fails. A retry works on the remaining mappings. The CM3
callback consumes the resulting mapping state.
[Tests](gmu-domain-tests.log) · [ARM64 build](gmu-domain-build.log).

Archived QCDX evidence traces HFI and log allocations through the
named `GmuInternal` domain, with separate VA reservation, MDL backing,
domain mapping and CPU alias. It also distinguishes `GmuCached`.
That establishes the architecture of the OEM path and its allocations.
The exact callable OEM domain methods, their lifetime, and the
CX/RPMh vote for a new miniport still require validation. Windows
Dxgkrnl DMA remapping specifies a domain for the logical graphics
adapter and does not establish access to a separate GMU domain.
The new callbacks have run against a mock provider. Native acquisition
still returns `STATUS_NOT_SUPPORTED` before power-up. No tablet writes
or deployment occurred in this iteration.
[QCDX HFI ownership](../../gmu-fwt1-20261117/native-wddm-review/HFI-OWNERSHIP-P1X.md)
· [Microsoft IOMMU DMA remapping](https://learn.microsoft.com/en-us/windows-hardware/drivers/display/iommu-dma-remapping).

## QCDX failure on the current Windows boot

Read-only SSH confirmed boot at 15:36:10 UTC+04 on 2026-12-07 and
GPU0 Code 43 with QCDX `oem7.inf`. Kernel-PnP event 411 at 15:37:51
reported `0xC00000E5` (`STATUS_INTERNAL_ERROR`). The present
`DEVPKEY_Device_ProblemStatus` property reads zero. These describe
the recorded startup failure and the current devnode respectively.
[NTSTATUS reference](https://learn.microsoft.com/en-us/openspecs/windows_protocols/ms-erref/596a1078-e883-4972-9bbc-49e60bebca55).

The existing restart ETL from this boot gives the inner status. DxgKrnl
event 137 recorded successful AddDevice. Events 138 and 139 share a
miniport context and bracket 112.38 ms in StartDevice, ending at
15:40:01.0532183 UTC+04 with `0xC0000001`. Event 549 reports the same
status and failure reason 1. Code 43 is downstream of that StartDevice
failure. The capture contains no direct evidence of a current SMMU
fault or a missing HFI ACK. [Restart ETL](../../clean-install-20261206/gpu-ssh/gpu0-qcdx-start.etl).

The installed QCDX hash matches local p2j
`30D72E11DC727BF30CD55786F6908720338BCEA988383E924CEE0F9B446F26B6`.
In this image, events 2422/2423 have descriptor RVAs
`0x195690`/`0x195A70`. Their emitting call sites
`0xAAEA8`/`0xAB20C` bracket the same helper and both carry the same
adapter argument plus zeros. Their presence does not establish a GMU
error. The Kernel-Pep events in that interval name the GPU frequency
and bandwidth objects and report zero-valued samples. Those samples
do not establish the CX power state. LiveKernelReports contained no
dump from this boot. A first failing QCDX subcall or a correlated HFI
or SMMU error is still needed before changing platform settings.

## Timing limits on the QCDX failure

The p2j image matched over SSH contains the same HFI GX-vote wait code
and timeout literal as the archived p1x failure. At RVA `0x2BEC20`
`KeWaitForSingleObject` receives the signed value `-10000000` from
`0x2BED08`. In 100 ns units this is a one-second relative wait. Only
`STATUS_TIMEOUT` at that site takes the diagnostic `0x497` path.
The same-thread DxgKrnl StartDevice interval in the saved ETL is only
112.38 ms. It rules out expiry of that particular one-second wait
inside this synchronous StartDevice call. An earlier rejection or a
fast error reply can still fail HFI startup.
[Wait semantics](https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/wdm/nf-wdm-kewaitforsingleobject)
· [Historical p1x failure](../../gmu-fwt1-20261117/native-wddm-review/HANG8-START-SOURCE.md).

Another p2j startup branch is compatible with the observed duration.
At `0x2BCA60` the driver polls GMU FW_INIT_RESULT. Each mismatch calls
`KeStallExecutionProcessor(1)`, with a count limit of `0x186A0`
(100,000) from `0x2BD118`. It checks exact equality against a
profile-selected value, `0x100` or `0xBABEFACE`. Exhaustion emits
diagnostic `0x77C` or `0x783`. No such diagnostic or final register
sample was captured for the current attempt, so the 100 ms budget is
a candidate and timing alone does not identify it as the cause.

The next decisive capture uses the driver's existing host-memory
diagnostic ring before failure cleanup and module unload. The p2j
error logger still uses the L0 pointer slot at RVA `0x1C6B80`, as
verified against p1x. The archived decoder works on the 0x2800-byte
buffer and reports IDs and relative return addresses. Capture would
separate the CM3-poll diagnostics, an early HFI failure, and a
different StartDevice branch without probing GMU registers. No live
debugger operation, driver patch or tablet write was performed.
[Existing L0 decoder](../../gmu-fwt1-20261117/buffer-review/analyze_hang8_start_failed.py).

## Debug transport check

The current 26H2 session is reachable by SSH through QCA639x Wi-Fi.
The kernel debug state reports disabled and debugger not present.
The BCD enumeration has one installed Windows loader, with no Debug
loader. The previous working debug run used a separate Debug loader
and a one-time boot selection. The temporary UEFI launch itself did
not enable Windows kernel debugging. QCDX is stopped after the failure,
so reading its ring in the ordinary Windows session cannot reproduce
the pre-cleanup state. No BCD, EFI, Android, driver or service changes
were made during these checks.
[Previous debug run](../../gpu-stabilize-followup-20261204/RESULT.md)
· [KDNET requirements](https://learn.microsoft.com/windows-hardware/drivers/debugger/setting-up-a-network-debugging-connection).

Run the package build with build-offline.ps1 -RenderOnly and tests with
tests/run-tests.ps1. See [package](package) for the unsigned artifacts.

## Package SHA-256

- ElishA650Render.cat A0CF35AD69628C598B34FC5B3B13421AE53C095BD7C1037561E7EEF6E9D65365
- ElishA650Render.inf 5013F92937EBA67F40B2B5ED8347378FE9D2C82FD0C26E9E4A6980CB28C238E5
- ElishA650Render.sys 565294691871DE3BB74F808B23D0EE0D339A874810268635914C6A7421A76F7D
- a650_gmu.bin DF79FA8482FCC7587BB239B9C9E2B24BCE4729893B990FE3F82B30DA8175B01C
- a650_sqe.fw C863CEAC3A823AF215205D7803776BFDC68098C2C2A5D2FD05B4AA77CD336B4B
