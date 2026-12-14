# CP execution position in exact p1x — RAM-first source audit

**A bounded RAM-only ring read-pointer observation is supported: DWORD at `[H+19e8]`, which on the current field1b60=0 path equals `[H+298]+18`. No current RAM copy of live IB1/IB2 base/remaining-size registers has been proved.** RPTR is ring fetch/progress evidence, not an exact executing PM4 instruction or nested-IB PC.

No target, KD, transport, driver, firmware or live-script changes. In particular, HANG5 live scripts were not modified. All RVAs/bytes below are from exact unsigned p1x SHA256 `9a261773186e662603fb1478be184de0dee5418571c00edf02a55b2f9a6020ce`.

## Exact RAM allocation and GPU programming

Memstore allocation in2ac658..2ac6ec:

-2ac688: w2=**0x60 (96) bytes**;2ac68c: descriptor pointerH+290;2ac690: allocator callbackH88. CPUVA is subsequently read fromH298 at2ac6c8.
-2ac6d8..2ac6ec zero six16-byte blocks, exactly the0x60-byte allocation. The whole allocation bound is now established from current bytes, beyond the earlier minimal12-byte fence proof.
-2acee4 checks CPUVA;2aceec..2acf04 calls freeH98 with the same descriptorH290. A surviving historical pointer does not establish allocation lifetime after teardown.

For field1b60=0, ring start2b40bc..2b40d0:

```
stack_gpu_rptr_address = qword(H+290) + 18
qword(H+19e8)         = qword(H+298) + 18
```

For nonzero1b60, the corresponding source fields areH2b0/H2b8 instead. Do not apply the H298 identity blindly to that branch.

At2b415c, `str w9,[core+2010]` programs the low32 bits of the GPU shadow address;2b4164 programs its high32 bits atcore+2014. KGSL `a6xx_reg.h:48–50` identifies word-register804/805 as CP_RB_RPTR_ADDR_LO/HI, and806 as CP_RB_RPTR. Byte conversion is index*4. Thus this pointer is a **programmed RPTR shadow target**, not an address guessed from the memstore layout.

Width is **one DWORD**: current CPU code consistently reads it with `ldr w9,[x8]` (1aa48,1aaa0,1aad0,1aaf8), not a qword load. Address alignment8 in this instance does not widen the field.

## Enable policy and update timing

Current RB_CNTL store2b4130 follows:

```
(old & 77ffe0c0) | (H1b60 != 0 ? 08000100 : 00000100) | N
```

The mask clears bit27. For observed field0, **NO_UPDATE bit27 is clear**. Exact policy/gates/formula and N=0d for4000DWORD capacity are proved separately in APRIV-P1X.md / RB-SIZE-P1X.md. The selected model5002b2 writes CP_APRIV_CNTL=6e at2b517c; RBRPWB bit3 is set. KGSL `adreno_a6xx.c:849–885` documents that privilege bit as applying to RPTR-shadow writes, and omits RB_CNTL bit27 when APRIV is present.

Primary numeric definition is retained in `cp-position-adreno-common.xml`: AXXX CP_RB_CNTL.NO_UPDATE=bit27, RPTR_WR_EN=bit31. Do **not** transplant the old generic bit31 meaning into an A650 missing-enable fix: p1x clears bit31 too, while pinned mainline Linuxv6.6 `a6xx_gpu.c:1394–1408` explicitly enables **hardware RPTR shadow on hw_apriv targets** by using its default RB_CNTL without NO_UPDATE, and configures RPTR_ADDR. That is the relevant A650 path. Its non-APRIV alternative sets NO_UPDATE and may use WHERE_AM_I; KGSL `adreno_ringbuffer.c:213–237` gives the same distinction.

Therefore the intended **hardware-driven update path is enabled** for the observed p1x tuple. Exact update cadence, write granularity in time, when a stalled/prefetching CP publishes a new shadow, and whether the latest write is visible to the CPU at a particular stop are **not proved**. BLKSZ is1 in p1x versus2 in KGSL; this does not justify inventing a per-op update guarantee. The shadow is not a timestamped execution log, and CPU stop does not freeze GPU DMA.

