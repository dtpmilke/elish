# RB size in exact p1x — offline proof

**The normal allocation/init path programs a 64KiB ring consistently: descriptor word0=0x4000 DWORDs, emitted BUFSZ N=0x0d (13 decimal).** This excludes the proposed static “64KiB allocation but 4KiB hardware wrap” mismatch on that path. It does not exclude runtime descriptor corruption or rejected/overwritten MMIO.

Input: `work/dev/p1x/qcdxkm8250-s4a-p1x.unsigned.sys`, SHA256 `9a261773186e662603fb1478be184de0dee5418571c00edf02a55b2f9a6020ce`, asserted by reproducible `audit_rb_size_p1x.py`. All addresses below are RVAs. No device, KD, signing or patching performed.

## Allocation and exact header initialization

| RVA | Effective operation | Proof |
|---|---|---|
|2b5e9c|x20=0x12d0|Selects GPU backing descriptor in H|
|2b5eb0|x19=[H+88]|Backing allocation callback|
|2b5ec0..2b5ed0|x0=[H+80], x1=H+12d0, w2=10000, w3=c; BLR x19|Requests **0x10000 bytes**, alignment argument12|
|2b5ed4|CBZ w0,2b5ef8|Only successful backing allocation continues|
|2b5efc..2b5f04|x1=10, w0=200, BL9c20|Separate **16-byte CPU descriptor allocation**; not ring backing|
|2b5f08|STR x0,[H+12c8]|Stores returned descriptor pointer|
|2b5f0c|CBNZ x0,2b5f30|Only non-null descriptor continues|
|2b5f30|MOV w8,4000|Exact capacity value|
|2b5f38|STR w8,[x0]|Writes **descriptor word0=0x4000**; instruction bytes080000b9|

x0 remains the returned descriptor pointer between2b5f08 and2b5f38; no call intervenes. Capacity is not inferred from backing allocation alone: the explicit descriptor write proves it.

Producer code independently establishes units: at1a9a8 descriptor=[H+12c8],1a9b0 ring CPUVA=[H+12d8],1a9b4 index=descriptor+8,1a9b8 capacity=descriptor[0],1a9bc computes `ringCPUVA + index*4`. Wrap/free-space logic uses capacity minus index, then resets index at1aa3c. Reservation code1aa8c/1aab8 reads this same capacity and compares requested DWORD counts/index against capacity−3. Thus capacity0x4000 counts 4-byte words, giving0x10000 backing bytes. Descriptor fields+4/+8/+c carry moving indices/readbacks; inspected producer windows update those fields rather than capacity word0.

The executable reference scan identifies the allocation store, reads and teardown:2b6508 loads H12c8 for free and2b6518 clears pointer. It is not an alias-proof of every possible write; the conclusion is the actual successful initializer and its consumer, not an assertion that runtime memory corruption is impossible.

## BUFSZ arithmetic at the startup MMIO store

At2b40e8 x9=[H+12c8];2b40ec w10=[x9];2b40f0 w11=w10>>2. w12 was zeroed at2b40d8. The shift/increment loop2b40f8..2b4100 computes bit_length(w10>>2), then2b4128 masks w12&3f into CP_RB_CNTL.

```
word0                   = 0x4000 DWORDs
word0 >> 2              = 0x1000
bit_length(0x1000)       = 13 decimal = 0x0d
emitted CP_RB_CNTL[5:0]  = 0x0d
```

Pinned KGSL `adreno_a6xx.h:155–156` uses `ilog2(KGSL_RB_DWORDS >> 1)` for the same size field. For0x4000 DWORDs this is log2(0x2000)=13, exactly the Windows loop result. Inverting that convention gives4 * 2^(N+1)=65536 bytes. KGSL's own default backing is32KiB (`adreno_ringbuffer.h:17,23`), hence its default N differs; that is not an argument to copy its default size into Windows.

**H+12e8=9 is unrelated to capacity.**2b5e94..2b5eac computes `(((H+1078)&0x20)|4)>>2`, yielding1 or9. Its source is flags, and startup size calculation reads the separate pointer at12c8 and its word0. The HANG1 batch crossing DWORD boundary0x400 does not establish a hardware wrap at that boundary.

## Saved HANG1 and optional next capture

Saved `work/runs/hang1-20261118-H.bin`, SHA256 `894fe13cb88786b1f4ac98382bf64e40d1d55ffff5e2592629873fcd0ead036a`, contains:

- H12c8=ffffe58f31dba610 (CPU header pointer).
- H12e8=9 (flags derived above).

The H snapshot contains the pointer value, **not the pointed-to 16-byte header**. A future bounded capture may read exactly16 bytes at the current `[H+12c8]`, after checking non-null/mapping readability and before teardown. Expected first DWORD4000; remaining three DWORDs are indices/readback state. If header word0 differs, compare the actual emitted CP_RB_CNTL[5:0] at first init to bit_length(headerWord0>>2). A header match alone cannot prove hardware register acceptance. Do not reuse this historical VA across boots.

## Reproduce

`python C:/elish-pc/work/tasks/gmu-fwt1-20261117/native-wddm-review/audit_rb_size_p1x.py`

Existing dependencies: pefile and Capstone. Output retained in `rb-size-p1x-raw.txt`; only local binary/saved-capture reads. Bounded disassembly plus direct-displacement reference scan; embedded literals use skipdata and are not treated as proven control flow.
