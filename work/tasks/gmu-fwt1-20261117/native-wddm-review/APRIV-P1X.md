# APRIV policy in exact p1x — bounded offline audit, 2026-11-18

**Verdict: startup APRIV policy is correct for the observed model/field tuple; first-init hardware acceptance remains unresolved. No demonstrated APRIV/bit27 mismatch justifies a patch.** Exact p1x writes CP_APRIV_CNTL=0x6e on model 0x5002b2 and clears CP_RB_CNTL bit27 when ctx+0x1b60=0. These are the selected Android A650v3 profile's APRIV choices. This does not certify all protection, preemption or MMU programming.

## Identity and scope

- Exact unsigned input: `C:/elish-pc/work/dev/p1x/qcdxkm8250-s4a-p1x.unsigned.sys`, SHA256 `9a261773186e662603fb1478be184de0dee5418571c00edf02a55b2f9a6020ce` (asserted by script).
- A640 donor artifact: `C:/elish-pc/work/tasks/display-scout-20261114/prior-art/raw/nabu-qcdxkm8150.sys`, SHA256 `443fa8f33acbcd187102817935a9a9639dc45acd0bf694a0cff9ced701eae34d`. This is a static artifact comparison; no fresh A640 runtime was measured here.
- Pinned Android KGSL: `data/share/drv/linux-ref/xiaomi-elish-r-oss`, commit `52a2f180865f8368828985d6384130acd093fa93`. Revision selection and source hashes are in `ANDROID-640-VS-650.md/json`: actual Android model Adreno650v3 / archival chipid06050002 selects **a650v2 ANY** with APRIV. Windows family0x71/model0x5002b2 are software selectors, not a fresh silicon ID.
- Read-only saved captures and PE bytes only. No device/KD/signing/build/driver changes. Earlier p1x stage history is not substituted for proof of the current bytes.

## Address numbering and stores

KGSL `a6xx_reg.h:47,61` uses **word** register numbers: CP_RB_CNTL=0x802 => byte0x2008; CP_APRIV_CNTL=0x844 => byte0x2110. p1x uses `[ctx]` as its core register base in both routines, then byte displacements0x2008/0x2110. The project resource table `work/dev/pep-gpu0-12comp/SSDT_pep12b.asl:40` declares GFX_REGS physical0x03d00000: intended physical registers are0x03d02008/0x03d02110. This is not a GMU CSR numbering conversion. Actual runtime mapping identity still belongs in the discriminator below.

All addresses below are **RVAs**, not raw file offsets. Runtime instruction address is module base+RVA.

| Item | Exact p1x evidence | Meaning |
|---|---|---|
| APRIV model gate | 2b5114 loads ctx+1138; literal2b5508=5002b2; compare2b5154 and B.NE2b5168 | Other models bypass this APRIV write; selected model takes it |
| APRIV value/store | 2b5170 MOV w11,6e; 2b517c `str w11,[x10,#2110]`; x10 loaded from `[x21]` | Exact emitted word **0x6e**, bytes `4b1121b9` at store |
| Ring initialization | Direct BL2b5444 =>2b4040, after APRIV path; x0=x21 context | APRIV programming precedes this ring init on the successful path |
| Ring requirement | 2b4068 loads ctx+12c8; 2b406c checks nonzero | Null ring descriptor returns through error path, no normal ring store |
| RB value | 2b40dc reads core+2008; 2b4104 reads ctx+1b60; literals2b45f8=08000100,2b45fc=77ffe0c0 | Bit27 is selected by the field; not inherited from old register |
| RB store | 2b4130 `str w10,[x9,#2008]`, bytes `2a0920b9`; x9=`[ctx]` | Formula below; full word needs runtime old value and descriptor |

For a reached RB store:

```
new_RB_CNTL = (old_RB_CNTL & 0x77ffe0c0)
            | (ctx_u32[0x1b60] != 0 ? 0x08000100 : 0x00000100)
            | (N & 0x3f)
N = bit_length(descriptor_u32[0] >> 2)
```

The loop at2b40f0..2b4100 derives N; its source units are not assumed here. Mask0x77ffe0c0 clears bit27, so **new bit27 iff field1b60 is nonzero**. No complete RB word is claimed from static code alone. Bits8..12 (BLKSZ) are1 here; KGSL uses2. That separate difference is real but this audit does not establish it as a fault.

Direct callers of common init2b4be0: BL2b6120 (`x0=x21,w1=1`, following successful2b77d0) and BL2b6ab0 (`x0=x19,w1=(input1!=0 || input2!=0)`). Earlier validation/power setup can fail and return before stores; static code proves the successful model path, not that every invocation reaches the MMIO writes.

