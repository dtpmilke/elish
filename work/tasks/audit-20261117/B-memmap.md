# B — карта памяти UEFI против резерва под прошивки GPU (довод T3 / qwen §3.3)

Дата 2026-11-17. Только офлайн: устройство, adb, ssh, kd не трогались; ничего не собиралось, не подписывалось, в проекте ничего не менялось (кроме этого отчёта). WSL запускался только на чтение (sha1/grep исходников `~/Mu-Silicium`).
Метки: **[факт]** = видел байты/строку/вывод (путь, RVA, строка); **[г]** = гипотеза.

## 0. Итог

1. **Дыры под ZAP/GFXSUC нет.** Диапазон 0x8681a000–0x86900000 (в том числе GFXSUC 0x86820000/0x1000) целиком лежит внутри записи UEFI «PIL Reserved» 0x86200000/0x0C500000 (EfiReservedMemoryType), и в живой карте Windows это НЕ ОЗУ. Гипотеза qwen §3.3 «ОС затрёт ZAP» для ZAP/GFXSUC опровергнута. Расхождение с DT (0x8681c000–0x86900000 не зарезервировано) реально, но касается Android (там это обычная ОЗУ ядра), не Windows.
2. **Реальная, но пока спящая дыра: ZeroPage.** ACPI GPU0 `ZeroPageLowAddr = 0x85F40000` лежит в 4-МБ щели 0x85E00000–0x86200000 (между TZApps и PIL Reserved), которую наш UEFI не описывает, поэтому RamManagerDxe отдаёт её Windows как EfiConventionalMemory (обычная ОЗУ) [факт для образов 11-05; для e3a1ea06 — г, п. 1.2]. НО в qcdx p1v страница используется только при `ZeroFlagSupportInPTE != 0`; наш DSDT ставит 0 (zf0) → путь пропускается [факт, п. 2]. Дыра проявится, если вернуть ZeroFlagSupportInPTE=1 (заводское значение), тогда нужна запись в MemoryMapLib.c (п. 4).
3. Сопутствующее [факт]: в текущей базе GPU-прогонов (образ **e3a1ea06**) **нет mem0**: carve-out AOP 0x80600000/0x260000 и disp_rdump 0xB0400000/0x1000000 (Android: no-map) отданы Windows как ОЗУ. Это единственный из этих кандидатов, который ещё не опровергнут по GPU/GMU-связке (GMU говорит с AOP), но влияние на симптомы — [г].

## 1. Карта памяти UEFI (источник, тип страниц)

