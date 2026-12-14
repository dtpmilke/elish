# SCOUT gpu-smmu 2026-11-13 (офлайн, только чтение). RVA = VA - 0x140000000.

Файлы (sha1): p1h unsigned 3efc8dc92e7e0918d9d78a54852cf943b559930d; signed cd39bb9415ccad9a3c6b1b0f4606404f97870905;
qcsmmu8250.sys a7aa8b828ae48161bdfabe51c1c9ea39b975e81e; qcsmmurs38250.sys 02bb195e498f026fe9ebbd9e38a056c360c0ead7; qcsmmu8250.inf a43de5a2fb480a5f986dc6e3a024cd62755a8e57.

## 0. Поправка к адресу эмиттера
Эмиттер CP_SMMU_TABLE_UPDATE находится на **RVA 0x1dfb8** (литерал 0x70d38003 @0x1e088), а НЕ на 0x1e500 (там CP_SET_PSEUDO_REGISTER, header 0x70d6800f, preempt save). Вызов один: 0x1c918 (`ldr x2,[x23,#0x28]`).

## 1. qcsmmu: ISR context fault не найден, есть опрашиваемый ридер CB-статуса
- [факт] Единственная fault-строка: "par.fault occured" (qcsmmu8250.sys RVA 0x3f4c0 в .text; rs3: файл 0x33578). Её xref 0x14001a170 в функции RVA 0x18f18 (.text) — ATOS-трансляция VA->PA (регистры по смещению от базы [obj+0x1050]: 0x5000/0x5008/0x5018, статус 0x5020, результат 0x5028 bit0 = PAR.F). Это не обработчик fault.
- [факт] Есть ридер CB-регистров: геттеры (база [obj+0x1050], CB-индекс [obj+0x40]+arg, смещение в CB) FSR(+0x58) RVA 0x119e0, FAR(+0x60) 0x11a98, FSYNR0(+0x68) 0x120d0, FSYNR1(+0x6c) 0x12130, ещё 0x12060; сводная функция RVA 0x179f8 (x0=ctx, x1=out-структура) и обёртка RVA 0x2ffe0 (вызов 0x1400310f8). Всё в .text. Вызов — не из ISR, а как запрос клиента (опрос) [гипотеза: интерфейс для qcdx, вызывающая сторона не найдена].
- [факт] Импорты qcsmmu8250.sys: нет IoConnectInterrupt(Ex)/DPC; есть IoGetIommuInterface, MmMapIoSpaceEx, PoFx*. Оба sys KMDF (INF), WdfInterruptCreate через таблицу не исключён. Тексты WPP/логов (адреса 0x142ed0 и т.п.) в бинарном виде, поэтому отсутствие строк не доказательство отсутствия логов.
- [факт, INF 216-239, 646-667] GPU-SMMU = Parameters\1, GUID {9833C712-3292-4FFB-B0F4-2BD20E1F7F66}, MMU-500: CB0 S1_GPU (HLOS), CB1 S1_GPU_P (VMID 0x10, CP_PIXEL), CB2 S1_GPU_ECP (HLOS), CB3 S1_GPU_ECP_FW (HLOS), stream 0x0/0x2/0x4/0x5. Какой CB у qcdx-контекста и какой sys установлен на планшете (qcsmmu8250 или qcsmmurs38250) — не установлено.
- [факт] В qcdx p1h fault-пути только в Ved-слое (vedSmmuV2/V3.c): VedIOMMUPageFaultHandler (xref 0x140053084), VedVcmCallbackIsrV2 (0x140054f20), VedVcmCallbackIsr (0x14005516c), VcmGetSecureFaultInfo (0x140055ef0), "SmmuUnregisterIsr", реестр ClearPageFaultOnReset (RVA 0x343d90). Привязку к GPU-движку не показал; это адреса ссылок на строки, не начала функций.

