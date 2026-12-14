# Integrated GPU bootstrap (offline)

Unified library: ElishGpuBootstrap.arm64.lib, SHA-256
AAD8A5254C8921E8E05844B3C5471AE51C3F2E95A20EF6444DD70FF2F50F7C7C.
All five object members verified ARM64. Source lifecycle runs the native
DDR arbiter and RPMh transport, not the earlier isolated lease stand-ins.
The temporary boot vote is confirmed before allocating for DMA or starting
CM3; a late controller completion retains the power/clock/owner lease without
resubmission. Confirmed runtime vote is required before handing off bootstrap
bandwidth. A withdrawal restores the owners' dependent votes; stop quiesces
before touching shared demand. Integrated host model ran these paths.

Deployable: NO. Stock qcpep remains the only installed platform owner; its
ICB provider does not initialize correctly and its query interface does not
offer real owner takeover. A data-only port of that PEP is not justified:
direct decoding of its APSS group found 60 vendor masters, 89 vendor slaves;
50 labels have no exact equivalent in the captured elish graph. Display has
a separate voter. The library cannot snapshot vendor clients or obtain a
stock Active slot; does not replace or attach to Windows PEP and is not a
driver package. No image, registry, clock, firmware or driver changes on EL.
