# AMD64 WDDM guest result

2026-12-06, Hyper-V guest Windows 11 LTSC x64, build 26100.

The original AMD64 SYS passed the expected SHA-256 gate. The test catalog
was signed only in the guest. DevGen created ROOT\DEVGEN\{2F9F1AD7-B1DA-954A-9E6C-69F553C0C105}.
PnPUtil staged and installed the package as oem0.inf, with install exit 0.
SetupAPI line 563 records a failure to start the devnode with problem 37
(CM_PROB_FAILED_DRIVER_ENTRY), status 0xC0000059 (STATUS_REVISION_MISMATCH).
PnP therefore did not reach AddDevice or StartDevice for this driver.
There is no StartDevice return status in this run.

DriverEntry passes through the return from DxgkInitialize in the current
source. The guest result identifies the registration phase and status,
but the exact internal revision check was not captured in KD. A failed
command-file load prevented an independent function-return trace.

The test devnode was removed successfully. The guest was shut down so the
logs could be copied from its checkpoint disk with a read-only mount.
The disk was dismounted afterwards.

Evidence: captured-prepare.log, captured-probe.log lines 31–62,
captured-setupapi.dev.log line 563, and kd-console-smoke.log.

## AMD64 v0.3 and post-AddDevice tracing

The next AMD64 build populated the required WDDM registration callbacks.
`kd-retry-smoke.log` recorded DriverEntry, AddDevice and RemoveDevice, all
returning zero. The synthetic ROOT device reported PnP problem 31
(`CM_PROB_FAILED_ADD`) with `0xC00000BB` (`STATUS_NOT_SUPPORTED`).
There was no miniport StartDevice event.

The new trace uses the guest's dxgkrnl.sys and its matching Microsoft PDB.
At `DpiAddDevice+0x2368`, it captures EAX and the internal branch marker
at module RVA `0x1524b0`. It also traces entry to `DpiDxgkDdiStartDevice`.
Boot-time observations verified both breakpoints on existing guest devices.
The AMD64 v0.3 fixture is staged for one comparison using ROOT and SWD
enumeration. It checks the v0.3 SYS hash in the guest driver store, collects
PnP status, and removes each test device before proceeding.

The matrix requires an elevated launch in the guest. Evidence after launch
goes to `kd-pnp-trace.log` and the guest's `C:\ElishGuestRetry\pnp-matrix.log`.

The ROOT and SWD runs both selected v0.3 and returned PnP Code 31 with
`0xC00000BB`. Both test devnodes were removed. Both KD sequences recorded
DriverEntry, AddDevice and RemoveDevice at zero, then the enclosing
`dxgkrnl!DpiAddDevice` returned `0xC00000BB`. The global value read at
return was `0x594`. It is written by multiple dxgkrnl functions and does
not uniquely identify the rejection branch. The follow-up trace samples
earlier control points before cleanup in `kd-pnp-detail.log`. The
guest's matrix transcript is saved as `captured-retry-pnp-matrix.log`.

The detailed rerun captured `ESI=0xC00000BB` and marker `0x733` before
cleanup, then the rollback call to DpiDxgkDdiRemoveDevice from
`DpiAddDevice+0x21b8`. On the exact guest build, RVA `0x223c39`
queries the device identifier. The path at RVA `0x223db7` compares it
with the software adapter ID table. The test ID has no match in that
path. The device identifier field remains zero, so `DpiAddDevice`
assigns STATUS_NOT_SUPPORTED at RVA `0x223e63` and writes the `0x733`
marker at RVA `0x223e7c`. This happens before StartDevice.

The documented Hyper-V device host was evaluated for attaching a separate
virtual PCI test adapter. Elevated `HcsOpenComputeSystem` succeeded for
the existing test VM. `HdvInitializeDeviceHost` returned
`0x80070005` with an MTA caller. No emulated device was added.
The miniport package and physical device were untouched during diagnosis.
