# Staged Adreno 650 power lifecycle (offline)
The native C code implements the sequencing and rollback, not a Windows
hardware transport. Separate entry points map to POWERED, SMMU and GMU:
  elish_power_begin: ownership -> CX -> clocks -> boot bus
  elish_power_map: bind and sync mapping with GMU reset held
  elish_power_start_cm3: start after mapping; firmware/profile is owned by transport
  elish_power_hold_gx_after_hfi: take a verified GX lease only after HFI, not by force
No dependency is released while a higher release is incomplete; after any
attempt at CM3, confirmed idle or reset+DMA quiescence precedes all releases.
Unresolved transitions retain the lease; retry resumes at the first
unreleased stage, not at the beginning. The stop path itself is idempotent.
Provider callback use is serialized; only synchronous success counts.
This module is not wired to the live WDDM driver. Integration needs a real
Windows owner for CX, clocks and bootstrap votes, verified SMMU transport,
and a separate nonmutating GX lease check for the engine's repeated reads.
No direct resource writes were added because PEP ownership and clock
arbitration remain unverified; neither a second global PEP nor a forced
GX regulator is used. Adreno still not demonstrated on hardware.

Run build.ps1. ARM64 COFF -Wall -Wextra -Werror; SHA-256
EF1F5775C4214C3460AC96394C4A9929342D09955597A43BCFB91AFECFFD3F31.
The x64 test passed seven partial acquisitions, seven rollback failures
and retries, out-of-order startup, quiesce failure, and duplicate prevention.
Tablet remained in Android. No installation, firmware/driver edits or reboot.
