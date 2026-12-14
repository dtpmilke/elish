# EARLY1: первый пойманный render SMMU на неизменном p1x

**Съём показывает UCHE read translation fault, а не первичный HFI timeout.** Его нельзя пока свести ни к отсутствующей allocation, ни к неправильному активному root: на стопе сохранены fault registers и error rings, но нет страниц таблиц, точного полного GPU VA и faulting IB. Следующий полезный различитель — связать фактический root и walk descriptors с тем самым IB/VA до reset, а не очередной observer-only HFI прогон.

Скаут полностью офлайн: `analyze_early1_smmu.py`, вывод `early1-smmu-raw.txt`. Патчей, KD/device/подписей не было. Корневой агент ведёт recovery отдельно.

## 1. Точный raw fault, без пересказа сообщения

Источник: `work/runs/early1-20261118-kd.log`, первый настоящий маркер `[SMMU-FLT-STOP]` в конце файла, затем успешный capture повторяет те же bytes. Запись sp+20:

```
c11b18f0  00000000`00000402 00000009`02fb0000
c11b1900  00050002`00000000 00000003`00000001
c11b1910  00000000`00002069 00000001`19224000
c11b1920  00010001`ffd9c000 00000000`00000000
c11b1930  00000000`00000000 00000000`00000000
```

По ранее проверенной раскладке GetFaultInfo (`nokd-20261115/PLAN.md:248,433`, callback qcsmmu+189f8) и little-endian qword unpack:

| Offset | Поле | Значение |
|---|---|---|
| +00 | FSR | `00000402` |
| +08 | FAR,36-bit report | **`00000009_02fb0000`**, не902fb00000 |
| +10 | CBFRSYNRA | `0` |
| +14 | FSYNR0 | **`00050002`** |
| +18 | FSYNR1 | **`1`** |
| +1c | ACTLR | `3` |
| +20 | SCTLR | `2069` |
| +28 | TTBR0 | `00000001_19224000`, ASID0 |
| +30 | TTBR1 | `0001_0001_ffd9c000`, ASID1, base1_ffd9c000 |
| +38 | PAR | `0`, из данного поля положительной трансляции не получено |

Сырые80bytes и SHA каждого ring выводятся скриптом; первый capture ringL0 SHA256 `ae7ccd0b26332e8aa7aa305f0a2aa292806f5e5fbf2cc55fb96be84ea8d79512`, L1 `e9384f3950f3a9ecba727b382886875d39384ccf5465734b9518e9128fe9909c`, L2 `9e132485d5107211de325a45e7917cbe3e4b5b9cde3e4ee91d7d2102317759ee`.

### Что именно можно декодировать по локальным определениям

- `drivers/iommu/arm-smmu-regs.h:244–264`: FSR_TF=bit1, PF=bit3, AFF=bit2, WNR=bit4. В402 установлен TF; PF/AFF не установлены. FSYNR0&10=0 ⇒ **read**, это тот же вывод `arm-smmu.c:1887–1895` TF R.
- Добавочный FSR bit400 в этом локальном header не именован; его назначение здесь не придумывается.
- `v6.6/.../a6xx_gpu.c:1571–1607`: FSYNR1 MID1 ⇒ **UCHE** catch-all. Это не точный shader client, не CCU4 и не CP0. Нужного дополнительного UCHE_CLIENT_PF в раннем capture нет.
- `arm-smmu-regs.h:221–229`: SCTLR M/CFRE/CFIE установлены; **CFCFG=0 и HUPCF=0**. Не следует считать, что транзакции остались stalled до чтения всех registers.
- FSYNR0 low2=2 — raw факт. Предыдущие отчёты называли низкие биты levels1/2/3, но `PLAN.md:248` явно помечает это «[г: по спецификации, по памяти]». В текущем локальном header определения PLVL нет. Поэтому этот отчёт не повышает «level2» до независимо проверенного факта. Формат walk нужно подтвердить TCR и реальными descriptors.

## 2. Порядок событий: SMMU раньше HFI, но не раньше всех GPU сбоев