## What the driver does with shadow and ring header

CPU consumers1aa44..1aa4c and1aa9c..1ab24 read DWORD[H19e8], cache it to ring-header+4 and use it for ring space/wrap comparisons. The source confirms **DWORD ring-index units**: header+8 is multiplied by4 to compute `H12d8 + index*4` at1ab14..1ab24; it advances by requested DWORD count. Header+0 is4000DWORDs from initializer2b5f30..2b5f38, paired with the64KiB ring allocation.

Let `D=qword(H+12c8)`. D is a separately allocated **0x10 (16)-byte** software header (2b5efc x1=10;2b5f04 allocator;2b5f08 stores pointer). Its free path2b6508..2b6518 loadsH12c8, calls the pool-free import and nullsH12c8; do not reuse a pointer across that teardown. The H object itself is allocated as0x1c10 bytes at2aec4c..2aec58. Its fields are:

| Header offset | Width | Role and current-byte proof |
|---|---|---|
|+0|DWORD|ring capacity in DWORDs; initializer writes4000 at2b5f38; RB_CNTL size uses this at2b40ec |
|+4|DWORD|cached ring RPTR; refreshed from shadow1aaa0→1aaa4,1aad0→1aad4,1aaf8→1aafc. Also directly refreshed from hardware core+2018 in idle helper1d0e8→1d0ec. It can be stale at HANG |
|+8|DWORD|software allocation/write position;1ab1c formsCPUring+index*4 and1ab24 advances it. Kick1a958 loads this field,1a95c writes it toCP_RB_WPTR(core+201c), afterDMB SY1a94c. Ring wrap sets it to0 at1aa3c |
|+c|DWORD|last nonzero submission/completion tracking fence token, **not RPTR/WPTR**. Current submit1cad8 reloads original inputw1 fromsp24;1cc08..1cc10 writes it here after kick.1cc40..1cc4c compares it with memstore completed fence+8;1e258..1e26c uses it for completion bookkeeping |

Do not call header+8 an independently sampled hardware WPTR: it is software state that the kick writes to hardware, potentially sampled during a different stage. Header+4 is not the live CP shadow itself; prefer the direct shadow DWORD as the progress sample, retaining both values to expose staleness.

## Mapping a sampled RPTR to saved PM4

With capacity4000 and fresh validated ringCPUVAH12d8, an RPTR valueR in `[0,0x4000)` corresponds to ring byte offset **R*4**. Preserve rawR; out-of-range values are a failed interpretation, not permission to mask them into range. Match R against the **same capture's parsed PM4 packet boundaries**, allowing an interior position because fetch can have consumed a header/payload.

Record shadow, softwareRPTR/header+4, softwareWPTR/header+8, header fence, and active/completed memstore fences as distinct values. A pointer near a packet/IB call does not prove that command is executing or that all earlier work retired: SQE/ROQ prefetch and nested IB execution can move ring consumption ahead of the blocking operation. No exact IB instruction position can be inferred from ring shadow alone.

## Current saved HANG4 metadata and missing pointees

From the already saved HANG4 H object:

| Field | Saved value |
|---|---|
|H290 GPU memstore address|8000000000 |
|H298 CPU memstore pointer|ffffe40058153000 |
|H19e8 CPU RPTR-shadow pointer|ffffe40058153018 |
|H1b60|0 |
|H12c8 software header pointer|ffff98831c0a6d70 |
|H12d0 GPU ring address|8000008000 |
|H12d8 CPU ring pointer|ffffe4005815b000 |

The HANG4 source H capture contains these pointers, **not their pointed-to shadow/header values**. Its accepted HANG path uses latched start/completedGPR valuesc0d/c0c and did not save a16-byte ring-state header or memstore+18. No numeric HANG4 RPTR/headerRPTR/WPTR can honestly be supplied from that H file. The SMMU producer has a16-byte ring-state facility and12-byte fence memstore capture, but12bytes does not include offset18. Historical VAs must not be reused for HANG5/HANG6.

