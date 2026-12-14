# ACPI GPU0 display-only ARM64

Build a separate unsigned ARM64 package for the exact saved QCDX GPU0
hardware ID ending in REV_0D1E. Keep the synthetic ROOT package and the
AMD64 fixtures separate. Enable POST handoff diagnostics for this build.
Verify staged INF matching against the saved hardware ID and negative
fixtures, then test the genuine framebuffer and VidPN DDIs with fake
Dxgkrnl and memory mapping. No registration on the host or tablet,
signing, live KD, or boot operations.