Первый error ringL0 имеет37records, всего256slots, непрерывного заполнения нет; L2 пуст. Предшествующих497 там нет. До данного SMMU есть более ранние GPU события:

| seq | Код | Аргументы/смысл |
|---|---|---|
| 2279 | afb | HANG_DETECT, status800000, a1/a2=10/f |
| 2280 | 2fb7 | a2=10, диагностический CP-progress log |
| 3816 | afb | второй HANG_DETECT, status800000 |
| 3817 | 2fb7 | a2=10 |
| 10510 | d6d | collect/reset path |
| 10528/10530 | 2858/2882 | ранее сверенный ResetEngine path |
| 19157 | adb | CP error `c3` |
| 19158 | 2fb7 | progress a2=`16e` |

То есть это **первый пойманный SMMU**, но не «совершенно чистый первый render без ранее происходившего recovery». Не объявлять HFI первопричиной этого прогона. И не объявлять SMMU первым нарушением работы всего GPU.

В KD `CP-ERR` и SMMU имеют InterruptTime492c89e5/492ca3ac — разница0x19c7×100ns≈0.6599ms. В первом stop error5ab ещё не записан, потому что точка стоит перед этим logger call. В post ring он появляется seq19169 с точным совпадением FAR/FSR, затем5b9 FSYNR050002 и5d4 FSYNR1=1. Поэтому использовать post-ring ts5ab для длительности до fault неправильно: между ними была диагностическая остановка.

После возобновления post ring содержит новые reset/recovery records, и только затем четыре497/c88 на seqe5/e6/e7/e8. Это согласуется с post Hcounter4 и не меняет ранний порядок. Съём `early1-post` — позднее состояние, не fault-time таблицы/контекст.

### Timing confound

Первоначальный conditional-breakpoint содержал `&&`, KD выдал numeric-expression error. Сохранённый expression-stop показывает w0=1ae3, а не497, LR=qcdx+297808; rearm исправляет условие nested `.if`. `CompletedUtc`expression-stop=11:36:08 и окончаниеrearm=11:37:42: пауза около94s плюс накладные действия (по сеансовому описанию ≈2min) **до render-пути**. Влияние паузы/отложенных таймеров на более ранние HANG/recovery не установлено. Выводы об естественной latency или количестве секунд до воспроизведения нельзя извлекать из этого запуска без оговорки.

## 3. Сравнение с предыдущими SMMU

| Съём | FAR36 | FSYNR0 | MID | TTBR0 base | Что нельзя смешивать |
|---|---|---|---|---|---|
| EARLY1 p1x | `9_02fb0000` |50002|1|`1_19224000`|first trapped SMMU, ранее CP HANG/reset, нет pre497 |
| FWT4B journal | `9_005d0000` |50003|1|`1_40dc9000`|другая firmware instrumentation/VA/root, нельзя равнять уровень/причину только по402 |
| FWT3d | `9_00b90000` |50001|1|`1_55e80000`|снят **после HFI** и длительного break; другая последовательность |
| FWT1/FWT2B | `c000` |другаясигнатура|3|другая|ранняя регрессия неправильной врезки — отдельная серия |

Общий проверенный класс первых трёх — UCHE read TF в высоком36-bit VA; разные VA/TTBR/FSYNR0 не доказывают общий отсутствующий PTE и не доказывают ошибку root-switch. Нельзя автоматически переносить предыдущую классификацию «служебный root» на119224000 без его таблиц/IB history.

## 4. Что отсутствует для причины

В раннем capture **нет** GPU command ring/активных IB bytes, PTE pages, ОС allocation/VA lifetime record, TCR/TTBCR2 или ранее подготовленного CP bank readbackbufferH1378. Сохранённый H есть только позже, и даже в нём указательH1378 не является содержимым pointed-to buffer. Поэтому:

- TTBR0 в GetFaultInfo — прочитанное register значение; оно не является самостоятельно доказанной привязкой каждого latched FAR к первому issuing context. CFCFG=0 усиливает необходимость сверки с CP/root history.
- Сохранённый stock qcsmmu действительно маскирует FAR до36bits; точная цепочка и граница идентичности загруженного модуля приведены ниже. Полные bits38:36 неизвестны.
- Отсутствие PTE в captured files не означает, что PTE был invalid на устройстве; он вообще не снят.
- Неизменный ASID0 сам по себе не ошибка: `audit-20261116/F-smmu-asid.md` уже установил shared ASID policy Android, но при сменах root требуется правильная invalidation/visibility.

## 5. Следующий конкретный различитель (план, без исполнения)

Нужен **один coherent fault bundle до resume/reset** на неизменном p1x: faultbuffer + actual intended root из драйвера/CP readback + GPU command ring (с RPTR/WPTR/fence/currentIB) + соответствующие table descriptors. Не добавлять ещё один HFI patch для этого вопроса.

Уже имеется ранее проверенный в E1cy/E1cz способ: `PLAN.md:255,270–271` описывает RAM readbackbuffer `[H+1378]` (TTBR0/TTBR1/TCR), requested rootH13e0 и related fields; gpuring.py умеет показать root/IB/fence. Прежде чем брать адреса на p1x, нужно сверить их с точным p1x и lifetime buffer; это не разрешение читать MMIO или неизвестный pointer. В первую очередь использовать действующий host mapping принадлежащей RAM. Каждую новую физическую страницу проверять как OS RAM/PFN; не обходить в MMIO.

После подтверждения4KiB/39-bit/3-level формата helperptwalk.py даёт8 кандидатов полного VA. Для EARLY1:

| k | Full VA | L1 | L2 | L3 |
|---|---|---|---|---|
|0|`09_02fb0000`|24|17|1b0|
|1|`19_02fb0000`|64|17|1b0|
|2|`29_02fb0000`|a4|17|1b0|
|3|`39_02fb0000`|e4|17|1b0|
|4|`49_02fb0000`|124|17|1b0|
|5|`59_02fb0000`|164|17|1b0|
|6|`69_02fb0000`|1a4|17|1b0|
|7|`79_02fb0000`|1e4|17|1b0|

На root119224000 восемь L1 entry-addresses начинаются119224120,119224320,…119224f20. Это только расчёт под явно названным форматом; ни один не прочитан этим скаутом. k2 выглядит совместимым с прежним user-VA29_… паттерном, но выбирать его по сходству нельзя: полный VA должен прийти из issuing IB/descriptor/OS mapping.

### Матрица исходов

| Наблюдение одного и того же VA/root/generation | Следующая ветка |
|---|---|
| PTE invalid, ОС allocation отсутствует или уже unmapped | VA lifetime/use-after-unmap/неверный reference или range; найти последнюю legal allocation/unmap и issuing address |
| PTE invalid в captured active root, но valid в requested/предыдущем root | translation state/context-switch: чей root должен был обслуживать именно этот UCHE запрос; проверить порядок UCHE drain, TABLE_UPDATE, cache/TLB completion |
| Leaf valid с допустимыми атрибутами в intended/current root, но TF сохраняется | видимость page-table updates/кэш/неатомарность fault-root snapshot; сравнить законные CPU views и actual CP readback, mapping generation и completion ordering |
| Полный VA вне законного allocation range или отличается по верхним bits | исправлять адрес/descriptor/range, а не предполагаемый TLBI |
| H1378/currentTTBR расходятся с requestedrootH13e0 и ring TABLE_UPDATE | сначала доказать точку расхождения translationstate; не подделывать fence/preemption completion |

Такая связка различает пустую таблицу, отсутствие/окончание allocation и неверный root/visibility. Текущие три error rings без PTE/IB этой развилки не решают. Набор следующих измерений можно готовить без нового firmware изменения и с коротким автоматически ограниченным stop, чтобы не повторять timing confound.

## 6. Точный first-HANG observational design: READY с ограничениями свежести

Проверен именно p1x unsigned SHA256 `9a261773186e662603fb1478be184de0dee5418571c00edf02a55b2f9a6020ce`; полный локальный вывод — `early1-smmu-raw.txt`. Никакие breakpoint/preset/patch не созданы и команды устройству не отправлялись.

