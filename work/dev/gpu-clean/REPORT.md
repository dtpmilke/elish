# REPORT.md — GPU-чистый старт: пакет проверок без правок

## 1. Итог

Подготовлен пакет из 9 файлов в `C:\elish-pc\work\dev\gpu-clean`:

* `PLAN.md` — чек-лист ресурсов Adreno 650 (ресурс → `DT:строка` → кто даёт в Windows →
  статус в проекте → что снять), адресная арифметика, safety-матрица и порядок GMU-старта
  по ядру Xiaomi KGSL.
* `README.md` — порядок запуска (одна проверка на загрузку, экран включён/без сна),
  интерпретация, gate-правила, запрет записей.
* `checks\01..05*.txt` — шесть kd-скриптов только на чтение физической памяти:
  QFPROM → GPUCC (02a: один регистр, затем 02: остальные) → SMMU → GMU/RSCC → GPU core (GX).
* `REPORT.md` — этот файл.

**Аппаратно ничего не запускалось** (kd/ssh/adb/fastboot запрещены условиями). Все
runtime-значения остаются неизвестными; пакет — это инструмент их снять.

## 2. Метод и источники

Сверка велась по:

1. `C:\elish-pc\work\deepseek\20261106-215507-g-gpu-merge.answer.md` — сводка сверки
   (`MERGE`), при расхождении адресов применено правило слов.
2. `...\20261106-201807-g-gpu-clean.answer.md` (`DS-A`) и
   `...\20261106-201807-gpu-clean.answer.md` (`DS-B`) — исходные ответы.
3. `C:\elish-pc\data\share\elish.dts` (`DT`) — эталонное дерево.
4. `C:\elish-pc\data\share\drv\linux-ref\xiaomi-elish-r-oss` (`K`) — vendor-KGSL
   (`drivers\gpu\msm\a6xx_reg.h`, `adreno.c`, `adreno_a6xx_gmu.c`, `kgsl_gmu.c`,
   `kgsl_gmu_core.c`, `adreno-gpulist.h`, `gpucc-kona.c`, `gcc-kona.c`, `clk-branch.c`,
   `gdsc-regulator.c`, `arm-smmu*.c/h`).
5. `DSDT v7`, INF пакета `kona`, `MemoryMapLib.c` — только для колонки «кто в Windows» и
   статических блокеров; это не истина о runtime.

Адреса не брались из старых GPU-доков и не «вспоминались»: каждый абсолютный адрес
получен из `DT:строка` или из `offsetwords << 2` с ссылкой на определение регистра.

## 3. Главное: исправления адресов относительно `MERGE` / старых ответов

Правило: **физ. адрес = база + (offsetwords << 2)**, потому что `adreno_regread()`
(`K\...\adreno.c:3245-3261`), `gmu_core_regread()` (`K\...\kgsl_gmu_core.c:199-212`) и
`_regwrite()` (`K\...\adreno_a6xx_gmu.c:61-67`) делают `offsetwords << 2`.

| Параметр | Было | Стало | Доказательство |
|---|---|---|---|
| `A6XX_RBBM_STATUS` | `0x03D00210` (`MERGE:239`, `DS-B:424`) | **`0x03D00840`** | `a6xx_reg.h:123` (`0x210`), `adreno.c:3261` |
| `A6XX_RBBM_SECVID_TRUST_CNTL` | `0x03D0F400` (`DS-B:425`) | **`0x03D3D000`** | `a6xx_reg.h:430` (`0xF400`); `0xF400 << 2 = 0x3D000`, база `0x03D00000` |
| `A6XX_CP_SQE_CNTL` | `0x03D020C8` (`MERGE:165`) | **`0x03D02020`** | `a6xx_reg.h:52` (`0x808`) |
| `PDC_GPU_ENABLE_PDC` | `0x0B290000` (`DS-A:270`) | **`0x0B294500`** | `a6xx_reg.h:1138` (`0x1140`), `adreno_a6xx_gmu.c:275-276` |
| `PDC_GPU_SEQ_START_ADDR` | `0x0B290000` | **`0x0B294520`** | `a6xx_reg.h:1139` (`0x1148`) |
| SMMU `IDR0` | `0x03DA0000 L4` (`MERGE:236`) | **`sCR0` в `0x03DA0000`; `ID0..ID3` в `0x03DA0020`** | `arm-smmu-regs.h:26,48-51` |
| QFPROM speed-bin | `0x00784198` | `0x00784198` (байт `0x0078419B`) — верно | `DT:8291-8307` |