## Concrete future RAM-only capture bounds — not implemented

At the existing first HANG site, bind same BootId/module/PC=base+1b798 and x20=validatedH. Validate H signature/active state and that teardown has not occurred. Then independently require canonical/non-null/full-range-readable current pointers:

- exactly16bytes fromD=H12c8;
- direct shadow **4bytes** fromH19e8, with the current field0 equality `H19e8 == H298+18`;
- memstore may be read as a single **0x1c (28)-byte** prefix to include start+0, completed+8 and RPTR+18; all are within the proven0x60-byte allocation. Preserve the existing separate fence words and sample timestamps/epoch;
- same-epoch ring snapshot already has its64KiB source allocation proof.

For consistency, read shadow/fence progress again around the existing ring snapshot if the root chooses that future design; if they change, retain a moving-snapshot result rather than assigning a precise PC. CPU ordering and `$vvalid` prove neither device quiescence nor DMA cache visibility. Do not invoke any setter, force a GPU flush, kick, idle-wait helper or fallback physical/MMIO read to obtain these values. Non-readability skips the optional position observation.

## CP IB1/IB2 registers: provenance is separate from safe access

KGSL register indices928..92d correspond to byte offsets24a0..24b4 for IB1 baseLo/baseHi/rem and IB2 baseLo/baseHi/rem. A direct executable-offset scan of exact p1x found no direct loads at those displacements; a computed/table-driven path is not excluded. At1b798, loggerafb's arguments are start/completed fences and saved status bits, **not these IB registers**. No retained current-stop host snapshot of them was identified in this bounded audit. Preemption/save buffers or generic crashdump tables cannot be labelled live IB state without proving their producer, format and last-update epoch.

The driver's borrowed core mapping is nevertheless identifiable without guessing raw addresses:

- Resource binder2ac430..2ac44c copiesCD0bytes intoH+310. Records use stride38, name at+20, CPUVA+8, lengthDWORD+10, physical base+18.
-2ac48c compares name literal3438e8=`GFX_REGS`;2ac49c stores recordCPUVA toH0 and2ac4a4 stores physical base toH8.2ac4b8 registers mapping metadata through17d40. H retains borrowed resource pointers; this bounded audit does not reconstruct provider MmMapIoSpace ownership/unmap lifetime.
- Saved HANG4 record count7, GFX_REGS record0:CPUVAffffb48d467aa000, length40000, PA03d00000; these matchH0/H8. Thus all target offsets through24b7 fit the declared resource.

**A mapped pointer and in-resource bounds do not prove power/FAL/AHB safety at a CP hang.** Prior project runs include hangs from MMIO outside an established powered context. Existing elishgpu's separate gated read-only mappings/exception handler cannot transfer safety to a new debugger read, and no helper is loaded here. This report therefore does not recommend an unguarded H0+24a0 read. RAM shadow/header is the concrete available path; exact IB execution position remains without current RAM proof.

## Reproduce

`python C:/elish-pc/work/tasks/gmu-fwt1-20261117/native-wddm-review/audit_cp_position_p1x.py`

Reads exact p1x and saved HANG4 sources; outputs bounded disassembly, direct-offset scan, resource records and historical pointer metadata to `cp-position-p1x-raw.txt`. No live modules, transport imports or target actions. Companion source: retained cp-position-adreno-common.xml; existing pinned KGSL and Linuxv6.6 paths cited above.

Source pin: cp-position-adreno-common.xml SHA256 `acfebc5385817c9b41777298135dba06e16750c22af353c03f6cb625ee65b2d4`, [official NetBSD imported Mesa source](https://github.com/NetBSD/xsrc/blob/trunk/external/mit/MesaLib/dist/src/freedreno/registers/adreno/adreno_common.xml). The header's older AXXX bit31 label is retained as a limit, not transplanted into A650 behavior.
