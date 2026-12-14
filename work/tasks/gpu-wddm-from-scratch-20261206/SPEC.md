# GPU WDDM from scratch — A6xx backend

## Elish SMMU ownership and CM3 lifecycle

The QCOM2509 class registry recovered from the tablet SYSTEM hive agrees with
the vendor INF and Elish device tree. Graphics uses CB0, GMU user uses SID 4
and CB2, and GMU firmware uses SID 5 and CB3. Elish KGSL maps ICACHE, the dummy
page, HFI and the boot log in the kernel context. GPU ring and fence addresses
belong to the graphics domain and cannot satisfy the GMU boot mapping.

The Windows GMU boot operation requires the platform provider to report the
granted kernel SID and context bank. It rejects the GPU or GMU user domain
before changing registers, asserts CM3 reset, maps and synchronizes the four
boot regions, writes firmware and HFI metadata, then releases reset. Stop
checks reset before freeing DMA mappings. A failed cleanup retains ownership
for retry. ARM64 compilation and the x64 mock exercise these paths.

The recorded Windows ACPI enumeration for E95616D9 exposes no IORT. Both
installed Qualcomm binaries expose private interface GUID
`fbf4f730-5d06-4b12-a3e3-83bd94ed1a45`; the GUID alone identifies neither a
granted CB nor the correct provider. The archived Qualcomm SMMU path can also
return success without issuing a TLB invalidation when the domain handle or
its power vote is missing. Native acquisition must confirm actual CB3
ownership, the powered state and synchronized IOVA mappings before feeding
the new boot operation. The current native port remains gated at acquisition;
no direct context-bank writes, tablet deployment or stock driver changes.

The new driver's `smmu-provider-discovery` stage enumerates enabled links for
`9833c712-3292-4ffb-b0f4-2bd20e1f7f66`, opens their stacks and accepts exactly
one matching QCOM2509 hardware ID. The saved tablet registration is recorded in
`render-only-arm64/qcpep-icb-ab/smmu-device-class-snapshot.log`. This stage
releases every object before returning and acquires no domain or power vote.

QCDX opens a target and queries the separate private interface GUID above.
Both installed providers carry v1 (size `0x198`). At QCDX RVA `0x266580`, v1
slot `+0x50` takes IOVA base, interval length and flags and returns an opaque
allocation. Slot `+0x58` frees that allocation. The qcsmmu implementation
confirms those arguments and has no context-bank selector in this call.
### Qualcomm v1 GMU bind

The saved CTXI entries for both QCOM2509 instances are `(03,00,04)`,
`(03,01,10)`, `(03,02,04)`, `(03,03,04)`. The qcsmmu CTXI parser writes the
first byte into the field compared by slot `+0x30`. The selector is therefore
`3` (GFX). Each returned record contains the actual CB index, an opaque
provider-owned context pointer and its ownership flags. Select CB3 with HLOS
flags `0x04`; verify SID 5 through the independent S2CB mapping. The three HLOS
GFX records make selection by ownership flags alone ambiguous.

QCDX RVA `0x266ae0` passes the domain from `+0x50`, the selected context
pointer from `+0x30`, and a one-bit mode to v1 slot `+0xa0`. qcsmmu RVA
`0x33760` forwards to `0x2bd28`. The provider verifies compatible ownership
flags and returns a separate attachment handle. QCDX RVA `0x2670d0` releases
that handle with `+0xa8` before domain destruction. QCDX and qcsmmu also agree
on `+0x120` for mapping an MDL at a fixed IOVA and `+0x128` for unmapping it.
`+0x188` flushes by domain and needs a populated attachment list and live power
vote to issue context-bank invalidations. Slot `+0x28` takes the provider
context and an enable byte. qcsmmu changes its power vote count under a mutex.
That vote is separate from GPU CX/RPMh and GMU clock ownership.
In the qcsmmu direct-register path at RVA `0x1aba8`, TLB sync polls the busy
bit while holding the SMMU lock and has no deadline. The engine's HFI timeout
cannot bound that call. The no-power path can also return success without
touching the registers. Validate power and the selected sync backend before
using this operation during live bring-up.

### GraphicsGmuPT construction and hardware activation