Почему это критично: при чтении «по старым» адресам вида `0x03D00210` или `0x03D0F400`
будет прочитан **другой регистр** (середина RBBM-блока / окрестности GBIF), а не
`RBBM_STATUS`/`SECVID_TRUST_CNTL`. `0x03D020C8` — это `0x03D020C0 + 8`, то есть слово
рядом с `CP_SQE_INSTR_BASE`, а не `CP_SQE_CNTL` (`0x03D02020`). Это дало бы ложную картину
baseline.

Проверенные «якоря», которые подтверждают правило слов:

* `A6XX_GPU_CC_CX_GDSCR = 0x2441B` (`a6xx_reg.h:1115`) → `0x03D9106C`, совпадает с
  `DT:3990` (`qcom,gdsc@3d9106c`).
* `A6XX_GPU_CC_GX_GDSCR = 0x24403` (`:1113`) → `0x03D9100C`, совпадает с `DT:4016`.
* `A6XX_GPU_CC_GX_DOMAIN_MISC = 0x24542` (`:1114`) → `0x03D91508`, совпадает с `DT:4004`.
* `A6XX_GMU_CM3_FW_INIT_RESULT = 0x1F81C` (`:1008`) → `0x03D7E070` (`MERGE:45`).
* `A6XX_GPU_RSCC_RSC_STATUS0_DRV0 = 0x4` (`:1118`) → `0x03DE0010` (`MERGE:46`).

## 4. Правки по проверке

Проверка `PLAN.md`, `README.md`, `REPORT.md`, `checks\01..05` дала шесть правок. Все
внесены; ничего сверх перечисленного не менялось.

1. **SECVID: `0x03D3C000` → `0x03D3D000`.** `A6XX_RBBM_SECVID_TRUST_CNTL = 0xF400`
   (`a6xx_reg.h:430`); `0xF400 << 2 = 0x3D000`; база GPU `0x03D00000` (`DT:38258`) →
   `0x03D3D000`. Исправлено в `checks\05-gpu-core-gx.txt`, `PLAN.md`, `README.md`,
   `REPORT.md`; в скриптах и рабочих таблицах пакета теперь только `0x03D3D000`.
2. **Полярность GMU-клока.** CBCR `0x03D91098`: `gpucc-kona.c:173,177` — `halt_reg` /
   `enable_reg = 0x1098`, `enable_mask = BIT(0)`; `clk-branch.c:47` — `BRANCH_CLK_OFF =
   BIT(31)`, `:58-67` — halt при установленном bit31. Значит bit0 = ENABLE (1 = включён),
   bit31 = CLK_OFF (1 = выключен); зелёный gate — **bit0 == 1 И bit31 == 0**. Исправлено
   в `checks\02-gpucc-gdsc.txt`, `checks\04-gmu-rscc.txt`, `PLAN.md`, `README.md`,
   `REPORT.md`.
3. **`!dd /p` → `!dd /uc`.** Неподдерживаемая опция `/p` убрана из всех скриптов;
   прежняя рекомендация править опцию вручную удалена. В `README.md` §3 указано:
   `/uc` — чтение без кэша; если синтаксис не принят — **не править на ходу**,
   остановиться и сообщить. То же предупреждение повторено в заголовках скриптов.
