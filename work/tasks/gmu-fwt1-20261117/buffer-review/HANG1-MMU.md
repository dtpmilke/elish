# HANG1: независимая проверка MMU readback и первой незавершённой отправки

**Вывод:** на чистом direct first-HANG съёме имеются согласованные requested/emitted/read-back **TTBR0=1e2454000**, а выполнение продвинулось до начала batch12hex при completed11hex. Это существенно сильнее прежнего `generation_unknown` для первого qword, но не доказывает исправность трансляции/TLB/UCHE. Последние два поля readback — **стартовый TTBR1 и 32-bit TTBCR**, не новый снимок на каждом root-switch. Верхний ADADADAD третьего qword намеренно не записывается, поэтому его нельзя объявлять признаком partial write. Следующий полезный шаг — RAM-only page walk и bytes IB первого незавершённого batch; патч протокола на этих данных не обоснован.

Все действия этого review — локальное чтение файлов. Target уже завершён Start4/flush16:08:39 и чистым Android16:10 по координатору; никакие адреса этого boot не предлагаются как живые сейчас.

## Артефакты и границы сеанса

Скрипт `analyze_hang1_mmu.py`, полный вывод `hang1-mmu-raw.txt`. Точный p1x unsigned SHA256 `9a261773186e662603fb1478be184de0dee5418571c00edf02a55b2f9a6020ce`. Снимки `work/runs/hang1-20261118-*`:

| Файл | Bytes | SHA256 |
|---|---:|---|
| H |1c00|894fe13cb88786b1f4ac98382bf64e40d1d55ffff5e2592629873fcd0ead036a|
| gpuring |10000|90ccdfd6e042e3cf847cd20d65ecb6eb403125874260edd4a0abfb9d15b28f0e|
| mmu-readback |18|2078152d8f588ea5f7afe73b602684f76035f081b7b28ee4c00a54a06b723e9d|
| L0 |2800|c50b44abc05873e83e8ca537ae9ef5ae13c580faf251db0ae70c292e1037988e|
| L1 |780|c0633aeec8c79d4c4bcba82ba9b5c65a32cb4fcbab8c9c73dec5c673f265bafe|
| L2 |280|9e132485d5107211de325a45e7917cbe3e4b5b9cde3e4ee91d7d2102317759ee|

`hang1-...-kd.log` — накопительный файл: в нём есть более старые EARLY1 expression error и SMMU. Они **не относятся** к HANG1. Новый arm начинается около строки2621, реальный `[HANG-EARLY-STOP]` —4369, capture —4381+. Для свежего boot нет прежней двухминутной остановки перед render по данным координатора/нового сегмента. Не суммировать markers по всему накопительному файлу.

На stop PC=`fffff80157f3b798`, значит runtime modulebase=`fffff80157f20000`. H=x20=`ffffe58f34f70000`; w0=afb,w1=12,w2=11,w3=800000. Это stop **до** вызова logger, поэтому самого текущего afb в сохранённом L0 ещё нет. H196c=0,H1970=3: HFI timeoutcounter0/startcounter3; startcounter сам по себе не доказательство трёх reset.

## 1. Что на самом деле означает tuple

H1b38=`fffff801580be568`; минус runtimebase даёт **RVA19e568**. Точный PE содержит здесь первые24bytes:

```
{ 0002a008, 00000001 },
{ 0002a00a, 00000001 },
{ 0002a00c, 00000000 }
```

Выбор таблицы в2b5bfc..2b5c10: bit20000 выбирает19e428 либо19e568. Здесь H содержит именно второй адрес; никаких свойств A650 по имени семейства для этого вывода не требуется. Следующее qword **H1b40=1 не нужно считать числом readback-полей**: цикл2b452c задаёт число3 непосредственно, а width берёт из второго DWORD каждой пары таблицы.

Точный start emitter2b4534..2b456c делает три REG_TO_MEM пакета, OR width<<30, destination увеличивает каждый раз на8. Payload в реально сохранённом ring prefix:

| ring DWORD | Header / control | Destination | Записывается |
|---|---|---|---|
| f |703e8003 /4002a008|80_00022000|64bit |
|13|703e8003 /4002a00a|80_00022008|64bit |
|17|703e8003 /0002a00c|80_00022010|32bit |

CP_REG_TO_MEM=3e и bit30=64B подтверждаются локальным `.../drivers/gpu/drm/msm/adreno/adreno_pm4.xml.h:149,986–1015`. В этом старом generated header REG mask16bits не описывает широкий2a008 полностью; **не применять этот mask для превращения SMMU aperture в VFD a008**. Точный p1x и реальные packets сохраняют2a008 целиком. Таблица и явный width доказывают предназначенный объём8+8+4bytes, несмотря на24-byte backing.

Смысл регистров подтверждён сочетанием:

- `data/share/live.dts:38828–38845`: GPU SMMU3da0000, gfx3d_user CP aperture `qcom,gpu-offset=a8000`.
- `.../drivers/iommu/arm-smmu-regs.h:171–173`: CB_TTBR0=20,TTBR1=28,TTBCR=30.
- word addresses ×4:2a008→a8020,2a00a→a8028,2a00c→a8030.
- Readback TTBR0 затем действительно изменяется вслед за captured TABLE_UPDATE, что дополнительно согласует runtime aperture с назначением.

Полученный buffer:

| Offset | Значение | Смысл |
|---|---|---|
|0|00000001_e2454000|TTBR0, обновляется при captured root-switch; ASID field0 |
|8|00010001_fffd1000|TTBR1, ASID1/base1_fffd1000, стартовое чтение |
|10 DWORD|90191059|TTBCR/TCR low32, стартовое чтение |
|14 DWORD|adadadad|**намеренно не затронутый** остаток initial sentinel |

H1378 buffer при allocation инициализируется ADAD×3 (2b600c..6018, точная проверка в EARLY1 review). Здесь сохранённый highDWORD не свидетельствует о гонке между частями записи: три заданных register reads уже предусмотрены как5DWORD. Имена TTBR0/TTBR1/TCR теперь опираются на реальную таблицу и CP aperture, а не на старую подпись gpuring.

## 2. Какая часть относится к последнему root-switch

Точный root emitter1dfb8..1e084 после TABLE_UPDATE/WAIT_FOR_ME/WAIT_FOR_IDLE/служебных packets эмитирует **один** REG_TO_MEM:1e048 берёт только `[table+0]`,1e050 OR40000000, destinationH1370. Никакого чтения table+8/+10 здесь нет. Следовательно стартовые TTBR1/TCR продолжают лежать в buffer, пока новый startup/reset снова не исполнит тройку.

В сохранённом ring четыре root-switch: fence7,d,e,10hex. Последний:

```
batch @337: MEM_WRITE fence10 →80_00000000
dw349: SMMU_TABLE_UPDATE {e2454000,1,0}   # root1e2454000
dw34d: WAIT_FOR_ME
dw34e: WAIT_FOR_IDLE
dw34f: op43 {40000,0,0}
dw353: EVENT_WRITE {31}
dw355: REG_TO_MEM {4002a008,22000,80}   # TTBR0 →80_00022000
dw371: INDIRECT_BUFFER {7d0000,29,5da}
dw387: EVENT_WRITE {80000004,8,80,10}  # CACHE_FLUSH_TS fence10
```

Затем batch11hex имеет CACHE_FLUSH_TS fence11, а batch12hex уже записал start fence12. В11/12/13 root-switch/REG_TO_MEM нет. Readback0=1e2454000, H13e0=requested/emitted1e2454000, ring root10=1e2454000 — согласованы. `CACHE_FLUSH_TS=4` подтверждён PM4 header:54; третье слово TABLE_UPDATE=`0` — **CONTEXTIDR**, не ASID (legacy gpuring вывод `asid=0` неточен; ASID внутри TTBR high bits).

При обычном последовательном исполнении данного ring и отсутствии невидимого alternate writer/restart это привязывает **первый qword** к исполненному root-switch batch10, после которого завершился11. Это уже полезная проверка actual-vs-requested, не только non-sentinel эвристика. No previous-reset records в неполном L0 и clean direct stop усиливают эту привязку. Тем не менее CPU snapshot не измеряет состояние TLB/UCHE, не исключает последующую аппаратную смену без записанного packet, и не превращает startup TCR/TTBR1 в свежий bank snapshot. Не называть единственный root match доказательством правильности MMU целиком.

### Протокольное отличие3/4

Все четыре captured TABLE_UPDATE имеют count3; следующее слово — WAIT_FOR_ME70138000, оно не padding/fourth payload. KGSL `adreno_iommu.c:232` использует3 для a5xx,`:265` —4 для a6xx; mainlinev6.6 `a6xx_gpu.c:126–133` использует4/contextbank0. Отличие существует, совместимость текущего A650 SQE с count3/defaultbank0 не установлена. При этом root-switch10 и прогресс до completed11 наблюдаются; поэтому это **не готовое доказательство bug** и не основание менять header либо добавлять случайное слово.

## 3. Первый незавершённый batch и что ещё не локализовано

w21/w22 в IRQ загружаются из memstoreH298+0/+8 (1b2bc..2c4) до logger. Значения12/11 соответствуют start/completed fence данного command stream; это живые RAM progress words, не d9/da placeholders. При чтении на HANG они показывают первое незавершённое **batch12hex**, не гарантированно текущий PC внутри конкретного IB.