**Предпочтительная точка — resident RVA1b798, перед BL10920.** IRQ prologue начинается1aff8;1b014 делает `mov x20,x0`. Проверка destination-регистра по всем инструкциям до1b798 находит только это присваивание x20: на точке **H=x20**, а не x21. Ветка1b76c пропускает logger при отсутствии status bit23; при входе в1b798 `w0=afb`, `w3=[sp+30]` — сохранённый IRQ status. EARLY1 первый matching record seq2279 имел status800000; второй seq3816 — тот же callsite. Это раньше сохранённых ResetEngine2858/2882 seq10528/10530 в данном запуске. Сам по себе callsite не доказывает, что более раннего recovery никогда не было: проверить накопленные rings при stop.

Первый лог хранит return low32=c43bb79c, то есть **RVA1b79c**, а не1b798. Альтернатива на common logger10920 требует сразу двух guards `w0=afb` и `LR=modulebase+1b79c`; на прямой1b798 LR ещё принадлежит вызывающему IRQ пути, поэтому guard1b79c там неприменим. Прямая точка не останавливается на каждом чужом logger call.

Точные afb аргументы:

| Аргумент | Значение/источник |
|---|---|
| a1=w1 | w21, загружен1b2c0 из `[poi(H+298)+0]` |
| a2=w2 | w22, загружен1b2c4 из `[poi(H+298)+8]` |
| a3=w3 | IRQ status `[sp+30]`, загружен1b770 |
| a4/a5 | константы d9/da, диагностические placeholders |

В EARLY1 это10/f/800000/d9/da. Старый gpuring decoder интерпретирует +0/+8 как executing/completed fence. Здесь независимо доказано происхождение этих двух слов; не выводить из d9/da дополнительные fences. Для минимального bundle достаточно этих уже живых w21/w22: dereference H298 на0x30байт не обязателен и его полный allocation bound данным скаутом не установлен.

### RAM ownership и lifetime

| Буфер | Allocation на точном p1x | Free и ограничение |
|---|---|---|
| GPU ring, CPUVA `[H+12d8]`, descriptorH12d0 |2b5e9c выбирает12d0;2b5ec8 `w2=10000`;2b5ed0 вызывает allocatorH88 с descriptorH12d0, alignmentC. **64KiB allocation доказан** |2acdd0 проверяет CPUVA;2acdd8..2acdf4 вызывает freeH98 с тем же descriptorH12d0. Нужен stop до teardown и mapping-readable guard на весь64KiB |
| CP readback, CPUVA `[H+1378]`, GPUVA/descriptorH1370 |2b5fc4 сначала null;2b5fdc `w2=18`;2b5fe4 allocatorH88 с descriptorH1370; успешная ветка2b600c..6018 заполняет **три qword ADADADADADADADAD** |2ace94..2aceb8 проверяет pointer и freeH98 с descriptorH1370. Ненулевой pointer сам по себе не lifetime proof; проверить отображение18bytes и отсутствие teardown |

Успешная регистрация IRQ и нахождение на этом объекте подтверждают живой H как receiver; они не заменяют проверку диапазонов всех вложенных pointers. Будущий runtime guard обязан сверить загруженные bytes1b768..1b79c/модульp1x, canonical/alignment/non-null H, доступность RAM объекта, а для каждого pointed buffer — диапазон host mapping целиком. При нулевом/недоступном pointer пропустить только этот optional dump, сохранить причину. Не заменять отказ на raw physical/MMIO чтение.

Практический bundle: registers/stack/status и H RAM (предлагаемый parent размер1c00 — только с собственной проверкой H allocation/readability), существующие три error rings по уже проверенным размерам, optional `[H1378]`18bytes, optional `[H12d8]`10000bytes. H12d0..12ef/H1370..138f сохранить как descriptors. Два fence words уже присутствуют в registers; optional H298 dump не нужен для разрешения минимального дизайна. Если guards не проходят, H+registers+logs остаётся полезным результатом. Faultbuffer sp+20 от SMMU **не существует по контракту на HANG IRQ**: не применять его offset здесь; снимать отдельно только если позднее случится3bac SMMU.