## 2. Источник TTBR0 (главный результат)
- [факт] Эмиттер 0x1dfb8: x0=H, x1=ptr, x2=ttbr0. Пакет: 0x70d38003 (op 0x53, count 3), lo(x2), hi(x2), 0. Если [H+0x1378]!=0 далее 0x703e8003 (op 0x3e CP_REG_TO_MEM).
- [факт] x2=[C+0x28], C=x23=x0 функции RVA 0x1bfe0 (C+8=H). Сравнение 0x1c62c-0x1c650: H+0x13e0==[C+0x28] && H+0x13e8==[C+0x30] && H+0x7c bit6==0 -> смену пропускает; иначе эмит и кэш (0x1c924/0x1c934).
- [факт] Писатель [C+0x28]/[C+0x30]: функция **RVA 0x2ad8b0** (стр. 0x1402ad8f4-0x1402ad8fc): проверяет [C] magic, H=[C+8] ([H+0x78] magic, [H+0x7c] bit0), затем C+0x28=[x1], C+0x30=u32[x1+8]. Она лежит в таблице ops по смещению +0x58 (0x1402aed10-0x1402aed18, `stp x8,x9,[x19,#0x50]`); таблица+0 соответствует E+0x640, поэтому E+0x660=таблица+0x20=0x17ec0 (preempt, совпадает) и E+0x698=таблица+0x58=0x2ad8b0.
- [факт] SetRootPageTable 0x271510: вызывает [A+node*0x6a8+0x698] = 0x2ad8b0 c (x0=[ctx+0x28]=C, x1=&{u64 addr, u32 serial}). addr=[arg+0x10] (+ [[A+0x46f8]+((seg-1)<<5)], если [arg+8]!=0; seg-1 должен == [A+0x4704]); serial=atomic ++[A+0x41fc]. Только node 0 (cbnz w9 @0x27158c).
- Вывод: TTBR0 в пакете — адрес корневой таблицы, переданный dxgkrnl через DDI SetRootPageTable (с базой сегмента), без участия qcsmmu IOCTL; ASID/contextidr нет (3-е dw = 0; [C+0x30] — порядковый номер вызова, не asid) — это исправляет прежнее предположение "TTBR0+asid".
- Контекст GPU "по умолчанию": если SetRootPageTable не вызывался, C+0x28=0 и H+0x13e0=0 -> пакет не эмитится, остаётся TTBR0 в CB, настроенный ранее (кем — не выяснено) [гипотеза].
- [гипотеза] Если формат корневой таблицы Windows (4KB/ARM64 stage-1) не совпадает с TCR/MAIR/SCTLR контекстного банка, выбор IB по VA 0x411000 даст translation fault. TCR CB в этом анализе не найден.

## 3. Сравнение с kgsl (adreno_iommu.c 252-284, adreno_pm4types.h:48, kgsl_iommu.c 1196-1246)
- [факт] kgsl a6xx: WFI-блок + WAIT_FOR_ME, CP_SMMU_TABLE_UPDATE count=4: lo, hi, contextidr, cb_num (cb_num = ctx[USER].cb_num из DOMAIN_ATTR_CONTEXT_BANK), затем CP_MEM_WRITE в pagetable_desc, WAIT_FOR_ME, WFI; a5xx-форма count=3 (lo,hi,contextidr).
- [факт] qcdx: count=3 (lo, hi, 0): форма a5xx с contextidr=0, без cb_num; вокруг: SET_PROTECTED_MODE 0/1 (0x70df0001, литерал 0x1ccfc) и WAIT_FOR_IDLE (0x70268000, 0x1cd00) в 0x1c8b8-0x1c968; WAIT_FOR_ME и MEM_WRITE в pagetable_desc нет (вместо: опц. REG_TO_MEM). Формат НЕ совпадает с kgsl a6xx. Нужен ли A650 SQE 4-й dword — не проверено (зависит от загруженной прошивки).
- [факт] kgsl берёт ttbr0/contextidr у SMMU-драйвера (DOMAIN_ATTR_TTBR0/CONTEXTIDR); для a6xx per-process (KGSL_MMU_SMMU_APERTURE, adreno.c:1443) делает SCM-вызов (SCM_SVC_MP, ID 0x1B, args0=0xFFFF0000|(0<<8)|cb_num, args1..3=0xFFFFFFFF; kgsl_iommu.c 1212-1226) для доступа CP к CB. Наличие аналога в Windows-стеке (qcdx/qcsmmu/UEFI) не проверено.
- [факт] SMMU-record (0x1e52c-0x1e560): magic 0x241350D5, qword=[C+0x28], остальное 0; в kgsl asid=0xDECAFBAD (CP не использует), context_idr.
- Не проверено: сырой дамп кольца с "70d38003 8d657000 ... 1" (grep по логам и *.bin на 03 80 d3 70 пуст) — третье dw по коду 0; "1" может быть hi/следующим пакетом.