| Batch fence | IB fullVA | DWORD count | State/root |
|---|---|---|---|
|10hex|29_007d0000|5da|root переключён на1e2454000, затем completion11 достигнут |
|11hex|29_00800000|15e|последний completed |
|12hex|**29_007d0000**|**485**|start виден, completion отсутствует; root inherited1e2454000 |
|13hex|29_00800000|15e|ещё в ring, start13 не виден |

Batch12 @3ed; start MEM_WRITE dw3f5; IB packet dw411; completion packet dw427. IB byte count485×4=**1214**, диапазон `[29_007d0000,29_007d1214)` — две4KiB pages. Ранее тот же VA выполнялся с длиной5da, но без captured bytes/lifetime нельзя считать, что содержимое было тем же или не переписалось. GPURing содержит только IB reference, не IB bytes. Позиция внутри batch может находиться до входа, в его draw/вложенном IB либо в completion/events; без RPTR/currentIB evidence точнее локализовать нельзя.

L0 содержит28records из256slots, начинаяseq6..419, не полный ring. Есть startup diagnostic errors1ae3/3df8/1e7/2d0d/fc2/ea/fe и др.; не объявлять «ошибок вообще не было». Но до текущего afb отсутствуют сохранённые afb/adb/5ab/5b9/5d4/2858/2882/497. L1 полный48records, имеет известные init/memory logs, L2 zero; отсутствие события в полном L1 не доказательство отсутствия на runtime. Текущий HANG ещё не записан в logger; counter0 отдельно согласуется с отсутствием HFI timeout. На этом съёме нет latched SMMU faultbuffer/FAR: не подставлять EARLY1 FAR/TTBR к HANG1.

## 4. Формат будущего walk: что подтверждает TCR

TTBCR low32=90191059. Локальный `arch/arm64/include/asm/pgtable-hwdef.h:217–223,274–289` даёт T0SZ=T1SZ=25 →39-bit VA, TG0=0/TG1=2 →4KiB, A1=0. Связь SMMU TTBCR с low32 arm_lpae_s1_cfg.tcr явна в `arm-smmu.c:2244–2248,2337–2340`; TTBCR2 содержит отдельные upper/AS fields и здесь не снят. Это **формат стартового snapshot**, согласованный с существующими39bit адресами и root alignment; без нового исполнения snapshot нельзя выдавать за newly sampled current TCR.

`io-pgtable-arm.c:39,50–60,1092–1102`:4-level максимум,9 index bits при4KiB/8-bytePTE;39−12=27бит →3 уровня, start level1; shifts30/21/12. Для captured IB не нужны восемь FAR кандидатов: fullVA уже есть непосредственно в packet.

| FullVA | L1 | L2 | L3 | L1 entry в captured TTBR0 |
|---|---|---|---|---|
|29_007d0000|a4|3|1d0|**1e2454520** |
|29_007d1000|a4|3|1d1|тот же |
|29_00800000|a4|4|0|тот же |

Это расчёт, а не уже прочитанные PTE. В текущем съёме страниц root/PTE/IB нет.

## 5. Следующий bounded RAM-only различитель

В новом сопоставимом first-HANG stop сохранить тот же compact bundle, затем на этом же stop до resume/reset:

1. Снять root page соответствующего **нового boot** TTBR0 из readback/requested/ring, проверив OS RAM/PFN до каждой physical page. Для HANG1 исторический L1 entry указан выше; не использовать его адрес слепо на следующей загрузке.
2. По actual valid table descriptors пройти до двух IB pages первого незавершённого batch; декодировать page/block/PFN/permissions по локальному LPAE walker. Invalid descriptor, либо RAM check failure — зафиксировать и остановить ветку, без доступа к MMIO. Снять такие же entries для предыдущего completed IB для сравнения. Блоковые mappings не трактовать как ещё один table pointer.
3. При законном leaf сохранить **1214bytes actual IB** (в новом run брать packet length), включая вторую page. Декодировать CP packets, вложенные IB и addresses shader/state; только следующий заранее ограниченный RAM walk по реально найденным pointers, не обход всего VA.
4. Если текущий IB/root invalid, сопоставить с CPU allocation/mapping/lifetime record этого VA: invalid сейчас ещё не доказывает staleTLB или use-after-unmap. Если valid и bytes разумны, IB fetch translation недостаточно для причины; проверить именно используемые ресурсы/состояние/дренирование на границе предыдущего IB. Если valid только в другом captured requested/emitted root, это конкретный context/root discriminator.

Нет HANG1 FAR, поэтому этот walk прежде всего подтверждает **что было подано CP под этим root**, а не устанавливает адрес отказавшего UCHE запроса. Если позднее будет SMMU, отдельный fault-time bundle можно сопоставить с этой историей, сохраняя разные времена. Это позволяет выбрать следующую ветку по данным без нового MMIO и без догадки о патче.
