# dxgmms2: откуда берётся выравнивание GPU VA (агент elish-research, 2026-11-16; записал координатор из отчёта)
Рабочие файлы агента (scratchpad, временные): C:/Users/localuser/AppData/Local/Temp/claude/61877f75a4604995/94947bd1-c483-478d-b342-92cfb01c6602/scratchpad/va/

## Выводы
1. [факт, dxgmms2 ARM64 26100.4202 sha1 9a09b142…] DXGK_ALLOCATIONINFO.Alignment влияет на GPU VA, если UMD отображает с BaseAddress=0: VidMm берёт выравнивание VA из PHYS_ALLOC+0x20, заполняемого из Alignment.
2. Формула: VA_align = max(0x1000, PHYS_ALLOC.Alignment); Alignment должен быть степенью двойки (иначе Map падает). Alignment=0x10000 -> базы кратны 64 КиБ (если нет откатов п.3).
3. Откаты: BaseAddress≠0 и попал в зарезервированный VAD — выравнивание не применяется; Base≠0 и VAD нет — Base обязан быть кратен выравниванию, иначе ошибка (0x4a7). Что шлёт UMD qcdx — не видно; [г] Base=0 (выделения в E1cz идут вплотную).
4. (б) 64К-PTE VA не выравнивают и с caps qcdx (SysMem64KB=0, LargePage=0) для sysmem не включаются.
5. Побочные: Size до Alignment не дополняется (дыры VA); то же поле задаёт физическое выравнивание в сегменте (GetAlignmentCB 0x86e50: ldr w0,[x0,#0x20]) и AllocatePhysical.

## Доказательства (RVA dxgmms2)
- VidMmCreateAllocation 0x2510: ldr w5,[x1,#0xc] @0x2554 (x1 = DXGK_ALLOCATIONINFO; читаются 0xc,0x10,0x18,0x24,0x2c,0x30,0x34,0x40,0x50,0x54 — раскладка d3dkmddi.h:3995..4030).
- VIDMM_GLOBAL::CreateAllocation 0xa0fd8 -> CreateOneAllocation 0xa1070: str w5,[sp,#0x110] @0xa10ac.
- Размер страницы ps @0xa24f0..0xa2504: ldr w8,[x8,#0x48]; tst w8,#1; csel w20,#0x1000,#0x10000,eq (x8 = VIDMM_PARTITION; бит 0 ставит VidmmiOpenCurrentPartition 0xcffd0 @0xd02cc; обычно 0 -> ps=0x1000).
- @0xa2610..0xa2628: w5≠0 -> w20 = round_up(w5, ps), иначе ps; str w20,[sp,#0x108] @0xa2678; ldr w5,[sp,#0x108] @0xa284c -> CreatePhysicalAllocation 0xd15b0 (bl @0xa2868): stp w23,w21,[x0,#0x20] @0xd1620 (PHYS_ALLOC+0x20 = Alignment); str x20,[x19] @0xa2884.
- VidMmMapGpuVirtualAddressInternal 0xb4928: mov w22,#0x1000 @0xb4984; x11 = PHYS_ALLOC (@0xb4990..0xb4998); ldr w8,[x11,#0x20]; cmp w8,#0x1000; csel w22,w8,w22,hi @0xb4a30..0xb4a3c; str w22,[sp] @0xb4b38; bl MapVirtualAddressRange 0xcd218 @0xb4b50. Без hAllocation (@0xb4a4c) — всегда 4К.
- MapVirtualAddressRange: cbz x22,0xcd3b4 @0xcd2b8 (Base=0) -> ldr w6,[sp,#0xc0] @0xcd3b4 -> AllocateVirtualAddressRange 0xc56d8 (@0xcd3d8). Base≠0 и VAD найден (0xcd2bc..0xcd330) — выделение пропускается.
- AllocateVirtualAddressRange 0xc56d8: cbz w21 @0xc573c (отказ 0x49d @0xc5a24); степень двойки sub w9,w21,#1; tst w9,w21 @0xc5740..0xc5748; tst x10,x23 @0xc5760 — Base должен быть выровнен (иначе 0x4a7 @0xc5c44); FindNodeInFreeList @0xc57f0 -> 0xca700: (start+mask)&~mask @0xca93c..0xca940 (+@0xca820..0xca828, @0xca9e4..0xca9e8; режим сверху вниз @0xca968..0xca978).
- VidMmMapGpuVirtualAddress 0xb4738 маскирует Base/Min/Max по 4К (@0xb47fc..0xb4814); размер VA из PHYS+0x10 (до ps), не до Alignment.
- (б) CVirtualAddressAllocator::CommitVirtualAddressRange 0xc62f8: авто-64К требует VA кратен 64К (@0xc6a98), caps.LeafPageTableSizeFor64KPagesInBytes ≠ 0 (@0xc6aa0; у qcdx 0x1000), смещение/число страниц кратны 64К/16 (@0xc6aa8..0xc6abc), sysmem: бит 8 [global+0x1c] (@0xc6adc; ставит CreateOneAllocation @0xa28ec..0xa2930 при caps-бите 9 SysMem64KB или реестре _Config+0x2fc==2) — у qcdx нет; сегмент: [seg+0x1a0]==0x10000 и PHYS+0x20 кратно 64К (@0xc6b04..0xc6b4c).
- dxgkrnl (gpu-ring-probe-20261111/dxgk/bin/dxgkrnl.sys sha1 f19cbdfb…): VidMmCreateAllocation зовётся из DXGDEVICE::CreateAllocation 0x1c029afb8 (слот +0x68 @0x1c02a0b1c, x1 = pAllocationInfo[i]); правит ли dxgkrnl поле +0xc до вызова — не проверено [г: нет].

## Не проверено
Что UMD qcdx передаёт в Map/Reserve (Base/Min/Max) — главный риск; [seg+0x1a0]; бит 0 [partition+0x48]; идентичность бинарников с планшетом (GUID = PDB из kd).
