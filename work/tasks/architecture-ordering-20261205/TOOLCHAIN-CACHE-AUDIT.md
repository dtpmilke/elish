# Generated toolchain cache migration

## Change

`work/dev/chg-ctl5/.toolchain` was an exact duplicate of
`work/dev/chg-ctl6/.toolchain`: 1098 files and 76,166,080 bytes with zero
relative-path or SHA-256 differences. The old active cache was moved to
`work/tasks/architecture-ordering-20261205/quarantine/chg-ctl5-toolchain` for
recovery, while the newer `chg-ctl6` cache remains in place.

This removes one active copy of generated WDK/SDK material without changing
driver source, build scripts, artifacts, or package contracts. The chg-ctl5
native build script checks for `ntoskrnl.lib` and recreates the selected cache
from the read-only `data/share/winsdk/*.nupkg` inputs when absent.

## Verification

`verify-toolchain-cache.ps1` checks the old active path is absent, the retained
and quarantined trees remain byte-equivalent, the source nupkgs and
reconstruction script exist, and the reconstruction guard is still present. It
also requires the retained `d3dkmddi.h` to have SHA-1
`9c673e480062385ac9f287a2563f9a1ccfde738f`, the quarantine copy to have the
same SHA-1, and the expected structural markers to remain present. The `p1u`
caller now uses only `chg-ctl6/.toolchain` and asserts this exact header SHA
before running its existing structural layout checks.

The migration is recorded separately as `migrationState=migrated-recoverable`;
`buildExecutionState=not-executed` and `deviceExecutionState=not-executed` remain
honest because no build, signing, deployment, KD, or device action was
executed. The quarantine copy is recoverable if a later review finds a
historical dependency.