4. **Gate вшит в скрипты, где возможно.** `0x03D9106C` вынесен в отдельный первый файл
   `checks\02a-gdsc-first.txt` (читает только этот регистр); остальные регистры GPUCC —
   в `checks\02-gpucc-gdsc.txt` после зелёного gate. В `02`, `03`, `04`, `05` первой
   строкой стоит `$$ СТОП: запускать только после зелёного gate из проверки ...` плюс
   пошаговая инструкция оператору. Автоматический `.if` по выводу `!dd` невозможен:
   `!dd` — расширение kd, его результат не попадает в псевдорегистр, а
   `r $t0 = dwo(...)` / `dd` читают виртуальную память, не физическую. Это оговорено
   в скриптах, `PLAN.md` и `README.md`.
5. **Помечено ГИПОТЕЗАМИ:** (а) GPUCC читается без включённых `gcc_gpu_cfg_ahb_clk`
   при выключенном CX — в Linux клок `CLK_IS_CRITICAL` (`gcc-kona.c:1984-1994`), поведение
   Windows неизвестно; (б) семантика TBU status — `arm-smmu.c:6014-6016` поллит
   `val == 0x1` и пишет «ECATS hw busy!» по таймауту, но 1 может означать «ECATS busy»,
   а не «ready»; битовое описание отсутствует. Обе гипотезы стоят в `PLAN.md`, `README.md`,
   `REPORT.md` и в соответствующих скриптах.
6. **Манифест обновлён:** см. §9 (файлы и SHA256 после правок). `REPORT.md` в таблицу
   не включён — самоссылка на хеш меняла бы файл.

Сводка «было → стало»:

| Что | Было | Стало | Где |
|---|---|---|---|
| SECVID_TRUST_CNTL | `0x03D3C000` | `0x03D3D000` | `05`, `PLAN`, `README`, `REPORT` |
| GMU CBCR gate | bit0 трактовался как halt, bit31 не учитывался | bit0 = ENABLE, bit31 = CLK_OFF; зелёный gate: bit0=1 **и** bit31=0 | `02`, `04`, `README`, `PLAN`, `REPORT` |
| Опция чтения | `!dd /p` | `!dd /uc` (uncached) | `checks\01..05` |
| Check 2 | один файл со всеми регистрами | `02a` — только `0x03D9106C`; `02` — остальные GPUCC | `checks`, `README`, `PLAN` |
| Gate | текстовая оговорка | STOP-первая строка + шаги оператору в `02/03/04/05` | `checks` |
| TBU status | трактовался как ready при 1 | сырое значение; 1 может значить «ECATS busy» (ГИПОТЕЗА) | `03`, `README`, `PLAN`, `REPORT` |

## 5. Что именно проверяет пакет

### Check 1 — QFPROM speed-bin

* Адрес `0x00784198`; байт `0x0078419B` = старший байт слова; bin = `(value >> 29) & 7`.
* `DT:8305-8307` — ячейка `gpu_speed_bin@419b`, `bits = <5 3>`.
* `DT:38366/38372` — bin 0, max 587 МГц; `DT:38454/38460` — bin 1, max 670 МГц.
* `adreno.c:1334-1363` — ядро читает `speed_bin` через nvmem cell.
* Безопасность: QFPROM вне GPU-доменов, в DT нет supply (`DT:8291-8296`).

### Check 2 — GPUCC / CX-GX GDSC

* `0x03D9106C` — CX GDSCR; `PWR_ON` = bit31, `SW_COLLAPSE` = bit0
  (`gdsc-regulator.c:27,33`); KGSL проверяет именно bit31 (`adreno_a6xx_gmu.c:841-847`).
  Читается **первым и отдельным запуском** — `checks\02a-gdsc-first.txt`; только этот адрес.
* `0x03D91540` — hw-ctrl статус CX GDSC; GDSC-драйвер poll'ит его, если задан `hw_ctrl`
  (`gdsc-regulator.c:107-114`; `DT:3982-3986`). Читается в `02` после зелёного 02a.
* `0x03D9100C` — GX GDSCR; `0x03D91508` — `GX_DOMAIN_MISC`, bit0 = GMEM clamp
  (`adreno_a6xx_gmu.c:442-445`).
