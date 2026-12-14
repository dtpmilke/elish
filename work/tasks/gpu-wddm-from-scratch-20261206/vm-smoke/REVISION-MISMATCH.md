# WDDM registration, AMD64 lab revision 0.3

## Cause

The original lab installation failed at DriverEntry with 0xC0000059.
Its linked displib wrapper accepts 0x11007 at RVA 0x1B58. The guest
dxgkrnl.sys, SHA-256 BA5CF9C3F7141A6EE80BD60D7B46DAF66429B5F3731ABF8B6CC1FDC566C551B1,
contains DpiInitializeInternal at RVA 0x7D398, resolved using its public
PDB 3764F84FE23DCAE2C4844ECE0B9F575C age 1. WDDM 3.2 clears its 0x104E
version floor. The first absent callback in the original image was
DxgkDdiDispatchIoRequest at table offset 0x28. The null check at RVA
0x7D3E6 branches to the revision-mismatch return at 0x7D456.

The eight missing slots were dispatch I/O, ISR, DPC, child relations,
child status, device descriptor, power and reset. Revision 0.3 supplies
typed implementations for this registration phase. The adapter has
no hardware state to reset and claims no IRQ, child targets or render caps.
The version remains WDDM 3.2 and the hardware Start path stays closed.

## Test

validate-all.ps1 passed portable PnP tests, ARM64 and AMD64 builds and
package validation. The AMD64 image hash is
3B2E295590A2DC27567EF1CA8BDB3185417A8D862649A071C131F267C8811002.
Start-LabRetry.ps1 copies the new package into the same isolated VM after
establishing its private KD session. Guest-Install.ps1 -Retry signs its
catalog inside the guest, stages version 0.3, then creates and removes the
synthetic devnode. The linked miniport emits DriverEntry, AddDevice,
StartDevice and RemoveDevice status through KD without module offsets.

Runtime evidence is recorded in kd-retry-smoke.log.
