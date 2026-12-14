# QCDX DXGK callback map

Offline reconstruction for the unchanged `qcdxkm8250` image.

## Evidence

`FUN_140133628` builds the `DRIVER_INITIALIZATION_DATA` array and passes it to
`FUN_140133fd0`. The version is `0xf003` at `local_5f0[0]`; the first callback
slots are:

```text
local_5e8 = FUN_1402932c0   // index 1: DxgkDdiAddDevice
local_5e0 = FUN_1402934b0   // index 2: DxgkDdiStartDevice
local_5d8 = FUN_140294c20   // index 3: DxgkDdiStopDevice
```

The WDDM 2.0 table puts `DxgkDdiSubmitCommandVirtual` at index 90. The same
array has `local_320 = FUN_14029fcb0`, and `0x320 - 0x5f0 = 0x2d0 = 90*8`,
so the live submit mapping is independently confirmed by the table layout.

Inside `FUN_1402934b0`, the initialization sequence calls:

```text
FUN_14029a680(param_1)
FUN_14029a488(param_1)
FUN_14029ba78(param_1)   // page-table creation/activation path
FUN_14029e6c8(param_1)
```

`FUN_14029b168`, called from `FUN_14029ba78`, stores `GraphicsGlobalPT` at
adapter `+0x4148` and `GraphicsPerProcessPT` at `+0x4150`.

## Next capture design

The only justified live target is the real StartDevice entry
`qcdxkm8250+0x2934b0`, followed by the nested PT call
`qcdxkm8250+0x29ba78`. The breakpoint must be installed after the module base
is known, or via a verified loader/StartDevice gate; deferred unresolved `bu`
forms are not evidence.

No driver, registry, boot partition, or `boot_b` change is authorized by this
map. The current normal-boot baseline remains the acceptance baseline.