### Root/readback freshness: NOT READY для утверждения «текущий root»

H13e0 записывается1c924 из context+28 после **эмиссии** TABLE_UPDATE через1dfb8; H13e8 записывается1c934 из context+30. Это CPU cache последнего requested/emitted root и related32-bit field. В этом скауте не доказано, что H13e8 — generation counter; так его не называть.

На p1x1dfb8..1e084 эмитируется TABLE_UPDATE/root, затем служебные команды; optional REG_TO_MEM packet добавляется только при H1378!=0 (проверка1e034..038), destination берётся из H1370 в1e040. Следовательно содержимое host buffer — результат **последней реально исполненной** readback-команды, а не синхронное чтение на IRQ. Allocation24bytes и three-qword sentinel доказаны, но packet completion/freshness generation на firstHANG данным capture не доказаны. Даже три non-sentinel значения могут быть от предыдущего root/reset. На p1x packet payload существенно изменён относительно старых p1h/E1cy, поэтому старое обозначение этих трёх слов как гарантированно свежих TTBR0/TTBR1/TCR не переносить без проверки active register-tableH1b38 и ring packets.

Сохранять raw24bytes вместе с H13e0/H13e8, ring и w21/w22. Помечать readback `uninitialized` для sentinel, `unavailable` при null/guard failure, иначе **last completed readback, generation unknown**. Лишь найденный readback packet в снятом GPU ring и доказанная completion/fence boundary могут привязать слова к конкретному root-switch. Между тремя GPU writes возможен частично обновлённый tuple; CPU stop не делает его автоматически атомарным.

Итог: **READY** для одного bounded first-HANG RAM bundle на1b798 с pointer guards, без нового driver/firmware patch и без MMIO. **NOT READY** использовать H1378 либо H13e0 как самостоятельное доказательство active translation generation. Снимок даёт нужные данные для последующей проверки этой привязки.

## 7. Где именно теряются старшие FAR bits

Это подтверждено машинным кодом сохранённого `data/share/drv/kona/Drivers/SOC/SMMU/qcsmmu8250.sys`, SHA256 `2fa1883f3252d2e50d63911fc9ff435f88e75210f429e86686e395e0827e1299`:

1. GetFaultInfo189f8 в18cb4 передаёт `sp+90` helper12a98;18cc0 вызывает его. Helper12ad0 задаёт register offset60 (FAR low), вызывает11b28.
2. Helper11b28 читает32-bit low через11ad0, затем offset+4 — high, сдвигает high на32 и OR в11b98.11ad0 строит bank address `base + bank*1000 + offset`, вызывает read helper11aa0. Сырые low/high здесь ещё соединяются в64bits; **маска36 отсутствует в этом helper**.
3. Уже GetFaultInfo18e50 загружает собранное FAR из sp90; **18e54 `and x9,x8,#fffffffff`**;18e60 пишет в output+8. Это software truncation, а не только историческое предположение по внешнему виду FAR.
4. Точный p1x3b98 загружает x19 из faultbuffer sp28 (то есть output+8);3bb0 делает x19>>32;3c18/3c1c передают low/high в5ab, call3c28. Дополнительной36-bit маски между output и logger нет. Поэтому rawx19 и post5ab закономерно совпадают.

Граница доказательства: этот скаут не сопоставлял SHA загруженного EARLY1 qcsmmu с сохранённым stock artifact и не дизассемблировал здесь самый нижний helper11aa0. Таким образом место software mask доказано для указанного сохранённого qcsmmu; перенос на runtime требует уже существующего loader/module identity evidence либо byte match18e54. Восемь39-bit кандидатов в §5 остаются **условными**, если runtime identity не подтверждена. Ни один кандидат (включая29_…) не выбирается по прошлому паттерну; источник fullVA — actual issuing descriptor/IB/allocation.
