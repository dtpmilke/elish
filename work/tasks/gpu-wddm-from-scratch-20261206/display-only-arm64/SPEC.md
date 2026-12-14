# A650 ARM64 display-only

Port the KMDOD registration and PnP lifetime from the proven VirtIO setup.
Keep the A650 hardware backend behind a display-specific open/close/present
contract. Native start validates the Dxgkrnl PDO then refuses to claim a
display until the platform handoff is established. The mock supplies a
single fixed child and captures 2D present callbacks. No 3D ring or VirtIO
transport belongs in the ARM64 image.

Build the unsigned ARM64 package in this slice. Compare its PE imports
against the DOD entry point and run the real DDI table in a host executable
with fake Dxgkrnl, allocation and display backend functions. Check start
failures, resource cleanup, repeated start, stop/restart and remove.
No install, certificate, KD, tablet, or boot operations.

## POST framebuffer slice

Use only the framebuffer descriptor returned by Dxgkrnl for this PDO.
The archived Elish UEFI/Linux values are reference evidence, not fallback
physical addresses. Validate the descriptor and map it write-combined.
Test the production open, full-size dirty-rectangle blit, overlap-safe
moves, failure handling and mapping teardown through the mock DDI table.
This slice is offline and leaves Windows integration and VidPN negotiation
open. Do not install, touch the tablet, or invoke live KD.

## Fixed-mode VidPN slice

Correlate the saved Windows devnodes and ACPI namespace with POST evidence.
Keep the synthetic package binding until a saved trace ties a valid POST
descriptor to a PDO. Add one identity path with a 1600 x 2560 32-bit
source and the firmware-owned target. Do not invent refresh timings.
Verify negotiation, failed commits, visibility and pixels through the
actual DDIs with mocked Dxgkrnl interfaces. No installation or tablet I/O.