### 1.1 Таблица и образ
- **[факт]** Исходник таблицы: `C:/elish-pc/data/xe/elish-src/Platforms/Xiaomi/elishPkg/Library/MemoryMapLib/MemoryMapLib.c`, sha1 `2e6583f21004b6d33245c2dbd6431c03cdeff7ab` (идентичны: `data/xe/elish-windows/uefi/.../MemoryMapLib.c`, `work/dev/d1-mem0/MemoryMapLib.c.orig`, живое дерево WSL `~/Mu-Silicium/Platforms/Xiaomi/elishPkg/Library/MemoryMapLib/MemoryMapLib.c`). Строки: 11 «GPU PRR» 0x80880000/0x10000; 13 «QTEE» 0x80B00000/0x1900000; 14 «TZApps» 0x82400000/0x3A00000 (конец 0x85E00000); **15 «PIL Reserved» 0x86200000/0x0C500000 (MEM_RES, UNCACHEABLE, Reserv)**; 16 «DXE Heap» 0x92F00000/0x9100000 (SYS_MEM, Conv). Всего 35 записей.
- **[факт]** Вариант mem0: `work/dev/d1-mem0/MemoryMapLib.c` sha1 `ee08778213873fae6b08421e2007f8e380d4efcb`; diff к оригиналу: +«XBL AOP» 0x80600000/0x260000, «GPU PRR» 0x10000→0x14000, +«Disp RDump» 0xB0400000/0x1000000. Записи на 0x85F40000 нет и в mem0.
- **[факт]** Образ, который грузят прогоны GPU через `debug-cycle.sh … boot-pep12c.sh` (work/tasks/NEXT.md:126, :167, :269, :347): `tools/boot/boot-pep12c.sh:6` → `data/xe/elish-gpu/next/img/Mu-elish-dcvs1-pep12c-soid3.img`, sha1 `e3a1ea06999b7d56e35f63cf3601c49d9c717968`. Я распаковал ядро-gzip (FD 3 145 840 Б, sha1 `78b9cad0cf40155cb995e7f2fd9f65d7d38c1327`) и разобрал таблицу прямо в образе (запись 72 Б, с смещения FD 0xaa40): `GPU PRR 0x80880000/0x10000`, `PIL Reserved 0x86200000/0xC500000 hob=1 restype=5 memtype=0` (смещение 0xabf0), `AOP CMD DB`, `Display Reserved`, `DXE Heap`…; **«XBL AOP» и «Disp RDump» отсутствуют** (строк нет ни в FD, ни в LZMA-потоке DXE). То есть e3a1ea06 = оригинальная таблица без mem0 (согласуется с work/dev/mem0-pep12c/REPORT.md и NEXT.md:177–178: mem0-вариант 3b33fb4a собран, на планшете не проверялся).
- **[факт]** Как таблица превращается в карту (WSL `~/Mu-Silicium/Silicon/Silicium/SiliciumPkg`): `Library/MemoryInitPeiLib/MemoryInitPei.c:93` BuildResourceDescriptorHob(ResourceType…) для AddMem/AddDev; `:98` BuildMemoryAllocationHob только для SYSTEM_MEMORY или RtData. Макросы `MEM_RES = EFI_RESOURCE_MEMORY_RESERVED`, `Reserv = EfiReservedMemoryType` (`Include/Library/MemoryMapLib.h`). `ValidateMemoryMap` (`MemoryInitPei.c:43`) проверяет перекрытия (при перекрытии CpuDeadLoop). `Drivers/RamManagerDxe/RamManager.c:49–111, 204–216`: всё, что в диапазонах DDR не описано в карте EFI, маппится как **EfiConventionalMemory** (`HandleRamRange` → `MapMemoryRegion(…, EfiConventionalMemory)`).

### 1.2 Живая карта Windows (проверка)
Файл `archive/cleanup-20261110/work/mimo/win-physmem-20261105.txt` (sha1 `283cca0ceeffad0b88ccb7742f39eb4e9c071102`, снят 2026-11-05 12:29 на образе с оригинальной таблицей) — я декодировал `.Translated` REG_RESOURCE_LIST сам (20 Б/дескриптор, flags 0x200 → Length<<8; 21 дескриптор, сумма 0x168286000 = 6 042 443 776):

| № | Physical Memory (ОЗУ Windows) |
|---|---|
| 0 | 0x80600000–0x80860000 |
| 1 | 0x80890000–0x80900000 |
| 2 | 0x85E00000–0x85E7C000 |
| 3 | **0x85F05000–0x86200000** (содержит 0x85F40000) |
| 4 | 0x92700000–0x9812C000 … (далее 0x98xxxxxx, 0x9E400000–0x9FFFF000, 0xA0000000–0xBCC00000, 0xC0000000–0x200000000) |

Между дескрипторами 3 и 4 — разрыв 0x86200000–0x92700000 («PIL Reserved»): **PIL-блок в ОЗУ Windows не входит [факт]**. Дамп после mem0 (`win-physmem-mem0.txt`, sha1 `a1bff40c90feed547c14f97f3efd455fc72d6afb`): диапазоны 0x85E00000–0x8607C000 и 0x86105000–0x86200000 по-прежнему ОЗУ; «дыра» внутри щели (0x85E7C000–0x85F05000, 0x89000) сдвинулась на +0x200000 — это аллокация загрузчика/прошивки, а не фиксированный резерв; кто занимает её на текущем образе — неизвестно.
Оговорка: оба дампа сняты на образах 11-05, а не на e3a1ea06; таблица у e3a1ea06 та же (п. 1.1), поэтому перенос — **[г] высокой уверенности**. Проверка для координатора на ближайшей живой загрузке: `reg query "HKLM\HARDWARE\RESOURCEMAP\System Resources\Physical Memory" /v .Translated` и сверка декодером (мой `scratchpad/dec.py`).