## Why family0x71 does not mean bit27=1

In p1x setup2b55d8 onward, w24=1 at2b55fc. The sole executable direct-displacement store to ctx+1b60 is2b5bf4. **The family0x71 branch bypasses that store**:

- 2b5644..2b5690 selects literal2b5c48=65a001 when initial model classification requires family fallback.
- 2b58a4..2b58dc selects this classification; 2b58e4 writes model literal2b5c58=5002b2 to ctx+1138.
- 2b598c branches directly to2b5bf8, skipping2b5bf4. It preserves the prior1b60 value; it does not explicitly zero it.
- Other family paths reach2b5bf4 and write1. An arbitrary computed-address write or earlier initialization is not ruled out by a direct-displacement reference scan.

Saved H objects all contain model5002b2/family71/field1b60=0: early1-post, fwt3c, fwt4a, fwt4b-post, and newly available **hang1-20261118-H.bin** (SHA256 `894fe13cb88786b1f4ac98382bf64e40d1d55ffff5e2592629873fcd0ead036a`). Other capture hashes are recorded in raw output. These are captured object fields, not proof that H was exactly x21 at the first startup store or that the field never changed earlier.

## Android and A640 donor comparison

KGSL `adreno_a6xx.c:853–885` defines APRIV default bits6|5|3|2|1=0x6e and writes it when ADRENO_APRIV is set. `:2412–2413` adds RB bit27 only **without** APRIV. Our A650v3 selected profile has APRIV; Android A640 profile lacks it. Thus Android expects A650 `(APRIV=6e, RB.bit27=0)` and A640 `RB.bit27=1` with no feature-gated APRIV write. KGSL default RB BLKSZ comes from `adreno_a6xx.h:155–156`.

The working-A640 donor binary is more informative than a universal A640 assumption: **it already contains this model-gated APRIV policy**. Donor APRIV store2b500c writes6e, gate literal2b5398=5002b2. Its RB store2b3fc0 uses literals2b4488=08000100 and2b448c=77ffe0c0. Current p1x and donor code are byte-identical for:

- p1x2b40d4..2b4133 versus donor2b3f64..2b3fc3 (RB read/selection/store;0x60 bytes).
- p1x2b5114..2b517f versus donor2b4fa4..2b500f (model gate/APRIV store;0x6c bytes).

This proves the p1x policy did not disappear or get unconditionally inverted across the patch chain. It does **not** prove which model/field tuple the working A640 runtime used, nor that this Windows private model number means A650. Android and Windows can expose different policy abstractions.

The full executable scan also finds stores with displacement2110 at p1x c779c/c7a80 (donor c786c/c7b50). Their bases are `global + x11/x12`, with values read from corresponding20f4, not the `[GPUctx]` base established for the startup code. They are retained in raw evidence; a matching displacement alone does not identify them as CP_APRIV_CNTL or establish startup reachability. The bounded startup proof does not claim a global absence of later overwrites.

## One concrete discriminator

**One first-init policy tuple capture immediately after the first RB store, RVA2b4134**, before recovery changes state:

```
ctx = x21; core = x9; emitted_RB = w10
check [ctx] == core
check dword(ctx+1138)==5002b2 and dword(ctx+1198)==71
capture dword(ctx+1b60), emitted_RB & 08000000,
        dword(core+2110), dword(core+2008)
expected: field=0, emitted bit27=0, APRIV=6e, RB readback==emitted_RB
```

This is a proposed bounded observation, **not executed here**. It binds context identity, effective emitted value and actual register acceptance to the first init, avoiding post-reset/HFI state. If this tuple matches, the proposed APRIV-default/RB-bit27 mismatch is rejected for that startup. If field/emitted/readback differ, the result directly separates selector/state divergence from MMIO acceptance/overwrite. Saved HANG1 RAM alone settles field1b60 at the captured hang; it cannot retrospectively prove the first MMIO transaction.

## Reproduce

`python C:/elish-pc/work/tasks/gmu-fwt1-20261117/native-wddm-review/audit_apriv_p1x.py`

Requires existing pefile/Capstone. Reads only exact binaries and saved RAM; stdout is retained as `apriv-p1x-raw.txt`. PE executable scans use Capstone skipdata so embedded literal/data words do not truncate section coverage; linear decoded bytes are not treated as a control-flow graph. Formula and gate conclusions above are from the explicitly followed instruction/data paths, not immediate-string counts.
