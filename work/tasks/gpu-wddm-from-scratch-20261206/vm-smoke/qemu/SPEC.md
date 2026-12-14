# AMD64 WDDM StartDevice smoke in QEMU

The acceptance evidence is a KD line from the A6xx miniport that reports its
StartDevice return code. Boot the verified Windows 11 LTSC x64 ISO image into a
new guest disk. Use QEMU's standard display for the console and a separate
virtio-gpu-pci endpoint. Match that endpoint in a new AMD64-only INF and retain
the v0.3 SYS, including its fail-closed hardware identification path.

The guest is offline. A transient signing key and all test signing settings
are scoped to the guest. Use a separate serial KD pipe. All DISM and BCD
commands target the verified mount of the new guest disk. The physical tablet
and host boot settings are out of scope. Keep the original VM evidence.