### 1.3 Ответ по адресам
| Адрес | Что в таблице UEFI | Тип страниц у Windows |
|---|---|---|
| 0x8681a000–0x86900000 (в т.ч. GFXSUC 0x86820000/0x1000) | внутри «PIL Reserved» (MemoryMapLib.c:15) | **Reserved** (EfiReservedMemoryType, UNCACHEABLE), не ОЗУ **[факт]** (таблица в образе e3a1ea06 + живой дамп 11-05) |
| 0x85E00000–0x86200000 (4 МБ; QTEE+TZApps кончаются на 0x85E00000, PIL начинается на 0x86200000) | **не описан** | Conventional / обычная ОЗУ: **[факт]** для образов 11-05, **[г]** для e3a1ea06 (та же таблица; дамп с него не снят) |
| 0x85F40000 (ZeroPage) | не описан | то же: внутри доступного диапазона 0x85F05000–0x86200000 (**[факт]** 11-05 / **[г]** e3a1ea06) |

## 2. Кто и куда грузит прошивки GPU

- **ZAP (SecureUcode)**: `qcdxkmsuc8250.mbn` (все три копии `data/xe/elish-gpu/fw/Subsystems/ZAP/qcdxkmsuc82{50,80,150}.mbn` sha1 `60172e9e77f7c26f159d0b961b98f36b2a7a477e`, 13 964 Б). **[факт]** ELF: PH2 (type 1, pa 0x5000, filesz=memsz=0x68c, flags 0x8000007 = relocatable) — единственный загружаемый сегмент; PH1 (type 0, 0x6000, memsz 0x2000) — hash-сегмент. Региону нужно ≈0x68c → одной страницы 0x1000 хватает; заметка «ZAP-у нужно ≥0x8000» (docs/GPU-RUN-Z2-2026-11-04.md:45, :95) считала hash-сегмент и, по заголовкам, неверна [факт заголовков; что hash-сегмент не копируется в регион — по соглашению PIL, г].
- **Путь и ключи.** qcdx → qcpil (IOCTL Load), регион из реестра `…\SubsystemLoad\GFXSUC`, `MmMapIoSpaceEx(…,0x204)`, затем SCM PAS_INIT/MEM_SETUP/AUTH (work/tasks/gpu-qcpil-zap-20261112/SCOUT.md; docs/CHECKPOINT.md:203, :228; docs/GPU-RUN-Z2-2026-11-04.md, раздел E4). **[факт, INF]** Заводской ключ уже есть в INF: `data/share/drv/kona/Extensions/HexagonLoader/qcpilEXT8250.inf:85,96` (UTF-16) — `GFXSUC MemoryAlignment 0x1000`, `MemoryReservation 0x5000`, адреса нет (= регион из пула PGCM, «вариант A»); наша копия `data/xe/elish-audio/drivers/qcpilext/qcpilEXT8250.inf:76,83` то же. PGCM по умолчанию kona: `qcpil8250.inf:107–108` 0x8BD80000/0xE780000; в нашей копии `qcpilEXT8250.inf:96–97` 0x8BB00000/0x02500000. Прогон E4 (MemoryAddress 0x86820000, MemoryReservation 0x1000) — переопределение в реестре. В ACPI (h0on.dsl) нет ни GFXSUC, ни PGCM, ни 0x8681/0x8682 **[факт, grep]**; `GmemBaseAddr 0`, `GmemSize 0x100000` (h0on.dsl:67821–67830) — внутренняя GMEM GPU, не DDR. qcpil не аллоцирует регион при фиксированном адресе вне PGCM (журнал GPU-RUN-Z2, «Разбор после E1»: qcpil8250.c:5188–5230).
- **Совпадение с резервом UEFI.** GFXSUC 0x86820000 **лежит внутри** резерва UEFI (PIL Reserved); на DT-регион pil_gpu (0x8681a000/0x2000) он не попадает, но DT для Windows не источник. Остальные записи SubsystemLoad (ADSP 0x8BB00000/0x2500000, служебная 0x8E000000/0x4000) с 0x86820000 не пересекаются **[факт, журнал GPU-RUN-Z2:99]**.
- **GMU/HFI/SQE**: образ GMU и SQE берутся из тела драйвера (data/xe/elish-gpu/STEP0_REPORT.md: «образ GMU 0x71 → 0x171790», SQE 0x19e580), в TCM/регистры пишутся MMIO; очереди HFI — выделенная ОС память, фиксированного DDR-региона в ACPI нет [г по журналу]. В DT Android GMU тоже без `memory-region` (live.dts:38857–38888, `qcom,gmu@3d6a000`) **[факт]**.
- **ZeroPage (ACPI GPU0)**: `ZeroPageLowAddr 0x85F40000`, `ZeroPageHighAddr 0`, `SecureCarveoutSize 0x200000`, `KeepUefiBuffer 1` (work/tasks/display-scout-20261114/acpi/h0on.dsl:89262–89276); то же значение в nabu.dsl:84188, data/share/pipa-DSDT.dsl:89743, data/share/mtp8250-DSDT.dsl:90069 — константа вендорского шаблона, не подобранная под elish. В Mu-Silicium для SM8150-плат (nabuPkg:12, vayuPkg:15, suryaPkg:16, cepheusPkg:15, mh2Pkg:13, phoenixPkg:16) именно 0x85F40000/0x10000 зарезервирован записью «GPU PRR» **[факт, grep WSL ~/Mu-Silicium/Platforms]**; у SM8250-плат (pipa, alioth, elish) «GPU PRR» стоит на 0x80880000 (это адрес `res_xbl_uefi_log_region`, live.dts:39952), ACPI-значение осталось «от SM8150» [факт совпадения значений; вывод о происхождении — г].
- **Как qcdx p1v использует ZeroPage [факт; `work/dev/p1v/qcdxkm8250-s4a-p1v.unsigned.sys` sha1 3858ca933d6af964390cb3f976257168680e329a]**:
  - RVA 0x261870–0x2618bc: читает `ZeroPageLowAddr`/`ZeroPageHighAddr` (строки RVA 0x342800/0x342810), PFN `(High<<20)|(Low>>12)` = 0x85F40 → `ctx+0x4788`.
  - **Гейт: RVA 0x265ba4–0x265bb0** `ldr x9,[x22,#0x20]; mov x8,#0x4758; ldr w8,[x9,x8]; cbz w8,#0x266024` — если `ctx+0x4758 == 0`, вся инициализация нулевой страницы пропускается. `ctx+0x4758` = свойство `zeroFlagSupportInPTE` (строка RVA 0x342e00, чтение RVA 0x293968–0x293998: «нет свойства» → 0, иначе `value != 0`). У нас в развёрнутом DSDT `"ZeroFlagSupportInPTE" Zero` (h0on.dsl:89232; живой REGR `regr-live.txt:16`); у вендора/nabu — One (nabu.dsl:84158, regr-orig.txt:16). Значит **при текущей конфигурации страница 0x85F40000 драйвером не используется**.
  - Если бы гейт прошёл: RVA 0x265e64–0x265e6c проверяет `ctx+0x47f8` (байт результата вызова на RVA 0x265920); при ≠0 → RVA 0x265f04 берёт `[ctx+0x4788]` → `[ctx+0x4768]` и вызывает `bl 0x3658` (единственный вызов — RVA 0x265ec0); при 0 страница берётся из аллокации ОС. 0x3658 строит страницу из 512 PTE значением `0x40000000000c6b | (pfn<<12)` (литерал RVA 0x3770; AP=01 → **чтение/запись**, AttrIdx 2, AF=1, nG=1, UXN). Значение `ctx+0x47f8` на живой загрузке **не проверено**.
  - Поиск в сохранённых kd-трассах (work/runs, work/tasks) строки `85f40c6b` / `85f40…`: **нет попаданий** (в `work/runs/e1cy-kd.log`, `e1dc-kd*.log` PTE `…c6b` есть, но с другими PFN — это обычные листовые записи, флаг c6b не уникален). Отсутствие в трассах согласуется с «страница не используется» (а не доказывает).