The archived Elish GPU0 `PAGETABLEUSAGE` entry is `GraphicsGmuPT`, context
index `3`, packed configuration `0x03030008` (`elish-DSDT.dsl:68260`). The
QCDX parser at RVA `0x25f898` stores the context index and packed configuration
in separate arrays of its `0x54`-byte record. At `0x2aa730` it resolves that
record by name and passes the explicit index array to `0x266ae0`. That call
matches an index against the returned CB byte, checks the owner byte, and
passes the context pointer to `+0xa0`. This is independent of GFX group 3,
which is the earlier `+0x30` lookup selector. `0x03030008` is an ACPI field,
not the flags argument to qcsmmu `+0x50` or `+0xa0`.

`0x29b168` stores the GraphicsGmuPT object at adapter offset `+0x4158` and
creates the `GmuInternal` suballocation with length `0x20000000` via
`0x2aac10`. The latter calls the QCDX allocation vtable; the length is not
the full page-table domain size. Optional `GmuCached` storage is separate.
The main initialization then activates `+0x4158` through `0x174f0` with
engine mask `1`. This dispatches to `0x3fe0` in the legacy QCDX VCM and calls
qcsmmu v1 `+0xb0` on its attachment handle. Provider `0x339d0` reaches
`0x2c8b8` and the powered hardware programming at `0x17188`. The original
bind call alone adds the attachment to the domain; the hardware activation
is a separate stage even when bind succeeds. The matching `+0xb8` transition
uses provider `0x2cc40`. Use hardware activation as a mandatory acceptance
stage before releasing CM3 reset.

Before wiring this into the normal startup path, verify the exact GMU domain
and attachment flags at the upper-level QCDX call, the resulting powered CB3
state, and how to exclude simultaneous QCDX ownership. Provider-removal
lifetime and the GPU CX/clock contract still need implementation. This static
analysis did not execute the ABI or start hardware.

## Command processor startup in ElishA650Render

After HFI, the engine requires separate successful ZAP load and authentication.
After SQE is ready with an empty ring, the engine emits CP_ME_INIT and checks
that the ring drains and RBBM is idle. It then emits CP_SET_SECURE_MODE through
the authenticated command path and checks the same conditions again. Each
wait has a 100 ms deadline. A timeout or CP fault aborts startup with a stage
name and unwinds acquired hardware stages. The mock covers the exact packet
words, correct publication and drain order, and independent stalls in both
commands. The stage is verified offline on the ARM64 package and x64 mocks.

On a tablet, adapter publication still needs a native provider with GPU power
ownership, synchronized GPU and GMU mappings, platform ZAP authentication and
SQE enable. The render-only INF currently binds a synthetic ROOT ID. Verify
the real GPU0 resource and single-owner contract before selecting a real ID.
The acceptance sequence is native boot stages, command ring drain, one GPU IB
with a hardware fence and IRQ, then a D3D11 render/readback via the new
adapter's LUID and compatible user-mode driver. No existing tablet provider,
firmware, registry, driver or boot state is part of this source change.

## ZAP load and authentication before SQE

The historical E4 run observed successful ZAP load and authentication after
GMU/HFI and before SQE. RUN17 captured a watchdog after the failed ZAP load
reached the direct SECVID register write. The fresh guarded ICB dump repeated
the load error. Its pretrial SYSTEM backup already contains the E4 GFXSUC
address, reservation and alignment. Reapplying those values adds no new signal.

The A650 engine requires successful ZAP load and authentication after HFI.
Either failure stops startup before any CP ring programming and unwinds the
acquired stages. SQE startup must use the authenticated path. The production
Windows port still needs the native power/GMU domain provider and a verified
ZAP platform loader. Validate the exact runtime firmware and PIL response
before enabling hardware startup. The offline mocks exercise both failure
paths and successful startup. The ARM64 render-only package remains unsigned.

## A650 GMU firmware preflight

The engine must validate the complete, immutable GMU image before requesting
power or allocating device mappings. Build a plan of bounded ITCM, DTCM and
GMU-virtual memory windows, keeping metadata reservations separate from
payload writes. The GMU start callback borrows the plan until it returns.
Verify the known A650 image by SHA-256 in the test runner. Test truncated
and unaligned images and prove that invalid input never reaches power-on.
Keep deployment, hardware writes and signing outside this slice.

