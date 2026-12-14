# VirtIO display-only QEMU test

Build the upstream AMD64 viogpudo kernel-mode display-only driver from
virtio-win commit 54e1cb60bc25eb17b166ec2d8d2d2f81518449a4. Keep local
build settings and the VM-specific INF in this directory. The INF binds
only the matching PCI revision and subsystem. The catalog is test-signed
inside the isolated x64 guest.

Use QEMU virtio-vga as the sole display output. The guest must report
the VioGpuDod service selected, DN_STARTED set, and problem code zero
before drawing a distinctive test frame. Capture the selected VirtIO
scanout via QMP and check its pixels against the pattern. No 3D commands
are part of this test. The A650 driver and physical tablet are outside
the scope of this build.