- **SecureCarveoutSize 0x200000**: читается в RVA 0x29e044–0x29e07c, округляется вверх до 1 МиБ (`and 0xfff00000`) и сравнивается с `[ctx+0x548]`; откуда берётся физический адрес (аллокация ОС или фиксированный) — **не декодировано** (см. п. 6).

## 3. Живой DT Android (data/share/live.dts, sha1 bb6976775c4b9675b31c2b5cd45d48900693c190)

| Регион | reg | live.dts | У нас (UEFI) |
|---|---|---|---|
| xbl_aop_region@80700000 | **0x80600000**/0x260000 no-map | :39939 | **нет записи** → ОЗУ Windows (в mem0 закрыто) |
| cmd-db | 0x80860000/0x20000 | :39945 | «AOP CMD DB» :10 — совпадает |
| res_xbl_uefi_log | 0x80880000/0x14000 | :39952 | «GPU PRR» :11, 0x10000 (в mem0 0x14000) |
| removed_region | 0x80b00000/0x5300000 → 0x85E00000 | :39965 | QTEE+TZApps :13–14 — совпадает |
| *щель* | 0x85E00000–0x86200000 | не зарезервирована | не описана → **ОЗУ** (ZeroPage здесь) |
| pil_camera … pil_ipa_gsi | 0x86200000 … 0x8681a000 | :39971… | внутри «PIL Reserved» |
| **pil_gpu_region** | 0x8681a000/0x2000 no-map | :39999 | внутри «PIL Reserved» |
| *0x8681c000–0x86900000* | в DT не зарезервировано (на Android — обычная ОЗУ: memory-узел live.dts:12–16 покрывает 0x80000000–0xBCC00000) | — | внутри «PIL Reserved» (**Reserved**) |
| pil_npu … pil_adsp, pil_spss | 0x86900000 … 0x8E100000 | :40006–:40048 | внутри «PIL Reserved» |
| disp_rdump | **0xb0400000**/0x1000000 no-map (имя узла @9c000000) | :40095 | **нет записи** → ОЗУ Windows (в mem0 закрыто) |