## Windows GPU/GMU register mapping

Use the GPU0 `REV_011E` resource inventory from the tablet to cross-check
the GPU range `0x03d00000/0x40000` and GMU parent `0x03d60000/0x3f000`.
The inventory shows the boot resources; it does not establish the Windows
translated interrupt assignment.

The Windows port validates the translated ranges before exposing the
Dxgkrnl map/unmap callbacks. Open maps both ranges uncached in kernel space.
Close releases in reverse order and preserves ownership if an unmap fails.
Mock a failed second map and a failed cleanup, then build the ARM64 package.
The production preflight does not open these mappings while the native power
and firmware provider remains incomplete. No deployment or signing in this slice.

## Срез после аудита

Цель — связать KMD и A6xx для Windows 11 24H2 (build 26100, WDDM 3.2),
прогнать общую модель PnP с моками и собрать отдельный AMD64 VM-пакет.
Целевая архитектура — render-only. Реальная регистрация адаптера и render
DDI остаются отдельным рубежом. Оба INF используют синтетические ID.

Приёмка — validate-all.ps1: тесты Add/Start/Stop/Remove, несовпадение
chip ID, отказ получения ресурсов и отказ запуска с откатом, ARM64 и AMD64
линковка, PE-проверка и валидация двух пакетов. Наивысший риск — ошибочно
объявить готовность к hardware I/O. Native Start прекращается до включения
адаптера. Нет установки, подписи, работы с устройством или VM runtime.

Контракт текущего среза:

- Add выделяет нулевой контекст на один PDO. Stop сбрасывает состояние запуска,
  Remove освобождает контекст. Переходы модели вызываются последовательно.
- Start получает device information через Dxgkrnl. Пока идентификация чипа и
  проверка карты ресурсов Windows отсутствуют, native Start возвращает отказ.
- Модель принимает только chip ID 0x06050002 и наличие IRQ и memory range.
  Мок владеет ресурсами между enable и disable, включая откат после ошибки enable.
- Для реального render-only адаптера нужны QueryAdapterInfo/caps, DDI контекстов
  и allocations, GPU VA/paging, submit/completion/reset и договор с UMD.
  Владение выводом/DPU остаётся открытым решением платформы.

## Цель первого среза

Собрать независимый от WDK аппаратный слой для Adreno A6xx и зафиксировать
точку входа для будущего WDDM KMD. Целевой чип — Adreno 650 v3 на SM8250.

Проверяемый вопрос: можно ли выразить общую часть A6xx (профиль GPU,
firmware-набор, кольцевой буфер и fence-submit) без копирования Linux DRM/KGSL
и без привязки к существующему `qcdxkm8250.sys`.

## Источники

- upstream Linux `drivers/gpu/drm/msm/adreno/a6xx_catalog.c` и `a6xx_gpu.c`;
- Linux `msm_gpu.c`/`msm_ringbuffer.c` как поведенческая модель;
- Microsoft WDDM KMD DDI как отдельный слой адаптера.

## Затрагиваемые файлы

- только `work/tasks/gpu-wddm-from-scratch-20261206/`;
- существующие `data/`, `work/dev/`, `work/gpu/`, `secrets/`, `backup/` не менять.

## Не делать

- не обращаться к планшету `ELISH_SERIAL`;
- не менять boot, BCD, DriverStore или подпись;
- не подменять существующие `.sys`;
- не считать отсутствие WDK основанием для установки пакетов без отдельного решения.

## Приёмка среза

1. `a6xx_hw.c` компилируется host clang без WDK.
2. Тест выбирает A640/A650/A660/A690 и проверяет firmware-профили.
3. Тест проверяет bounds, wrap-around, fence monotonicity и отказ переполнения.
4. `wddm_kmd.c` компилируется штатным WDK ARM64 toolchain как DDI-contract skeleton.
5. Срез не маскируется под готовый драйвер: нет MMIO, firmware upload, interrupt,
   DMA, scheduler или hardware submit.

## Следующий срез

Следующий срез: добавить настоящий WDK project/INF только для офлайн-сборки,
затем безопасно описать PnP/start/stop и read-only capability query. Submit в
железо, установка и подпись остаются отдельными явно разрешаемыми этапами.
