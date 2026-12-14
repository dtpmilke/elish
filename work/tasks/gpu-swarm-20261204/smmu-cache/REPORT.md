# SMMUv2, CPU<->GPU Cache Coherency, LLCC System Cache, and Kernel MmCached Audit

## Независимая сверка 4 декабря

Команда `python work/tasks/gpu-swarm-20261204/smmu-cache/verify_cache.py` декодирует исходные PE по RVA и проверяет SHA-256 перед чтением. Для сравнения инструкции HUPCF используется сохранённый `work/pulled_gpu/qcsmmu8250.xblfix.signed.sys` с SHA-256 `B5788A9514580E0DCFCB97A1DCDDCD9B3140FAD21D098667D6093D4CC3E55E7C`. Кандидат HUPCF имеет SHA-256 `7F5D34E8259DDB5CB0A2953603BA96F46A777F1B15C4979232850CABBB6AB8D6`. Это локальные образы. Загруженная 4 декабря версия `qcsmmu` этим сравнением не установлена.

1. **Параметры System Cache.** `0x2619e4` передаёт имя движка, `0x2619f4` вызывает общий reader для `EnableSystemCache`. `0x2ac870` передаёт пустую секцию, `0x2ac87c` вызывает reader для `EnableSysCacheForGpuhtw`, и при отсутствии успешного чтения путь `0x2ac884 → 0x2ac8a0` сохраняет сброшенный bit 10. Единственное упоминание GPUHTW в сохранённом `dsdt_live.dsl:89278` находится внутри `GRAPHICS`. Снимок [от 4 декабря](../../gpu-nfsu-plan-20261125/system-cache-readback-20261204.log#L9) подтверждает два значения `1` в `GRAPHICS`. Состояние корневого DWORD на момент трасс открыто. `0x2634d4–0x26352c` допускает установку флагов выделения `0x80/0x100` при включении `EnableSystemCache` у `GRAPHICS` **или** `MDPBLT`. Контроль `GRAPHICS=0` проверяет вклад одной настройки, поэтому состояние `MDPBLT` нужно записать отдельно.
2. **SMMU и ACPI.** Во всех трёх полных узлах `MMU0`, `MMU1`, `GPU0` сохранённого DSL `_CCA` отсутствует. В том же DSL `GPU0.REGR` содержит отдельный `SupportsCacheCoherency=1` (`89238–89239`). Это разные поля. `PAGETABLEUSAGE` для двух графических таблиц содержит `0x03030000`, а две записи `PAGETABLES` различаются. Из этих пакетов нельзя вывести фактические атрибуты действующих CPU mappings и SMMU walk. `qcsmmu` имеет отдельный `EnablePtCaching` для глобального пула и отдельный выбор по биту 0 запроса для пула контекста. В [снимке 6 ноября](../../../runs/audit-20261106/svc-params.txt#L312) `qcsmmu\Parameters\EnablePtCaching=1`, так что предположение о глобальном пуле с `0` к этому снимку неприменимо. Значение 4 декабря не снято. В ветке конфигурации `VA64` видно обнуление полей `IRGN`/`ORGN` и запись числового `01` в `SH0`/`SH1` (`0x01783c–0x017850`). Фактическая конфигурация работающего контекста и смысл этих битов для конкретного режима устройства требуют отдельного подтверждения. Условный вызов `KeFlushIoBuffers` в `0x013ab0` получает `ReadOperation=1`, `DmaOperation=1`.
3. **Пять путей.** В PE проверены аргументы кэша `1` у двух пар выделение/маппинг (`0x287a48/0x287ac0`, `0x291f8c/0x292004`), paging-маппинга (`0x2a4884`) и двух RenderKm (`0x2da0f8`, `0x2da450`). Потребители первого 2 МиБ буфера включают код дампа, второго — внутреннее логирование. Доказательств, что эти два буфера содержат зависшие пакеты либо затронутые UI-поверхности, нет. Две ветки RenderKm используют `[MDL+0x18]` при `MdlFlags & 5`, минуя новый аргумент. Сами байты `MmCached` и вид полос не идентифицируют PFN, реальные атрибуты алиасов или место возникновения артефакта.

Повторная сверка подписанного `p2j` исправляет прежний вывод о корневом ключе. Оба вызова через `[H+0x198]` идут в `0x26c770`, который получает имя движка из дескриптора `GRAPHICS` и добавляет его к пустому аргументу секции. Правильные пути — `GRAPHICS\EnableSysCacheForGpuhtw` и `GRAPHICS\FlushTLBOnEverySubmit`. Старый `system-cache-ab-20261204.ps1:20–21` пишет в нужную секцию. Одновременное изменение двух DWORD не позволяет оценить вклад каждого. [Проверенные вызовы, байты и потребители](../../gpu-stabilize-followup-20261204/arm64/FLUSH-TLB-P2J.md)

**Scope & Primary Sources Analyzed (Read-Only):**
- `c:\elish-pc\work\dev\p2j\qcdxkm8250-s4a-p2j.unsigned.sys` (SHA-256 `b6ed5d8c98aeaa13d4f2d28ce4ae9ca76e04c0dc919521dbf90b757497479f93`)
- `c:\elish-pc\data\share\gpu\qcsmmu8250.xblfix.unsigned.sys` (stock) & `c:\elish-pc\work\dev\smmu-hupcf\qcsmmu8250-hupcf.unsigned.sys` (patched via `release/display/patch_qcsmmu_hupcf.py` / `work/dev/smmu-hupcf/build_smmu_hupcf.py`)
- `c:\elish-pc\dsdt_live.dsl` (lines 67289–68060 `MMU0`/`MMU1`/`GPU0`/`ENGS`, lines 68564–68615 `PAGETABLES`)
- GPT candidates: `c:\elish-pc\work\dev\p2k\build_p2k_renderkm.py` and `c:\elish-pc\work\tasks\gpu-nfsu-plan-20261125\system-cache-ab-20261204.ps1`

---

## Executive Summary

1. **Q1 (`qcsmmu8250.sys` & `dsdt_live.dsl`):**
   - `MMU0`, `MMU1`, and `GPU0` in `dsdt_live.dsl` lack `_CCA`. The separate Qualcomm `SupportsCacheCoherency` setting is `1` in saved `GPU0.REGR`.
   - `PAGETABLEUSAGE` has `0x03030000` for `GraphicsPerProcessPT` and `GraphicsGlobalPT`. The per-PT allocator selects `MmNonCached` when bit 0 of the request field is clear. The global allocator reads `EnablePtCaching` independently. The checked PT array and MDL allocations in `0x014d10` and `0x0255c0` pass `MmNonCached (0)`.
   - `0x013838` includes a `KeFlushIoBuffers` call (`ReadOperation=1, DmaOperation=1`) gated by `[pt_obj+0x38] & 1`. The examined `VA64` TCR path clears the `IRGN`/`ORGN` fields. The live configuration is open.
   - **HUPCF instruction:** At RVA `0x00A784` (file `0x009B84`), `qcsmmu8250-hupcf.sys` changes `SCTLR.HUPCF` from `0` (`08791712`) to `1` (`08011832`). A translation fault followed by continued traffic is a hypothesis that requires separate hardware evidence.

2. **Q2 (`qcdxkm8250` Registry Reader & `system-cache-ab-20261204.ps1`):**
   - `0x26e3d0` calls `0x270058(..., w5=3)`, which checks **`HKLM\SOFTWARE\QCOM\Drivers\DxKMD`** (`[ctx+0x18]`, pre-enumerated at startup) **FIRST**, and falls back to **ACPI DSDT `"REGR"`** (`[ctx+0x10]`) only if absent. **The PnP key `{4d36e968...}\0002` (`w3=1` in `0x286088`) does NOT override `0x26e3d0`.**
   - **Critical correction on offsets & keys:**
     - `[Adapter + 0x1290]` is **Engine 1 (`GRAPHICS`) `EnableSystemCache`** (`0x628 + 1*0x6a8 + 0x5c0 = 0x1290`), read from `HKLM\SOFTWARE\QCOM\Drivers\DxKMD\GRAPHICS\EnableSystemCache` (`0x2619f4`).
     - `[Adapter + 0x1938]` is **Engine 2 (`MDPBLT`) `EnableSystemCache`** (`0x628 + 2*0x6a8 + 0x5c0 = 0x1938`), **NOT** `EnableSysCacheForGpuhtw`.
     - **`EnableSysCacheForGpuhtw`** (`0x2ac87c`) and **`FlushTLBOnEverySubmit`** (`0x2af19c`) pass an empty section argument to the `0x26c770` wrapper, which adds the `GRAPHICS` prefix before calling the reader. They control **bits 10 and 8** of **`[GraphicsDev + 0x7c]`**.
     - **`GmemSize`** (`0x2aef30`) is read from the **DSDT `ENGS -> GRAPHICS -> PROPERTIES` array** (`0x00100000` in `dsdt_live.dsl` line 67828), stored into `[GraphicsDev + 0x1154]`.
   - **`system-cache-ab-20261204.ps1`** writes both DWORDs in `GRAPHICS`. `EnableSystemCache` affects the allocation setting and `EnableSysCacheForGpuhtw` controls bit 10.

3. **Q3 (All 5 `MmCached (1)` Kernel MDL Sites & `p2k-renderkm`):**
   - `0x287a3c`/`0x287ab0` (`[Adapter+0x4728]`, 2 MB pool): **Crashdump/telemetry scratch buffer**, copied into debug dump output (`0x015b28`, `0x009770`).
   - `0x291f7c`/`0x291ff4` (`[0x1c6b70+0x88]`): **CPU-only trace/log ring buffer** (`0x0105d8..0x010870`).
   - `0x2a4894`: **Paging/transfer MDL mapping** (`0x2a46f0..0x2a49f0`).
   - `0x2da0ec` & `0x2da440` (`DxgkDdiRenderKm`): Both check **`MdlFlags & 5`** (`MDL_MAPPED_TO_SYSTEM_VA | MDL_SOURCE_IS_NONPAGED_POOL`) at `0x2da0c8..0x2da0d8` and `0x2da424..0x2da434`. Whenever `MdlFlags & 5 != 0`, execution jumps directly to `MDL.MappedSystemVa` (`[Mdl+0x18]`) and **completely skips `MmMapLockedPagesSpecifyCache` (`0x2da0ec`/`0x2da440`)**. Thus GPT's `p2k-renderkm` (`work/dev/p2k/build_p2k_renderkm.py`) is **bypassed** for pre-mapped/nonpaged-pool MDLs, and risks cache-attribute aliasing on ARM64 when reached.
   - `DXGK_ALLOCATIONINFO.Flags.Cached` (`0x4`) **is** still set in `0x263200..0x264100` (`0x263490` and `0x263620`), and `[Adapter+0x1290]` / `[Adapter+0x1938]` control LLCC SystemCache allocation flags `0x80`/`0x100` in `[alloc+0x124]` at `0x2634d4..0x26352c`.

---

## Detailed Findings: Question 1 (`qcsmmu8250.sys` & `dsdt_live.dsl`)

### 1.1 ACPI `_CCA` and DSDT Page Table Config (`dsdt_live.dsl`)
- `Device (MMU0)` (lines 67289–67371, `_HID "QCOM2509"`), `Device (MMU1)` (lines 67373–67400, `_HID "QCOM2509"`), and `Device (GPU0)` (lines 67416–89448, `_HID "QCOM253A"`) lack a local `_CCA` object. `GPU0.REGR` carries its own `SupportsCacheCoherency` property.
- `qcsmmu8250.sys` contains **no** `"CCA"`, `"_CCA"`, or `"ACPI"` string queries.
- `dsdt_live.dsl` `ENGS -> GRAPHICS -> MMUINFO -> PAGETABLEUSAGE` (lines 67766–67782):
  - `"GraphicsGlobalPT", Zero, 0x03030000` (flags bit 0 = `0`)
  - `"GraphicsPerProcessPT", Zero, 0x03030000` (flags bit 0 = `0`)
  - `"GraphicsSecurePT", One, 0x030A0000`
  - `"GraphicsGmuPT", 0x03, 0x03030008`
- `dsdt_live.dsl` `PAGETABLES` (lines 68564–68610):
  - `"GraphicsGlobalPT", One, Zero, One, One, 0x8000000000, 0x800000000`
  - `"GraphicsPerProcessPT", Zero, Zero, Zero, Zero, 0x400000, 0x7FFFC00000`
- In `qcdxkm8250` (`0x29b25c..0x29b340` -> `0x2aac10`), `GraphicsGlobalPT` and `GraphicsPerProcessPT` both pass `PAGETABLEUSAGE` `0x03030000` (bit 0 = `0`), whereas `0x2aa608..0x2aa628` explicitly writes `1` into `[GraphicsSecurePT + 0x38]`.

### 1.2 Page Table CPU Allocation & CacheType in `qcsmmu8250.sys`
- **Global driver PT pool (`0x0265e8`, called from `DriverEntry` at `0x00291c`):**
  - `0x026638..0x026674`: Queries registry value `'EnablePtCaching'` (`0x040ab0`, UTF-16) via `0x025698` (WDF driver parameters key). Stores `1` (`MmCached`) if non-zero, else `0` (`MmNonCached`) into `[global+0x10]`.
  - `0x026708..0x026714`: Calls `0x0090e8(global+8, 0x4000, 8, [global+0x10])`.
- **Per-PT pool allocator (`0x02bd28`, called from SMMU interface vtable slot `0x033760`):**
  - `0x02c170..0x02c184`: Reads `[req + 0x38]`, calls `0x026e80` (`return (w0 & 1) ? 1 : 0`).
  - `0x02c1ac..0x02c1bc`: Passes `w3` (`CacheType`: `0 = MmNonCached`, `1 = MmCached`) to `0x013e38` -> `0x0090e8` (`0x014168`).
  - `0x00932c..0x009350`: `ldrb w4, [sp, #0x10]` -> calls `MmAllocateContiguousMemorySpecifyCache(..., CacheType=w4)` (`0x00934c`, IAT `0x0410b0`), and saves `CacheType` at `[pool + 0x120]` (`0x0094d4`).
  - `0x023ee0` (`0x023f08..0x023f30`): Allocates individual 4 KB page tables with `CacheType = [pool + 0x120]`.
- **L1/L2/L3 PT array allocations (`0x014d10` at `0x014f58`, `0x0151c0`, `0x015310`, `0x0155dc`, `0x0156d4`) and `0x0255c0` (`0x025608` `MmAllocatePagesForMdlEx`):**
  - All 6 sites hardcode `mov w4, #0` (`04008052`, **`MmNonCached`**).

### 1.3 CPU D-Cache Maintenance (`dc cvac` vs `KeFlushIoBuffers`)
- Scanning all executable sections (`.text`, `PAGE`, `INIT`) for `(word & 0xFFF80000) == 0xD5080000` finds **0** `dc`/`ic`/`sys` instructions in `qcsmmu8250.sys`.
- Instead, `0x013838..0x013b24` walks dirty 4 KB PT pages (`[page + 0x28] != 0`) and executes:
  - `0x013a5c`: `mov w1, #0x1000` (`01008252`) -> `IoAllocateMdl` (`0x013a68`)
  - `0x013a94`: `MmBuildMdlForNonPagedPool`
  - `0x013a9c..0x013ab0`: `mov w2, #1` (`22008052`, `DmaOperation=TRUE`), `mov w1, #1` (`21008052`, **`ReadOperation=TRUE`**), `KeFlushIoBuffers` (`0x013aac`)
  - `0x013ae0`: clears `[page+0x28] = 0`, `IoFreeMdl` (`0x013aec`).
- **Gating:** Callers `0x015e58`, `0x016430`, `0x016938`, `0x01a5f0` only invoke `bl 0x013838` (`0x0162b4..0x0162c8`, `0x01aa4c..0x01aa60`) if `[pt_obj + 0x38] & 1` (`0x02a5c0`) is `1`.
  - When `GraphicsPerProcessPT` / `GraphicsGlobalPT` have `MmNonCached (0)`, `KeFlushIoBuffers` is skipped (not needed for `MmNonCached` CPU writes).
  - If `EnablePtCaching=1` or `[req+0x38]&1=1` were enabled (`MmCached`), `KeFlushIoBuffers(..., ReadOperation=TRUE, DmaOperation=TRUE)` is invoked with `ReadOperation=TRUE` (device-to-memory semantics rather than `ReadOperation=FALSE` CPU-write-to-device) while `TCR` specifies Non-Cacheable PTWs.

### 1.4 SMMUv2 Context Bank Register Programming (`qcsmmu8250.sys`)
| Register | Helper / Caller RVAs | Exact Instructions & Programmed Fields |
|---|---|---|
| **CBAR** (`GR1+0x000`) | `0x012040` / `0x023484..0x0235ac` | `TYPE = 0b01` (`0x023494 mov w8,#1; bfi w9,w8,#0x10,#2`: Stage 1 + Stage 2 bypass), `MEMATTR = 0xA` (`0x0234a4 mov w8,#0xa; bfi w9,w8,#0xc,#4`), `BPSHCFG = 0b10` (`0x0234cc mov w8,#2; bfi w9,w8,#8,#2`), `VMID` bits 7:0 from `0x026c10`. |
| **CBA2R** (`GR1+0x800`) | `0x0120a8` / `0x023518..0x0235dc` | Calls `0x013348([0x47fc0])` (`[global+0x30]`): if `== 0`, clears bit 0 (`VA64=0`); if `== 1`, sets bit 0 (`0x02356c orr w8,w8,#1`, **`VA64=1`** AArch64 VMSA). Clears bit 1 (`MONC=0`, `0x023578 and w8,w8,#0xfffffffd`). |
| **TCR** (`CB+0x30`) | `0x012800` / `0x0177c4..0x017870`, `0x017a0c` | When `VA64=1`: `0x0177e8` (`A1=0`), `0x0177f4` (`EPD0=0`), `0x017800` (`EPD1=0`), `0x01780c..0x017830` clears `IRGN0/1` and `ORGN0/1`, `0x01783c..0x017850` writes the literal `01` to `SH0/1`, and `0x01785c` clears `TG0`. |
| **MAIR0** (`CB+0x38`) | `0x012920` / `0x021188..0x0211f4` | **`0x774447E4`** (Attr0=`0xE4`, Attr1=`0x47`, Attr2=`0x44` Normal NC, Attr3=`0x77`). |
| **MAIR1** (`CB+0x3c`) | `0x012980` / `0x0211f8..0x021260` | **`0xEFFFF44F`** (Attr4=`0x4F`, Attr5=`0xF4`, Attr6=`0xFF` Normal WB R/W Alloc, Attr7=`0xEF`). |
| **SCTLR** (`CB+0x00`) | `0x0124c8` / `0x00a5f8..0x00a838` | `M=1` (`0x00a810 orr w8,w8,#1`), `UWXN=0` (`0x00a804`), `WXN=0` (`0x00a7f8`), `AFFD=1` (`0x00a7ec orr w8,w8,#8`), `E=0` (`0x00a7e0`), `CFRE=1` (`0x00a7d4 orr w8,w8,#0x20`), `CFIE=1` (`0x00a7c8 orr w8,w8,#0x40`), `CFCFG` (`0x00a794..0x00a7bc`: `1` if `[global+0x24]==1` else `0`), **`HUPCF`**: stock at RVA `0x00a784` (file `0x009b84`) = `08791712` (`and w8,w8,#0xfffffeff`, `HUPCF=0`); patched = `08011832` (`orr w8,w8,#0x100`, **`HUPCF=1`**). |

**Evidence still needed for Q1:** Match the live SMMU build and `EnablePtCaching` to the affected run. Read the context-bank control, fault status and address, and correlate them with the packets in the ring. The static paths alone cannot determine whether a PTE or TLB entry was stale during a timeout.

---

## Detailed Findings: Question 2 (`qcdxkm8250` Registry Reader & `system-cache-ab-20261204.ps1`)

### 2.1 Registry Reader (`0x26e3d0`) & Key Precedence (`0x270058`)
- **`0x26e3d0` (file `0x1da3d0`):** Validates `x0..x3`, loads `x8 = [Adapter + 0x46e0]` (`0x26e3f0`), sets `w5 = 3` (`0x26e40c`), and tail-calls `0x270058(ctx, Adapter, SectionStr, ValueNameStr, OutPtr, 3)`.
- **Initialization (`0x293784` -> `0x26e470` -> `0x26e638`):**
  1. `0x26e654` -> `0x26ef98` -> `0x2760` (`"REGR"`): Evaluates ACPI DSDT `"REGR"` method into **`[ctx + 0x10]`** (`0x26f090`).
  2. `0x26e6ec` -> `0x26f778`: Enumerates **`\REGISTRY\MACHINE\Software\QCOM\Drivers\DxKMD`** (`0x3428b8`, ASCII) via `ZwOpenKey`/`ZwEnumerateKey`/`ZwEnumerateValueKey` (`0x26f9b8`) into an in-memory tree at **`[ctx + 0x18]`** (`0x26f8dc`).
- **Lookup Precedence in `0x270058` (`w5 = 3` -> bits 0 & 1 set):**
  1. `0x270098..0x2700ac`: Checks **`[ctx + 0x18]` (`HKLM\SOFTWARE\QCOM\Drivers\DxKMD`) FIRST** via `0x270240`.
  2. `0x2701b8`: `tbz w19, #0x1f, #0x270220` — if `[ctx + 0x18]` succeeded (`NTSTATUS >= 0`), **returns immediately**!
  3. `0x2701c8..0x2701e0`: Only if `[ctx + 0x18]` failed (`< 0`), falls back to **`[ctx + 0x10]`** (ACPI `"REGR"`).
  4. Only if `[ctx + 0x18]` is `NULL` (`0x2700a0 cbz x1, #0x2700b0`) does `0x270188` call `0x286088(..., w3=0)`, which *also* opens `\REGISTRY\MACHINE\Software\QCOM\Drivers\DxKMD` (`0x342b38`, UTF-16).
- **PnP Key `{4d36e968...}\0002`:** `0x286088` only uses `DXGK_DEVICE_INFO.DeviceRegistryPath` (`[0x458_struct + 0x248]`, stored via `DxgkCbGetDeviceInformation` at `0x29371c`) when called with `w3 == 1` (`0x286128`). **`0x26e3d0` / `0x270058` NEVER pass `w3=1` and NEVER read the PnP key.**

### 2.2 Exact Locations of Target Registry Keys
| Setting | String RVA | Reader RVA & Section Arg (`x1`) | Destination Field |
|---|---|---|---|
| `EnableSystemCache` | `0x342838` (ASCII) | `0x2619e4..0x2619fc` (`bl 0x26e3d0` at `0x2619f4`), `x1 = [x20]` (engine name, e.g. `"GRAPHICS"`) | `[x20 + 0x5c0]` = `[Adapter + 0xbe8 + idx*0x6a8]`. Engine 1 (`"GRAPHICS"` in `dsdt_live.dsl` line 67744) = **`[Adapter + 0x1290]`**; Engine 2 (`"MDPBLT"`) = **`[Adapter + 0x1938]`**. |
| `EnableSystemCache` (DISPLAY) | `0x342838` (ASCII) | `0x261c24..0x261c40` (`bl 0x26e3d0` at `0x261c34`), `x1 = [sp+0x70]` (`"DISPLAY"` from `0x262250`) | **`[Adapter + 0x3fc0]`** (`0x3b98 + 0x428`). |
| `EnableSystemCacheSplitBWVoting` | `0x34f3e8` (ASCII) | `0x2fc7bc..0x2fc814`, `x1 = 0x3426a0` (`""`, root `DxKMD`) | `[x20 + 0x7528]`. |
| `EnableSysCacheForGpuhtw` | `0x343950` (ASCII) | `0x2ac87c` → `0x26c770` → `0x26e3d0`, effective section `GRAPHICS`. | **Bit 10 (`0x400`) of `[GraphicsDev + 0x7c]`**. |
| `FlushTLBOnEverySubmit` | `0x343b30` (ASCII) | `0x2af19c` → `0x26c770` → `0x26e3d0`, effective section `GRAPHICS`. | **Bit 8 (`0x100`) of `[GraphicsDev + 0x7c]`**. |
| `GmemSize` | `0x343a70` (ASCII) | `0x2aef24..0x2aef50` (`bl 0x1312f0` `strncmp` on DSDT `ENGS->GRAPHICS->PROPERTIES` `[x21+0x238]`) | **`[GraphicsDev + 0x1154]`** (`0x00100000` from `dsdt_live.dsl` line 67828; not read from registry here). |

*(Note: `0x26fe50` tokenizes `SectionStr` on `'\\'`; when `SectionStr == ""` at `0x3426a0`, `0x26ff50` returns the root `DxKMD` node itself.)*

**Verdict on `system-cache-ab-20261204.ps1`:**
- Setting `HKLM\SOFTWARE\QCOM\Drivers\DxKMD\GRAPHICS\EnableSystemCache = 0` **DOES** take effect (`[Adapter+0x1290] = 0`, no PnP override).
- `HKLM\SOFTWARE\QCOM\Drivers\DxKMD\GRAPHICS\EnableSysCacheForGpuhtw` feeds the graphics device's bit 10 through the engine-specific wrapper.

---

## Detailed Findings: Question 3 (All 5 `MmCached (1)` Kernel MDL Sites & `DXGK_ALLOCATIONINFO.Cached`)

### 3.1 Complete Audit of the 5 `MmCached (1)` MDL Sites in `p2j`
1. **`0x287a3c` (`MmAllocatePagesForMdlEx`, `w4=1`) & `0x287ab0` (`MmMapLockedPagesSpecifyCache`, `w2=1`) -> `[Adapter + 0x4728]` (VA, 2 MB):**
   - `0x287a44..0x287a50`: `TotalBytes = 0x200000` (2 MB), `CacheType = 1` (`MmCached`), `Flags = 0x15`. MDL stored at `[Adapter + 0x4730]`; `0x287ab0..0x287ac8` maps as `KernelMode`, `CacheType = 1` (`MmCached`); `0x287af8..0x287b08` zeroes 2 MB and stores VA at `[Adapter + 0x4728]` and PA at `[Adapter + 0x4720]`; `0x287b4c` calls `0x088898`.
   - **Contents/Usage:** Used at `0x009770..0x009794` (`0x154d0`) and `0x015b28..0x015b44` (`memcpy` 2 MB into debug/crashdump buffer `[x26+8]`). **Crashdump/telemetry scratch buffer**, not GPU render/command memory.
2. **`0x291f7c` (`MmAllocatePagesForMdlEx`, `w4=1`) & `0x291ff4` (`MmMapLockedPagesSpecifyCache`, `w2=1`) -> `[0x1c6b70 + 0x88]` (VA):**
   - Allocates and maps an `MmCached` buffer in global `.data` struct `0x1c6b70` (MDL at `+0xc0`, VA at `+0x88`), zeroed at `0x292044..0x292050` and partitioned into sub-buffers at `+0x10, +0xa8, +0xe8, +0x58, +0xf0`.
   - **Contents/Usage:** All other XREFs to `0x1c6b70`/`0x1c6b80` are at `0x0105d8..0x010870` (internal WPP/debug log ring buffer). **CPU-only trace/log buffer.**
3. **`0x2a4894` (`MmMapLockedPagesSpecifyCache`, `w2=1` at `0x2a4884`):**
   - Inside paging/transfer helper (`0x2a4580..0x2a49e8`; checks struct size `0xd0` at `0x2a471c`, `0x40` at `0x2a4728`/`0x2a4734`, MDL `[x19+0x50]`), maps the transfer MDL into kernel VA as `MmCached (1)` (`0x2a4884 mov w2,#1`) and passes VA + `[x29+0x48]` to `0x2a49f0`.
4. **`0x2da0ec` (`MmMapLockedPagesSpecifyCache`, `w2=1` at `0x2da0f8`) — `DxgkDdiRenderKm` (path 1):**
   - `0x2da0c4`: `ldr x0, [x19, #0x10]` (`pMdl`)
   - `0x2da0c8`: `mov w9, #5` (`MDL_MAPPED_TO_SYSTEM_VA (0x1) | MDL_SOURCE_IS_NONPAGED_POOL (0x4)`)
   - `0x2da0cc`: `ldrsh w8, [x0, #0xa]` (`MDL.MdlFlags`)
   - `0x2da0d0`: `tst w8, w9` (`1f01096a`)
   - `0x2da0d8`: `b.eq #0x2da0e4` — **ONLY calls `MmMapLockedPagesSpecifyCache` if `(MdlFlags & 5) == 0`!**
   - `0x2da0dc..0x2da0e0`: Otherwise loads `MDL.MappedSystemVa` (`ldr x0, [x0, #0x18]`) and branches to `0x2da104`.
5. **`0x2da440` (`MmMapLockedPagesSpecifyCache`, `w2=1` at `0x2da450`) — `DxgkDdiRenderKm` (path 2):**
   - Identical gate at `0x2da420..0x2da438`: `mov w9, #5; ldrsh w8, [x0, #0xa]; tst w8, w9; b.eq #0x2da43c`, else `ldr x0, [x0, #0x18]; b #0x2da45c`.
   - **Verdict on GPT's `p2k-renderkm` (`work/dev/p2k/build_p2k_renderkm.py`):** Patching `0x2da0f8` and `0x2da450` from `22008052` (`mov w2, #1`) to `42008052` (`mov w2, #2`, `MmWriteCombined`) is **completely bypassed** whenever `MdlFlags & 5 != 0` (which holds for nonpaged-pool and already-system-mapped MDLs). Moreover, if `(MdlFlags & 5) == 0` for pages that already have a cached PFN/user mapping, forcing `MmWriteCombined` risks ARM64 cache-attribute aliasing.

*(All other `MmAllocatePagesForMdlEx` / `MmMapLockedPagesSpecifyCache` sites in `p2j` use `MmWriteCombined (2)` — `0x265bfc`, `0x268738`, `0x26c36c`, `0x29e180`, `0x29e280`, `0x29e2d0`, `0x2ab488`, `0x2ab984`, `0x2abb7c`, `0x2d7674`, `0x2f2024`, `0x3062ec`, `0x306468`, `0x308d58`, `0x30f13c`, `0x30f2b8`, `0x3110a0` — or `MmNonCached (0)` — `0x0036a8`, `0x29e484`, `0x29e4bc`.)*

### 3.2 `DXGK_ALLOCATIONINFO.Cached` & SystemCache Paths (`0x263200..0x264100`)
- **`DXGK_ALLOCATIONINFO.Flags.Cached` (bit 2 = `0x4`) remains active in `p2j`:**
  - `0x263484..0x263494`: If `[x21, #0x90] > 1`, sets `0x4` on `[x13, #4]`.
  - `0x26361c..0x263624`: If `[x20, #8]` bit 7 is set (`tbz w8, #7`), sets bit 2 (`0x4`) on `DXGK_ALLOCATIONINFO.Flags` (`[x22, #-0x18]`), unless cleared at `0x263634` (`[x20, #8]` bit 14) or `0x263694` (mask `[0x263b30] = 0x10010`).
- **LLCC SystemCache allocation flags (`0x2634d4..0x26352c`):**
  - Checks `ldr w10, [x23, #0x1290]` (`GRAPHICS\EnableSystemCache`) and `ldr w8, [x23, #0x1938]` (`MDPBLT\EnableSystemCache`); if enabled and allocation flags match, ORs `0x80` (`0x26351c`) or `0x100` (`0x263528`) into `[x20, #0x124]`.