- **[факт]** Потребителей pil_gpu_region в DT нет: phandle 0x649 встречается только в определении (live.dts:40003); алиас `pil_gpu_mem` :41937. Узел `qcom,kgsl-hyp` (ZAP, pas-id 0x0d, `a650_zap`, live.dts:38212–38217) и `qcom,kgsl-3d0` (38254–38827) без `memory-region`. В загрузчике Linux (`data/share/drv/linux-ref/xiaomi-elish-r-oss/drivers/soc/qcom/peripheral-loader.c:803`) релоцируемый образ размещается через `dma_alloc_attrs` (динамика), поэтому Android, по-видимому, кладёт ZAP не в pil_gpu_region [г].
- [г] Вариант B (0x8681a000, прогон 11-04, GMU молчит) против E4 (0x86820000, работает): возможно, именно 0x8681a000–0x8681c000 — «особый» сегмент платформы (DT-резерв), но в карте UEFI он такой же Reserved, как и 0x86820000; различитель не в карте памяти UEFI.

## 4. Итог по п. 4: какие страницы Windows получает как обычную память, а прошивки/GPU используют

| Кандидат | Windows ОЗУ? | Использование GPU/прошивкой | Статус |
|---|---|---|---|
| GFXSUC/ZAP 0x86820000/0x1000 (и весь 0x8681a000–0x86900000) | **нет** (Reserved в PIL Reserved) | ZAP | **дыры нет [факт]** |
| ZeroPage 0x85F40000 (+0x10000 по аналогии с nabu «GPU PRR») | да (Conventional; факт 11-05, для e3a1ea06 — г) | нулевые PTE qcdx, RW — **только при ZeroFlagSupportInPTE=1** (сейчас 0 → не используется) | **спящая дыра: [факт] ОЗУ, [факт] гейт zf0; активация — только при смене DSDT** |
| Carve-out AOP 0x80600000/0x260000 | да в e3a1ea06 [факт: нет записи]; в mem0 закрыто | напрямую GPU нет; GMU говорит с AOP (live.dts:38874 `mboxes aop`) | [г] косвенный риск |
| disp_rdump 0xB0400000/0x1000000 | да в e3a1ea06; в mem0 закрыто | дисплей, не GPU | [г] |
| Хвост PGCM 0x8E004000/0xFC000 | да, отдаётся qcpil в runtime (MmAddPhysicalMemory) | pil_spss_region Android; SPSS выключен | не связано с GPU (журнал GPU-RUN-Z2, E1/B) |

