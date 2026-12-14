# Qualcomm Adreno 650 D3D11 acceptance probe

Build with `build.cmd arm64` or `build.cmd x64` (MSVC and Windows SDK).
On the target, use the native ARM64 binary. Begin with
`triangle.exe --list`; choose the intended eligible adapter's current
high:low LUID using `triangle.exe --luid HHHHHHHH:LLLLLLLL`. A unique
exact name can be selected with `--adapter`; a LUID is preferable.

Only recognized exact Adreno 650 labels with a Qualcomm vendor ID and
no software/remote flag are eligible. Microsoft Basic Render and Basic
Display are explicitly excluded, including a primary fallback with a
clear software flag. See [Microsoft DXGI adapter enumeration](https://learn.microsoft.com/en-us/windows/win32/direct3ddxgi/d3d10-graphics-programming-guide-dxgi#new-info-about-enumerating-adapters-for-windows-8).
An unrecognized but potentially real descriptor fails closed; capture
the descriptor and corroborate the PnP identity instead of weakening
the check. The process never calls WARP or selects the default adapter.
The created D3D11 device's adapter must have the selected LUID, vendor,
device, subsystem and revision.

Two 64x64 draws verify opaque red at the center, and blue then green at
the corner. A nonblocking staging Map is retried for up to 1.5 seconds
per pass. For a whole-process deadline, use a bounded supervisor:
device creation, submission/Flush, and unexpected driver hangs are not
bounded by the Map loop. This test does not check panel, wake, game,
or engine telemetry; it is also not proof of the PnP driver identity.

Exit codes: 0 pass or successful list/help/self-test, 2 invalid usage,
3 rejected/unavailable/ambiguous adapter, 4 API failure, 5 pixel
mismatch, 6 staging timeout, 7 synthetic policy test failed.

Host evidence (REDACTED; tablet untouched):
- Both builds succeeded with MSVC and FXC; LLVM confirms PE machine
  ARM64 (0xAA64) / AMD64 (0x8664) and D3D11/DXGI imports.
- x64 --self-test: exit 0. Synthetic Basic Render and Basic Display
  names without any flag are rejected; software/remote flags,
  wrong model/vendor, wrong LUID/device identity are rejected.
- x64 --list: exit 0, two host NVIDIA entries and actual Microsoft
  Basic Render all ineligible.
- Actual host Basic Render by name: exit 3. Missing Basic Display or
  arbitrary unmatched LUID: exit 3. Malformed LUID: exit 2.
- ARM64 SHA256 8B5CBBB9847DE2A157C2B7EAD33B89DF1E6B5BED1125556081E2FEB5E47C6E8A
- x64 SHA256 EAB09569CE23E5EA93E559763B0C21627303403EA2224E10B6C6C3113CFBDE77

No Adreno descriptor, real GPU draw, or tablet execution was verified.