* `0x03D91098` — `GPU_CC_CX_GMU_CLK` CBCR, byte offset `0x1098`
  (`gpucc-kona.c:172-177`): bit0 — ENABLE (`enable_mask BIT(0)`), bit31 — CLK_OFF
  (`clk-branch.c:47,58-67`). Правильный зелёный gate: bit0 == 1 **и** bit31 == 0.
* Это gate: без CX bit31=1 нельзя идти в SMMU/GMU/RSCC; без GX bit31=1 и clamp=0 нельзя
  идти в GPU core. **ГИПОТЕЗА:** GPUCC читается без включённых `gcc_gpu_cfg_ahb_clk`
  при выключенном CX (`gcc-kona.c:1984-1994`: в Linux клок `CLK_IS_CRITICAL`; поведение
  Windows неизвестно).

### Check 3 — SMMU gfx

* `0x03DA0000` — `sCR0`, `CLIENTPD` bit0 (`arm-smmu-regs.h:26-27`).
* `0x03DA0020..0x03DA002C` — `ID0..ID3` (`arm-smmu-regs.h:48-51`); для stage-2
  ориентир — `S2TS` bit29 и `SMS` bit27 (`:61-64`, гипотеза о конкретном значении).
* `0x03DC2000` — TCU, `0x03DC2200/0x03DC2208` — TBU0/1 status (`DT:11778,11799,11807`).
* TBU status — сырое значение; точная семантика **не доказана** (**ГИПОТЕЗА**):
  `arm-smmu.c:6014-6016` поллит `val == 0x1` перед взятием ECATS-lock и пишет
  «ECATS hw busy!» только по таймауту. Это не доказывает, что 1 = idle/ready:
  1 может означать «ECATS busy» или иное состояние; битовое описание в исходнике
  отсутствует.
* SMMU `vdd-supply = gpu_cx_gdsc` (`DT:11789`), клоки GCC/GPUCC (`DT:11790-11791`), поэтому
  чтение только после CX gate.

### Check 4 — GMU / RSCC

* `0x03D7E000` `CM3_SYSRESET`, `0x03D7E070` `CM3_FW_INIT_RESULT`,
  `0x03D7E600` `HFI_CTRL_STATUS` — `a6xx_reg.h:1003,1008,1045`; физические адреса —
  `offsetwords << 2`.
* Успех FW: `(val & 0x1FF) == 0x100`, таймаут 100 мс (`adreno_a6xx_gmu.c:366-367,391-393`).
* Breadcrumb при зависании: DTCM `+0x3FDC` → `0x03D74FDC` (`a6xx_reg.h:991`,
  `adreno_a6xx_gmu.c:400-402`).
* `0x03DE0010` `RSC_STATUS0_DRV0`: bit24 пишется драйвером (SDE clock gating off,
  `adreno_a6xx_gmu.c:81`), bit16 poll'ится при power-off (`:503-507`);
  `0x03DE0404` `RSCC_SEQ_BUSY` = 0 idle (`a6xx_reg.h:1130`).
* GMU `vddcx = gpu_cx_gdsc` (`DT:38869`), клоки `DT:38871-38872`.

### Check 5 — GPU core / GX

* `0x03D00840` `RBBM_STATUS` — `a6xx_reg.h:123`, биты busy — `a6xx.xml.h:506-530`.
* `0x03D3D000` `RBBM_SECVID_TRUST_CNTL` — `a6xx_reg.h:430` (`0xF400`; `0xF400 << 2 =
  0x3D000`, база `0x03D00000` → `0x03D3D000`); GPU стартует в secure,
  драйвер пишет 0 для unsecure (`adreno.c:1965-1970`); точное значение 1 — гипотеза.
* `0x03D0F114` `GBIF_HALT` — `a6xx_reg.h:885`; драйвер пишет 0 перед стартом GMU
  (`adreno_a6xx_gmu.c:380-381`).
* `0x03D02020` `CP_SQE_CNTL` — `a6xx_reg.h:52`; драйвер пишет 1, чтобы снять SQE_HALT
  (`adreno_a6xx.c:894-895`).
* `0x03D020C0` `CP_SQE_INSTR_BASE_LO/HI` — `a6xx_reg.h:58-59`; адрес SQE FW
  (`adreno_a6xx.c:887-892`).