### Где правка (НЕ выполнялась)
1. **ZeroPage (нужна только перед возвратом ZeroFlagSupportInPTE=1)** — `MemoryMapLib.c` (исходник `C:/elish-pc/data/xe/elish-src/Platforms/Xiaomi/elishPkg/Library/MemoryMapLib/MemoryMapLib.c`, копия `data/xe/elish-windows/uefi/...`; живое дерево сборки — WSL `~/Mu-Silicium/Platforms/Xiaomi/elishPkg/Library/MemoryMapLib/MemoryMapLib.c`): вставить после строки 14 («TZApps») по образцу nabu/vayu:
   `{"GPU ZeroPage", 0x85F40000, 0x00010000, AddMem, MEM_RES, WRITE_COMBINEABLE, Reserv, UNCACHED_UNBUFFERED_XN},`
   Перекрытий нет: [0x85F40000,0x85F50000) между 0x85E00000 (конец TZApps) и 0x86200000 (начало PIL) — `ValidateMemoryMap` пройдёт; записей 35 при лимите 128 (`MAX_ARM_MEMORY_REGION_DESCRIPTOR_COUNT`, MemoryMapLib.h). Сборка — только агентом, образ — координатором, одна переменная за загрузку.
   **Оговорка [г]:** Reserved-страница UEFI не обнуляется; в ветке RVA 0x265eb0–0x265ec0 драйвер страницу не чистит (только строит таблицу PTE) — содержимое должно быть нулевым до этого (иначе «нулевая страница» — мусор). Вариант без UEFI: заменить `ZeroPageLowAddr` в DSDT на заведомо зарезервированный и зануляемый адрес (вопрос обнуления остаётся).
2. **AOP / disp_rdump / GPU PRR 0x14000** — готовый mem0 (`work/dev/d1-mem0/MemoryMapLib.c` ee087782; образ `work/dev/mem0-pep12c/out/Mu-elish-dcvs1-pep12c-soid3-mem0.img` sha1 3b33fb4a6641d300bca4ed5b32a71259d9273531, на планшете не проверялся, загрузка `tools/boot/boot-pep12c-mem0.sh`). Решение координатора: брать ли в тот же образ.

## 5. Влияние на симптомы (честная оценка)
- GFXSUC/ZAP-гипотеза §3.3 не объясняет разброс «60 мин / 1,5 мин» и сбои CP/SMMU: резерв там уже есть **[факт]**. Единственный кандидат «без смены драйвера, объясняющий разброс» из QWEN §3.3 в части ZAP снят.
- ZeroPage при zf0 неактивна → к текущим сбоям отношения не имеет **[факт гейта]**. Риск возникает при возврате ZeroFlagSupportInPTE=1 (если отменять zf0 из-за 0x101, QWEN §4 п.2 — «возврат REGR к заводским»): сначала закрыть 0x85F40000 в UEFI.
- AOP/RDump: если Windows пишет в них, а прошивка ожидает своё, это даёт «разброс по времени». Прямых доказательств нет; Windows зануляет свободные страницы потоком нулевых страниц; ошибок доступа (SEA) именно на этих диапазонах в просмотренных источниках я не встретил (журналы целиком не перечитывались) — возможно, XPU область HLOS не закрывает [г]. Проверка одной переменной — mem0-образ (критерии в work/dev/mem0-pep12c/REPORT.md).

## 6. Что не удалось проверить
- Тип записи на 0x85E00000–0x86200000 в EFI-карте **именно у e3a1ea06** (нет RESOURCEMAP/EFI Memory Map с этого образа; предложен `reg query` на ближайшей живой загрузке); вывод «Conventional» — по исходнику RamManager + дампу образов 11-05 с той же таблицей; что занимает 0x85E7C000–0x85F05000 — неизвестно.
- Регистр-чувствительность поиска свойства `zeroFlagSupportInPTE` (драйвер) против `ZeroFlagSupportInPTE` (DSDT): в нашей конфигурации результат 0 в любом случае (значение 0 либо «не найдено» → 0), т.е. на вывод не влияет; для вендорской конфигурации (1) не выяснено.
- Значение `ctx+0x47f8` на живой загрузке; физический адрес SecureCarveoutSize 0x200000 (откуда берётся в RVA 0x29e0b4+).
- Защищает ли TZ/hyp (XPU) область AOP от доступа HLOS.
- Карта памяти референсной Windows-платформы SM8250 (где 0x85F40000 должен быть закрыт её UEFI) недоступна офлайн.
- Трассы kd: grep по `85f40c6b` в work/ без попаданий; трассы выборочные, отсутствие записи — не доказательство.

## Временные скрипты
`C:/Users/localuser/AppData/Local/Temp/claude/61877f75a4604995/94947bd1-c483-478d-b342-92cfb01c6602/scratchpad/` — dec.py (декод RESOURCEMAP), fdscan.py (таблица в образе), xref.py / a64dis.py / scan.py / pe.py (разбор p1v; capstone подключён из user site-packages, не из скачанных данных).
