# QEMU PCI smoke and host interruption

The Hyper-V VM, checkpoint and both disk files were removed after verifying
the VM UUID, COM pipe and disk chain. The test evidence and the verified ISO
were preserved. See `../remove-hyperv.log`.

The isolated QEMU VM uses a separate VirtIO display device, PCI ID
`1AF4:1050`, alongside its standard VGA console. The AMD64 INF was updated
for this device and versioned 0.4.0.0. InfVerif /w, InfVerif /h and Inf2Cat
passed. The SYS hash is identical to v0.3. The guest disk was prepared from
Windows 11 Enterprise LTSC Evaluation, build 26100.

The first boot used WHPX and a VHDX and reached KD. It then bugchecked with
`0xC000021A` and inner status `0xC0000102` before the miniport loaded.
The host logged an NTFS index corruption event during the subsequent
read-only mount of a copy of that test disk. The second boot used TCG and
QCOW2. It also reached KD, then the host stopped unexpectedly on December 6
at 21:00:16 (Dubai). The host booted again at 09:09:43 on December 7.
Kernel-Power 41 had `BugcheckCode=0`. EventLog 6008 confirmed the unexpected
shutdown. No matching WHEA or Resource-Exhaustion-Detector event was found.
There is no established cause for the host interruption.

The third run used QCOW2 and WHPX and reconnected KD. It was paused via QMP
after the user reported the host freeze. QMP verified `status=paused`.
The first three boots did not reach A6xx StartDevice. The tablet was outside
the scope of all operations.

The host rebooted again on December 7 at 09:15 after an unexpected stop
recorded at 09:13:53. The host minidump is `120726-9484-01.dmp`.
Offline KD identified a single overlong DPC or ISR (`0x133`, argument 1
zero) with `nvlddmkm.sys+0x32c57e` on the stack and
`0x133_DPC_nvlddmkm!unknown_function` as the failure bucket. The dump
does not identify the trigger. This host bugcheck occurred after the
third guest had already been paused. The next guest boot uses no QEMU
display window, 2 vCPUs and 4 GiB while retaining the serial KD channel.

The [Mesa Turnip Windows architecture](https://github.com/strongtz/mesa-turnip-windows/blob/main/docs/architecture.md)
and [pinned WDDM backend](https://github.com/strongtz/mesa/blob/16f87fbcc8e1aced8b2778e4df639762974f9e34/src/freedreno/vulkan/tu_knl_wddm.cc)
are references for later Vulkan user-mode work. The upstream project depends
on the stock Qualcomm KMD and targets Adreno X1-85 with private interface 4.50.
The AMD64 smoke tests the miniport callback independently of any Vulkan ICD.

## Result on December 7

The headless guest reached Windows Setup with the expected PCI device. The
first installer attempt stopped on OVMF's undefined SecureBoot variable.
The following attempt verified the PCI device and boot settings, then hit
Access Denied in Import-Certificate. The successful run read the Windows
Secure Boot state and used CertUtil to import the test certificate inside
the guest. SignTool signed the guest copy of the catalog, and PnPUtil
installed v0.4.0.0 as oem0.inf with exit 0.

`kd-qemu-20261207-094115.log:62–65` records DriverEntry 0, AddDevice 0,
StartDevice `0xC00000BB`, and RemoveDevice 0. This verifies that WDDM
dispatched the real miniport StartDevice callback on the PCI fixture.
`guest-com2-20261207-094115.log` records PnP Code 43
(`CM_PROB_FAILED_POST_START`) with device ProblemStatus 0. The KD line
states the callback's return. The probe leaves hardware activation closed
until platform discovery is implemented. No physical GPU was exercised.

## Successful StartDevice callback on the PCI fixture

The same headless QEMU guest installed diagnostic v0.4.1.0 and fixture
v0.5.0.0, in that order. Both passed WDK package validation. The portable
A6xx and PnP tests passed, including ARM64 core and WDDM compilation.

- v0.4.1.0: DxgkCbGetDeviceInformation returned zero. ElishProbeResources
  reached the unimplemented A650 platform discovery branch, returned
  ELISH_PNP_BACKEND, and ElishStartDevice mapped it to `0xC00000BB`.
- v0.5.0.0: the AMD64-only fixture verified the PDO, read the PCI
  configuration header, matched the QEMU 1AF4:1050 identity including
  subsystem, revision and class, and found two translated memory ranges.
  Its StartDevice returned `0x00000000`. It operates without VidPn sources,
  display children, MMIO access, or hardware command submission.

Evidence: `kd-qemu-20261207-094815.log` and
`guest-com2-20261207-094815.log`. PnP Code 43 persisted after the successful
callback. No claim is made about subsequent adapter initialization.
The physical A650 platform discovery behavior was unchanged.

## Code 43 after StartDevice

Instrumented v0.5.1.0 reproduced the problem. After StartDevice returned zero,
the request `DXGKQAITYPE_DRIVERCAPS` (type 1, 592 output bytes) received
`STATUS_NOT_SUPPORTED`. Dxgkrnl then stopped the adapter. See
`kd-qemu-20261207-095558.log`.

The QEMU-only v0.5.2.0 package returns a size-checked DXGK_DRIVERCAPS with
unsupported features cleared. Both StartDevice and the capabilities query
returned zero. PnP still recorded Code 43. The traced retry recorded
`DpiFdoStartAdapter` returning `0xC0000034` (`STATUS_OBJECT_NAME_NOT_FOUND`)
and the pre-cleanup marker `0x3B7D`. In the matching guest dxgkrnl image,
that branch follows the failed `DxgkAddAdapter` call. Inspection of the
`DXGADAPTER::Initialize` path at RVA `0x182c5a` identified the missing UMD
diagnostic for this non-compute adapter. The fixture INF stages a KMD and
contains no UMD. See `kd-qemu-20261207-100451.log` and
`guest-com2-20261207-100451.log`.

A working full graphics adapter requires a compatible UMD and the
corresponding render DDIs. A display-only fixture would require an actual
display path and its display-only DDIs. Neither path was completed in this
run. The test guest was paused. The tablet was not accessed.