* GPU core `vdd = gpu_gx_gdsc` (`DT:38281`) — чтение только после GX gate.

## 6. Безопасность: что и почему можно/нельзя читать

| Блок | Зависимость | Можно при выключенном домене? | Как обойдено |
|---|---|---|---|
| QFPROM `0x00784198` | вне GPU-доменов | Да (ФАКТ по DT; always-on — ГИПОТЕЗА) | отдельный check 1 |
| GPUCC `0x03D9xxxx` | CX rail (`DT:3729`), не выход CX GDSC; **ГИПОТЕЗА:** читается без `gcc_gpu_cfg_ahb_clk` при выключенном CX (`gcc-kona.c:1984-1994`) | Да (ГИПОТЕЗА) | 02a читает только `0x03D9106C`; при all-FF — STOP |
| SMMU `0x03DAxxxx`, `0x03DC2xxx` | `gpu_cx_gdsc` + GCC-клоки | Нет | только после CX bit31=1 |
| GMU `0x03D7Exxx`, `0x03D74FDC` | `gpu_cx_gdsc` + GMU-клоки | Нет | после CX bit31=1 и GMU CBCR bit0=1 **и** bit31=0 |
| RSCC `0x03DExxxx` | CX-домен (консервативно) | Нет | после CX bit31=1 |
| GPU core `0x03D0xxxx`/`0x03D3Dxxx` | `gpu_gx_gdsc` | Нет | после GX bit31=1 и clamp bit0=0 |

Правила в `README.md` §4/§6: одна проверка на загрузку, gate перед 3/4/5, никаких записей,
`0xFFFFFFFF` для GPU-регистров = нет ответа (для QFPROM — отдельная трактовка).

## 7. Статические блокеры Windows (для контекста, не правились)

| Блокер | Факт |
|---|---|
| `GPU0._HID = QCOM2536`, QCDX ждёт `QCOM253A` | `DSDT:14832`; `qcdx8250.inf:158`; `qccamjpege8250.inf:48` |
| `PEP0._HID = QCOM2517`, qcpep ждёт `QCOM2519` | `DSDT:1152`; `qcpep.wd8250.inf:33` |
| `MMU1._STA = 0`, окно не покрывает TCU | `DSDT:14753-14766`, `:14773-14774` |
| Нет SMMU global IRQ 704/705 | `DT:11792`; `DSDT:14776-14807` |
| Нет `SMMUID/SMMUINTERFACEID/SMMUCount/SHAREDSMMU` | поиск по `DSDT` — 0 совпадений |
| UEFI GPU map — адреса SM8150 | `MemoryMapLib.c:35-36` |
| `_DSD` имена есть, но на `QCOM2536` | `DSDT:14953-15004` |

Эти факты объясняют, почему «чистый старт» может упереться в CX=0 или GX=0 ещё до QCDX;
именно поэтому check 2 — gate.

## 8. Что не проверено (важно)

1. **Реальные значения регистров не сняты.** kd/ssh/adb/fastboot запрещены, поэтому все
   runtime-значения в `checks\` — ожидания, а не измерения.
2. **Безопасность чтения GPUCC при выключенном CX GDSC** — ГИПОТЕЗА. Обоснование: GPUCC
   питается от CX-рейла (`DT:3729`), GDSC-статусы читаются драйвером при поллинге.
   **Отдельная ГИПОТЕЗА:** GPUCC читается без включённых `gcc_gpu_cfg_ahb_clk` при
   выключенном CX (`gcc-kona.c:1984-1994`: в Linux клок `CLK_IS_CRITICAL`; что с ним
   делает Windows — неизвестно). Если на конкретной плате GPUCC обесточивается, 02a может
   зависнуть; это выяснится первым же чтением `0x03D9106C`.
3. **Точное значение SMMU ID0** не предсказано: в пакете критерий «не 0 / не all-ones +
   стабильность», а биты S2TS/SMS — гипотеза.
4. **Семантика TBU status** — ГИПОТЕЗА: `arm-smmu.c:6014-6016` поллит `val == 0x1` перед
   ECATS-lock и пишет «ECATS hw busy!» только по таймауту; это не доказывает, что
   1 = idle/ready. 1 может означать «ECATS busy»/иное состояние; значение записывается
   сырым и не трактуется как гарантия «SMMU жив».
5. **`SECVID_TRUST_CNTL == 1`** — гипотеза; факт только то, что драйвер пишет 0 для
   unsecure и что GPU стартует secure.
6. **DSDT v7** — срез проекта; если на планшете другой DSDT/образ, статические блокеры
   могут отличаться. Runtime-проверки от этого не зависят.
7. **Контракт QCDX** (имена `_DSD`, `SMMUID`, поведение PEP) частично взят из `MERGE` и
   декомпиляции; в этом пакете он не проверялся.
8. **GX поднимает GMU** — в ядре это комментарий-«assumption» (`adreno_a6xx_gmu.c:1256-1259`),
   поэтому в PLAN это ГИПОТЕЗА, а факт — только то, что AP в boot-пути GX не включает.
9. **RSCC при выключенном CX** — консервативно считаем недоступным; возможно, RSC always-on.
10. **PDC** в пять проверок не включён; адреса `0x0B294500/0x0B294520` исправлены, но
    runtime не снимается.

Полярность `0x03D91098` — уже **не гипотеза**: `gpucc-kona.c:173,177` задаёт
`enable_reg = 0x1098` / `enable_mask = BIT(0)` (bit0 = ENABLE), а `clk-branch.c:47,58-67` —
`BRANCH_CLK_OFF = BIT(31)` (bit31 = 1 → клок выключен). Зелёный gate: bit0 = 1 **и** bit31 = 0.

## 9. Манифест файлов (SHA256)

Каталог не является git-репозиторием, поэтому «diff» — это список созданных файлов и их
хеши. Все файлы созданы с нуля в `C:\elish-pc\work\dev\gpu-clean`.

| Файл | Размер, байт | SHA256 |
|---|---:|---|
| `checks\01-qfprom-speedbin.txt` | 1470 | `C707AA7FACFD1509CAEFA31C9C5CE5109D03F2656190CC4DE3569EF3C11B3AEA` |
| `checks\02a-gdsc-first.txt` | 2377 | `928E0A0BE52C7A54740DF679E47237DE9994DE4DE6F898498B0F5B3F4B136D1F` |
| `checks\02-gpucc-gdsc.txt` | 3559 | `E5B7BD5D03044EC46E8CD621F3C1D39DF78918ABD9A3112A489E01E705DEE19B` |
| `checks\03-smmu-gfx.txt` | 3813 | `E817728C6193780925CA78EEBDE6F1A4C7B7241C2E094BC8823A7FCC28FAE5AD` |
| `checks\04-gmu-rscc.txt` | 3733 | `E40376CB1A32F4E52594E663CAF90496F25DD4C87530DEE83B35E08AEEE74757` |
| `checks\05-gpu-core-gx.txt` | 3770 | `DCAFCC5227F93935DB71F4DA554348D60E247A06F9C0FB8C9169F93EB275202D` |
| `PLAN.md` | 34585 | `A5F2F2896045911152C42621A61E10928A8D6212730E5228E35E288DE72B937E` |
| `README.md` | 16293 | `59809EBB2DAF5F9DC5B0019A488D699B5374EFB64E2BE7278DD4D9DD33486CE4` |

`REPORT.md` в таблицу не включён (самоссылка на хеш меняла бы файл).

## 10. Соблюдение ограничений

* Писал только в `C:\elish-pc\work\dev\gpu-clean`.
* Не использовал ssh/scp/adb/fastboot/kd, не писал в `C:\kd\in.txt`, не трогал `secrets\`,
  не подписывал, не ставил пакеты, не выходил в веб.
* Не менял ACPI/INF/UEFI/драйверы/прошивки и не делал никаких записей в регистры.
* Все проверки — `!dd /uc` (физическое чтение без кэша) по адресам, выведенным из DT/ядра.
