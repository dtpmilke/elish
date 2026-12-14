# REPORT — elishgpu.sys (WDM, ARM64, ROOT\ELISHGPU, read-only gated GPU MMIO)

Дата: 2026-11-06 (раунд 2 — 2026-11-07). Рабочий каталог:
`C:\elish-pc\work\dev\elishgpu`.
Статус: **собрано, статически проверено; на железе не запускалось** (см. §7, §10).

---

## 1. Что сделано

Написан новый WDM-драйвер `elishgpu.sys` для Windows ARM64 26100.4343/4349:

- root-enumerated `ROOT\ELISHGPU`, demand-start, INF + registry-install helper;
- **только чтение** MMIO GPU SM8250: ни одной записи в регистры, ни одного
  `WRITE_REGISTER_*`, ни одного store через отображённое окно;
- три этапа с gate'ами:
  - **A** (всегда): QFPROM speed-bin, GPUCC CX GDSCR (ровно одно чтение),
    `gpu_cc_ahb` CBCR (только при CX on), SMMU sCR0/ID0..3 — SMMU только
    после CX bit31==1 **и** AHB bit0==1/bit31==0;
  - **B** (`StageB=1`, по умолчанию 0): остальные регистры GPUCC;
  - **C** (`StageC=1`, по умолчанию 0): RSCC, GMU, GPU core — только после
    GX on + GMEM clamp released + GMU clock on + GX GMU clock on;
- Guard как в `elishobs`: `Guard=1` + `ZwFlushKey` перед первым чтением;
  при `Guard=1` на старте — ни одного MMIO-чтения; `Guard=0` только после
  нормального завершения этапа; перед B/C — повторный `Guard=1`;
- version gate: build 26100, UBR 4343/4349 (как в `elishnt`);
- один снимок за Start (`OneShot`), без потоков, таймеров, DPC и IOCTL;
- один текстовый блок в `\SystemRoot\elishgpu.log` за Start
  (`FILE_WRITE_TO_END_OF_FILE`, `FILE_WRITE_THROUGH`);
- значения — в `HKLM\SYSTEM\CurrentControlSet\Services\elishgpu\Snap`;
- каждый регистр — через `MmMapIoSpaceEx(PAGE_READONLY|PAGE_NOCACHE)`
  минимальным окном (page-aligned), сразу `MmUnmapIoSpace`;
- allowlist: каждое чтение проверяется по таблице `(Pa, Len)` до маппинга;
- каждое чтение — `READ_REGISTER_ULONG` в `__try/__except`.

Артефакты:

| Файл | Назначение |
|---|---|
| `src\elishgpu.c` | исходник драйвера, 1693 строки |
| `build-elishgpu.ps1` | сборка clang-cl + lld-link (WDK 10.0.28000.2526) |
| `out\elishgpu.unsigned.sys` | ARM64 WDM, 74752 байта, без подписи |
| `out\sha1`, `sha1` | SHA1 sys/source/build |
| `out\pe.txt` | PE machine/subsystem/imports |
| `out\disasm.txt` | дизассемблер для доказательства read-only MMIO |
| `elishgpu.inf` | INF, `ROOT\ELISHGPU`, StartType=3 |
| `elishgpu_system.cmd` | создание/удаление Enum-узла от SYSTEM; Guard не трогает |
| `INSTALL.md` | установка, поэтапный запуск, откат, чтение |
| `REPORT.md` | этот отчёт |

---

## 2. Сборка и PE — ФАКТ

Команда: `powershell -NoProfile -ExecutionPolicy Bypass -File .\build-elishgpu.ps1`.

`build.log` (хвост, раунд 2):

```
SYS: 74752 bytes
SHA1 SYS:    ACED56145C854B99A9921512500AAF2A631670F2
SHA1 source: A297120B4222BD589AE31E8E0CB068444E92EB35
SHA1 build:  047F4BA66216460646EA543D6A3DAEA7E751F2D5
```

`out\pe.txt`:

- `out\pe.txt:7` — `Machine: IMAGE_FILE_MACHINE_ARM64 (0xAA64)`;
- `out\pe.txt:40` — `Subsystem: IMAGE_SUBSYSTEM_NATIVE (0x1)`;
- `out\pe.txt:61` — `CertificateTableSize: 0x0` (файл не подписан, как и
  требуется: подпись — координатор);
- импорты — только `ntoskrnl.exe` (`out\pe.txt:106`; в списке нет
  `WRITE_REGISTER_*`, `WRITE_PORT_*`, `MmMapIoSpace` с записью и т.п.);
  ключевые:
  `MmMapIoSpaceEx`, `MmUnmapIoSpace`, `READ_REGISTER_ULONG` (внутренняя
  обёртка), `ZwCreateFile`, `ZwWriteFile`, `ZwSetValueKey`, `RtlGetVersion`,
  `__C_specific_handler`.

Дизассемблер (`out\disasm.txt`, `llvm-objdump -d`, пересобран в раунде 2):

- `0x140003430` — `mov w2,#0x202` (`PAGE_READONLY|PAGE_NOCACHE`) перед
  вызовом `MmMapIoSpaceEx` (`out\disasm.txt:2323`); такие же `0x202` —
  во всех инлайн-копиях `MmioRead`;
- `0x140010ed0` — тело `READ_REGISTER_ULONG`: `dsb sy; ldr w0,[x8]; ret`,
  **только загрузка**, без store в MMIO (`out\disasm.txt:16315-16318`);
- в `MmioRead` после чтения идут `str w0,[x19]` — это запись в выходной
  буфер `Out`, не в отображённое окно.

Поиск по исходнику: `WRITE_REGISTER|WRITE_PORT|__stlr|str w` — совпадений нет
(кроме слова `WRITE_REGISTER_*` в комментарии). Это ФАКТ статической проверки,
не заменяет runtime-проверку.

---

## 3. Адреса и источники (каждый — с ссылкой)

Все адреса взяты из `C:\elish-pc\work\dev\gpu-clean\PLAN.md`,
`checks\*.txt` и указанных файлов ядра; ничего не придумано. В
`src\elishgpu.c:112-139` те же адреса записаны макросами с комментариями.

| # | Регистр | PA | Размер | Этап | Источник (ФАКТ) |
|---|---|---:|---:|---|---|
| 1 | QFPROM speed-bin | `0x00784198` | 4 | A | `PLAN.md:80`, `PLAN.md:280-283`, `checks\01-qfprom-speedbin.txt:14-21` |
| 2 | GPUCC CX GDSCR | `0x03D9106C` | 4 | A (одно чтение) | `PLAN.md:73` (`0x2441B<<2`), `checks\02a-gdsc-first.txt:22,27` |
| 3 | SMMU sCR0 | `0x03DA0000` | 4 | A (после CX) | `PLAN.md:86`, `checks\03-smmu-gfx.txt:26-27` |
| 4 | SMMU ID0..ID3 | `0x03DA0020` | 16 | A (после CX) | `PLAN.md:87`, `checks\03-smmu-gfx.txt:32` |
| 5 | GPUCC CX hw-ctrl status | `0x03D91540` | 4 | B | `checks\02-gpucc-gdsc.txt:30,33`, `PLAN.md:150` |
| 6 | GPUCC GX GDSCR | `0x03D9100C` | 4 | B / C-gate | `PLAN.md:74` (`0x24403<<2`), `checks\02:36,38` |
| 7 | GPUCC GX_DOMAIN_MISC | `0x03D91508` | 4 | B / C-gate | `PLAN.md:75` (`0x24542<<2`), `checks\02:41,44` |
| 8 | GPUCC CX_GMU_CLK CBCR | `0x03D91098` | 4 | B / C-gate | `PLAN.md:82`, `checks\02:47,54` |
| 9 | RSCC RSC_STATUS0_DRV0 | `0x03DE0010` | 4 | C | `PLAN.md:71`, `checks\04:30,34` |
| 10 | RSCC SEQ_BUSY_DRV0 | `0x03DE0404` | 4 | C | `PLAN.md:72`, `checks\04:37,39` |
| 11 | GMU CM3_SYSRESET | `0x03D7E000` | 4 | C | `PLAN.md:67`, `checks\04:42,45` |
| 12 | GMU CM3_FW_INIT_RESULT | `0x03D7E070` | 4 | C | `PLAN.md:68`, `checks\04:48,51` |
| 13 | GMU HFI_CTRL_STATUS | `0x03D7E600` | 4 | C | `PLAN.md:69`, `checks\04:54,56` |
| 14 | GMU breadcrumb (DTCM) | `0x03D73FDC` | 4 | C, условно | `PLAN.md:70` (значение раунда 2; см. §13.1 о расхождении с арифметикой ядра), `checks\04:59-62` |
| 15 | GPU RBBM_STATUS | `0x03D00840` | 4 | C | `PLAN.md:76`, `checks\05:29,32` |
| 16 | GPU RBBM_SECVID_TRUST_CNTL | `0x03D3D000` | 4 | C | `PLAN.md:77`, `checks\05:35,39` |
| 17 | GPU GBIF_HALT | `0x03D0F114` | 4 | C | `PLAN.md:79`, `checks\05:42,45` |
| 18 | GPU CP_SQE_CNTL | `0x03D02020` | 4 | C | `PLAN.md:78`, `checks\05:48,51` |
| 19 | GPU CP_SQE_INSTR_BASE_LO/HI | `0x03D020C0` | 8 | C | `checks\05:54,57` |
| 20 | GPUCC `gpu_cc_ahb` CBCR | `0x03D91078` | 4 | A (SMMU sub-gate) | `PLAN.md:83`, `gpucc-kona.c:132-144` (byte 0x1078), `clk-branch.c:47,52-68`, база GPUCC `DT:3725` (`0x3d90000`) |
| 21 | GPUCC `gpu_cc_gx_gmu_clk` CBCR | `0x03D91064` | 4 | C-gate | `PLAN.md:85`, `gpucc-kona.c:280-296` (byte 0x1064), `clk-branch.c:47,52-68`; `gpu_cc_gx_gfx3d_clk` в kona-ядре отсутствует |

Allowlist — `src\elishgpu.c:148-170` (21 диапазон); проверка `AllowContains` —
`src\elishgpu.c:549-573`; маппинг/чтение — `src\elishgpu.c:575-606`.
Каждое окно — отдельный `MmMapIoSpaceEx` и немедленный `MmUnmapIoSpace`;
размер окна — одна страница (минимальная единица маппинга), чтение — только
по точному PA из allowlist.

---

## 4. Логика этапов и gate

### Stage A — `src\elishgpu.c:704-851`

1. QFPROM `0x00784198`: `speedbin=(v>>29)&7`
   (`checks\01:17`; `PLAN.md:280-283`). `0xFFFFFFFF` — пустой fuse, не
   «шина умерла» (`checks\01:18`).
2. CX GDSCR `0x03D9106C` — **ровно одно чтение**. `0xFFFFFFFF` → `CxNoResp`,
   SMMU и B/C не читаются. Иначе `bit31=PWR_ON`, `bit0=SW_COLLAPSE`
   (`checks\02a:22-24`).
3. `gpu_cc_ahb` CBCR `0x03D91078` — **только если CX on**. `bit0=ENABLE`,
   `bit31=CLK_OFF` (`gpucc-kona.c:132-144`, `clk-branch.c:47,52-68`).
   `AhbClk_GateOk=1` только при `bit0==1 && bit31==0`.
4. SMMU — **только если CX on И `AhbClk_GateOk==1`**:
   sCR0 `0x03DA0000`, затем ID0..3 `0x03DA0020` (4 слова). Если sCR0
   `0xFFFFFFFF` — ID не читаются (не «долбить» блок без ответа).
   `Smmu_Valid=1`, если ID0/ID1 не нулевые (по `checks\03:62-65`).
   При закрытом AHB gate SMMU не читается, в лог — ровно
   `gate closed: gpu_cc_ahb clock off` (`src:1194-1195`).

### Stage B — `src\elishgpu.c:854-967`

Вход: `StageB=1`, Stage A done, CX on. Перед чтением — `Arm()` (Guard=1 +
flush). Читает `0x03D91540`, `0x03D9100C`, `0x03D91508`, `0x03D91098`.
Первый `0xFFFFFFFF` — стоп, `reason=no_response`, Guard снимается.
Вычисляет:
`GxGateOk = Gx.bit31 && !GxMisc.bit0`,
`GmuGateOk = GmuClk.bit0 && !GmuClk.bit31`,
`C_GateOk = GxGateOk && GmuGateOk` (предварительная оценка; Stage C
добавляет к ней GX GMU clock).

### Stage C — `src\elishgpu.c:969-1146`

Вход: `StageC=1`, `StageB=0` (иначе `R_BOTH`), A done, CX on, Guard не stuck.

1. `Arm()`.
2. Перечитывает **четыре входа gate** (`0x03D9100C`, `0x03D91508`,
   `0x03D91098`, `0x03D91064`) — это GPUCC-слова, безопасные при CX on; C
   должен принять решение в этой же загрузке, а не брать значения из прошлой.
3. Если gate не зелёный — `gate closed: stageC gx_off|gmem_clamp_set|
   gx_clock_off|gmu_clock_off`, тело C **не читается**.
4. Если зелёный — RSCC (2 слова), GMU (3 слова), GPU core (4 слова + 2 слова
   SQE base), breadcrumb `0x03D73FDC` (только при `SYSRESET==0 && FW_INIT==0`).
   Первый `0xFFFFFFFF` — стоп и снятие Guard.

### Guard — `src\elishgpu.c:468-492`, `1333-1537`

- `Arm()`: `Guard=1` + `ZwFlushKey`; при ошибке — ни одного MMIO-чтения.
- `Guard=1` на старте: выход без чтений, `STATUS_DEVICE_CONFIGURATION_ERROR`,
  запись в лог `# elishgpu guard=1 blocked...`.
- `Guard` **нечитаем/неверного типа** (не `STATUS_OBJECT_NAME_NOT_FOUND`) —
  трактуется как `Guard=1` (fail closed): `RegGetDwordEx` возвращает
  `REGVALUE_BAD`, `Snap_GuardRead=2`, MMIO не выполняется (`src:394-422`,
  `1453-1467`).
- `Disarm()`: `Guard=0`; при ошибке `GuardStuck=1`, `Stop()` не сбрасывает.
- Read/map failure в этапе: `GuardStuck=1`, Guard остаётся 1, `Stop()` не
  сбрасывает. Это и есть «следующий boot не трогает MMIO».

---

## 5. Почему gate предотвращает hung bus

`PLAN.md:198-212` прямо делит блоки по питанию:

- QFPROM `0x00784198` — вне GPU-доменов, supply в DT нет (`PLAN.md:206`);
- GPUCC/GDSC `0x03D9106C` — на рейле `vdd_cx`, а не на выходе CX GDSC;
  чтение GDSCR — первый шаг, гипотеза always-on (`PLAN.md:207`);
- SMMU `0x03DA0000` — `vdd-supply = gpu_cx_gdsc` (`PLAN.md:208`,
  DT:11789), поэтому **нельзя** читать при CX off; дополнительно требуется
  `gpu_cc_ahb` CBCR `0x03D91078` bit0=1/bit31=0 (раунд 2);
- GMU CSR/TCM — `vddcx = gpu_cx_gdsc` + GMU-клоки (`PLAN.md:209`), поэтому
  нужен CX on **и** GMU CBCR bit0=1/bit31=0;
- RSCC — в CX-домене (`PLAN.md:210`), консервативно после CX on;
- GPU core (GX) — `vdd = gpu_gx_gdsc` (`PLAN.md:211`), нужен GX bit31=1,
  clamp bit0=0 и (раунд 2) GX GMU CBCR `0x03D91064` bit0=1/bit31=0.

Драйвер реализует ровно эту лестницу:

```
QFPROM + CX GDSCR (always)
        |
        +-- CX bit31 != 1 / 0xFFFFFFFF --> SMMU не читать, B/C не читать
        |
        +-- CX on --> gpu_cc_ahb 0x03D91078 (bit0=1 && bit31=0?)
                       |
                       +-- no --> SMMU не читать ("gpu_cc_ahb clock off")
                       |
                       +-- yes -> SMMU sCR0/ID
                                   |
                                   +-- StageB=1 --> GPUCC (B)
                                   |
                                   +-- StageC=1 --> C-gate (GX/clamp/GMU/GX-GMU)
                                                      |
                                                      +-- red --> C body не читать
                                                      +-- green -> RSCC/GMU/GX
```

Это не доказывает безопасность (гипотеза о always-on GPUCC остаётся
гипотезой), но исключает заведомо известные опасные комбинации: SMMU без CX
или без AHB-клока, GMU без GMU-клока, GX-ядро без GX-домена. Любой
`0xFFFFFFFF` трактуется как «нет ответа» и останавливает этап, а не как
значение.

---

## 6. Соответствие заданию

| Требование | Как выполнено |
|---|---|
| WDM ARM64, ROOT\ELISHGPU, demand-start | `elishgpu.inf`, `StartType=3`; `DriverEntry`/`AddDevice`/PnP |
| Только чтение MMIO | нет `WRITE_REGISTER_*`; `MmioRead` только `READ_REGISTER_ULONG`; PE imports |
| Этап A: QFPROM, CX, AHB gate, SMMU ID/sCR0 | `StageA`, `src:704`; CX — один вызов `src:731`; AHB — `src:769`; SMMU — `src:811+` |
| Этап B только при CX on | `StageB`, `src:861` |
| Этап C только при GX on + GMU + GX GMU gate | `StageC`, `src:1076-1081` |
| Каждый этап — только после зелёного gate, иначе «gate closed» | `StageB/StageC` + лог `src:1195`, `1201`, `1225` |
| Allowlist + проверка диапазона | `gAllow` `src:148`, `AllowContains` `src:549` |
| Своё окно минимального размера, сразу unmap | `MmioRead` `src:575-606` |
| Guard=1 + flush перед первым чтением | `Arm` `src:468-477`, `GuardSet` `src:456-466` |
| Guard=1 → выход без чтений | `Start` `src:1445-1474` |
| Guard нечитаем/неверный тип → Guard=1 | `RegGetDwordEx` `src:394-422`, `Start` `src:1453-1467` |
| Guard=0 только после успешного A | `src:1503-1507` |
| StageB/StageC по умолчанию 0, отдельно, перед этапом Guard=1 | `src:1429-1443`, `StageB/StageC` `Arm` |
| Версия 26100 UBR 4343/4349 | `ReadVersion` `src:531-545` |
| `__try/__except` | `MmioRead` `src:596-601` |
| Один снимок за Start, без потоков | Start один раз; нет `PsCreateSystemThread`, `KeSetTimer`, DPC |
| Одна текстовая запись в `\SystemRoot\elishgpu.log` | `LogAppend` `src:651-699`, один вызов на Start |
| Значения в `Services\elishgpu\Snap` | `WriteMeta` `src:1331`, `WD/WQ/WB` |
| `out\elishgpu.unsigned.sys`, sha1, INF, cmd, INSTALL, REPORT | все файлы в каталоге |

---

## 7. Что проверено (ФАКТ) и что нет (ГИПОТЕЗА)

### ФАКТ

1. Сборка проходит: `build.log`, clang exit 0, lld-link exit 0.
2. PE: ARM64, native subsystem, сертификата нет (`out\pe.txt:7,40,61`).
3. Импорты — только `ntoskrnl.exe`, без write-регистровых API
   (`out\pe.txt`).
4. `MmMapIoSpaceEx` вызывается с `0x202` (`PAGE_READONLY|PAGE_NOCACHE`)
   (`out\disasm.txt:2323`, `0x140003430`, `w2`).
5. `READ_REGISTER_ULONG` — `dsb sy; ldr w0,[x8]`, без store в MMIO
   (`out\disasm.txt:16315-16318`, `0x140010ed0`).
6. В исходнике нет `WRITE_REGISTER`, `WRITE_PORT`, store через `Va`.
7. Все **21** PA в исходнике совпадают с таблицей `PLAN.md:67-87,150` и
   `checks\01..05`; новые `0x03D91078`/`0x03D91064` — с `PLAN.md:83,85` и
   `gpucc-kona.c:132-144,280-296` (сверено вручную, см. §3 и §13).
8. Allowlist содержит ровно 21 диапазон; `MmioRead` отказывает вне
   allowlist (`src:549-573`).
9. CX GDSCR читается ровно один раз (`src:731`; других `PA_CX_GDSCR` нет).
10. Guard пишется с `ZwFlushKey` (`src:456-477`), B/C армируются отдельно
    (`src:866,985`).
11. Лог пишется через `FILE_WRITE_TO_END_OF_FILE` + `FILE_WRITE_THROUGH`
    (`src:651-699`), как в `elishnt`.
12. `elishgpu_system.cmd` не пишет `Guard` (проверено по файлу).
13. AHB-гейт SMMU скомпилирован: `out\disasm.txt:2612` (`add x0,x0,#0x78`
    после маппинга страницы `0x03D91000`), проверка битов —
    `out\disasm.txt:2636-2639` (`lsr #31`, `and #1`).
14. GX-гейт скомпилирован: `out\disasm.txt:4734-4737` — `mov w0,#0x1064` +
    `movk w0,#0x3d9` → вызов `MmioRead` с PA `0x03D91064`.
15. Новый breadcrumb `0x03D73FDC` — `src:133`; в исходнике нет `0x03D74FDC`
    (grep чист).

### ГИПОТЕЗА / не проверено на железе

1. **Runtime-значения всех регистров** — не снимались: драйвер ARM64, а
   сборка/анализ шли на x64-хосте; установка/kd/ssh/adb запрещены заданием.
2. **QFPROM `0x00784198`** — по `PLAN.md:206` always-on, но на Windows
   `MmMapIoSpaceEx` может не отдать это окно. Тогда Stage A остановится,
   `Snap_StageA=0`, Guard останется 1 (безопасный отказ).
3. **GPUCC при CX off** — `PLAN.md:207` называет это гипотезой
   (`gcc_gpu_cfg_ahb_clk` в Linux `CLK_IS_CRITICAL`, поведение Windows
   неизвестно). Драйвер читает `0x03D9106C` всегда; если гипотеза неверна,
   это единственное «always-on» чтение GPUCC, и оно может быть рискованным.
4. **SMMU ID/смысл битов** — `checks\03:33-36` называет stage-2 ожидания
   гипотезой; TBU/TCU в этом драйвере не читаются вообще.
   Отдельный остаточный риск: SMMU также требует GCC-клоки 38/39
   (`PLAN.md:208`, DT:11790-11791), а gate в `checks\03` — только CX.
   Драйвер добавляет `gpu_cc_ahb`, но GCC-клоки не проверяет; если sCR0
   вернёт `0xFFFFFFFF`, ID не читаются, и это фиксируется как no-response,
   а не как значение.
5. **Семантика TBU** — не используется; `checks\03:46-51` прямо говорит,
   что `0x1` не доказательство ready.
6. **`GX_DOMAIN_MISC` bit0** — трактовка «1=clamp» из `checks\02:42-43`;
   в драйвере это только gate, не запись.
7. **`Gmu CBCR` bit0/bit31** — из `gpucc-kona.c:172-177` и
   `clk-branch.c:47,58-67` (цитаты в `PLAN.md:82`, `checks\02:47-54`).
8. **`FW_INIT_RESULT & 0x1FF == 0x100`** — из `checks\04:48-51`; это
   трактовка, не проверенное на этом экземпляре значение.
9. **`Smmu_Valid`** — эвристика (ID0/ID1 != 0); не доказательство
   работоспособности SMMU.
10. **`gpu_cc_ahb` bit31** — для этой ветки в ядре `halt_check =
    BRANCH_HALT_DELAY` (`gpucc-kona.c:133-134`), то есть Linux не опрашивает
    halt-бит. Трактовка bit31 как CLK_OFF — общая для `clk_branch2_check_halt`
    (`clk-branch.c:47,52-68`), но для AHB она не подтверждена рантаймом.
11. **GX-клок** — в `gpucc-kona.c` нет `gpu_cc_gx_gfx3d_clk`; используется
    единственный GX CBCR `gpu_cc_gx_gmu_clk` (`0x1064`). Это GX-доменный
    GMU-клок, а не доказательство, что gfx3d core clock включён. Гейт
    консервативный; семантика — ГИПОТЕЗА.
12. **Breadcrumb `0x03D73FDC`** — принят по независимой проверке, но
    буквальная арифметика ядра даёт `0x03D74FDC` (см. §13.1). Требует
    подтверждения на железе; при приоритете кода ядра — вернуть `0x03D74FDC`.

---

## 8. Осознанные решения и отклонения

1. **SMMU внутри Stage A, но под двойным sub-gate CX + gpu_cc_ahb.**
   Задание перечисляет SMMU в этапе A («always-on»), но `PLAN.md:208` и
   `checks\03:22-23` прямо говорят: SMMU на `gpu_cx_gdsc`, при CX off чтение
   может повесить шину. Поэтому QFPROM и CX GDSCR читаются всегда, затем
   `gpu_cc_ahb` (только при CX on), а SMMU — только после CX bit31==1 **и**
   AHB bit0==1/bit31==0. Это ужесточение безопасности, а не расширение
   чтения; в логе при закрытом gate пишется `gate closed: smmu cx_off` /
   `cx_noresp` или `gate closed: gpu_cc_ahb clock off`.

2. **Stage C сам перечитывает четыре входа gate.**
   `StageC=1` включается на отдельную загрузку, `StageB=0`; чтобы не тащить
   значения из прошлой загрузки, C читает
   `0x03D9100C/0x03D91508/0x03D91098/0x03D91064` как gate-слова. Это GPUCC,
   а не GMU/RSCC/RBBM; риск тот же, что у B. Тело C (GMU/RSCC/GX) читается
   только после зелёного gate.

3. **B и C взаимоисключающие.**
   «Каждый на отдельную загрузку» реализовано жёстко: при `StageB=1 &&
   StageC=1` B выполняется, C пропускается с
   `gate closed: stageC stageB_and_stageC_both_set`. Это ограничивает
   blast radius одной рискованной загрузки.

4. **QFPROM read/map failure останавливает Stage A.**
   Это консервативно: `A_Done=0`, Guard остаётся 1, B/C не запускаются.
   Оператор разбирает лог и сбрасывает Guard. Альтернатива (продолжить на CX)
   отклонена, чтобы не читать SMMU после уже случившегося сбоя MMIO.

5. **Guard снимается после A, затем снова ставится перед B/C.**
   Это соответствует «Guard=0 только после A» и «перед этапом пишется
   Guard=1»: после A Guard=0; B/C армируют его заново и снимают только после
   нормального завершения. При read/map fail Guard остаётся 1.

6. **`OneShot` = один снимок на Start, а не на пробуждение.**
   Потоков/таймеров нет; после sleep устройство не перезапускается, поэтому
   на пробуждении снимка нет. Новый снимок — `pnputil /restart-device` или
   новая загрузка. Это прямое следствие «один снимок за старт, никаких
   потоков опроса».

7. **IOCTL отсутствует.**
   «Явный запрос» реализован через `Snap=1` + Start (как в `elishobs`), а не
   через IOCTL: IOCTL позволил бы повторные чтения в обход OneShot. Любой
   `IRP_MJ_DEVICE_CONTROL` возвращает `STATUS_INVALID_DEVICE_REQUEST`.

---

## 9. Риски

| Риск | Оценка | Мера |
|---|---|---|
| Чтение SMMU при CX off → hang | высокий | SMMU только после CX bit31==1 (`src:760-767`) |
| Чтение SMMU при выключенном `gpu_cc_ahb` → hang | высокий | SMMU только после AHB bit0=1/bit31=0 (`src:769-811`) |
| Чтение GMU без GMU-клока → hang | высокий | C-gate: CBCR bit0=1, bit31=0 (`src:1076-1082`) |
| Чтение GX при выключенном домене/клоке | высокий | C-gate: GX bit31=1, clamp bit0=0, GX GMU CBCR bit0=1/bit31=0 (`src:1036-1082`) |
| Чтение GPUCC при CX off | средний/гипотеза | CX GDSCR — первое чтение GPUCC; при F/off дальше не идём |
| QFPROM не маппится | средний | безопасный отказ, Guard=1, лог |
| `0xFFFFFFFF` принят за значение | средний | трактуется как no-response и стоп (`ReadReg`, StageA/B/C) |
| Guard нечитаем/неверный тип | средний | fail closed: трактуется как Guard=1 (`src:1453-1467`) |
| Неверная версия ядра | низкий | build/UBR gate до MMIO (`src:531-545`) |
| Зависание между Guard=1 и Guard=0 | средний | Guard остаётся 1, следующий boot без MMIO |
| Подпись/установка | — | вне задачи разработчика; координатор |

**Чего драйвер не делает:** не включает питание/клоки, не сбрасывает GPU, не
пишет в MMIO, не загружает GMU/SQE FW, не настраивает SMMU, не лечит GPU.
Это только наблюдатель.

---

## 10. Как проверить на железе (для координатора)

1. Убедиться: `Guard=0`, `OneShot=1`, `StageB=0`, `StageC=0`.
2. Первый запуск — под kd; `bu nt!MmMapIoSpaceEx`, считать вызовы (A: 5 окон;
   при CX off — 2 окна, AHB и SMMU не читаются; при AHB off — 3 окна,
   SMMU не читается).
3. После старта:
   ```
   type C:\Windows\elishgpu.log
   ```
   Ожидаемо: `stageA: done=1`, `qfprom=0x...`, `cx_gdscr=0x...`,
   `gpu_cc_ahb=0x...`, `smmu: ...` или `gate closed: smmu cx_off` /
   `gate closed: gpu_cc_ahb clock off`.
4. Если CX on — отдельная загрузка `StageB=1, StageC=0`; проверить
   `Gpu_C_Gate_Ok` (предварительная оценка по GX/clamp/GMU).
5. Если `Gpu_C_Gate_Ok=1` — отдельная загрузка `StageB=0, StageC=1`;
   C сам дополнительно требует `0x03D91064` bit0=1/bit31=0
   (`GxGmuGate_Ok`); проверить `StageC_Ran`, `GxGmuClk_*`, `Gmu_*`, `Gpu_*`.
6. При `Guard=1`/`Snap_GuardStuck=1` — не сбрасывать вслепую; сначала
   `!whea`/`!analyze -v`, лог, потом решать.

---

## 11. Исходники / «diff»

Старый GPU-код не использовался как источник истины (по заданию). Новые
файлы созданы с нуля в `C:\elish-pc\work\dev\elishgpu`:

```
build-elishgpu.ps1
elishgpu.inf
elishgpu_system.cmd
INSTALL.md
REPORT.md
src\elishgpu.c
out\elishgpu.unsigned.sys
out\elishgpu.obj
out\elishgpu.map
out\pe.txt
out\disasm.txt
out\sha1 / sha1.txt
build.log
sha1 / sha1.txt
```

Ключевые фрагменты (полный исходник — `src\elishgpu.c`):

```c
/* allowlist, src:148 */
static const GPU_RANGE gAllow[] = {
    { PA_QFPROM, 4 }, { PA_CX_GDSCR, 4 },
    { PA_GPUCC_AHB_CBCR, 4 },              /* round-2 P2 */
    { PA_SMMU_SCR0, 4 }, { PA_SMMU_ID, 16 },
    { PA_CX_HWCTRL, 4 }, { PA_GX_GDSCR, 4 },
    { PA_GX_MISC, 4 }, { PA_GMU_CBCR, 4 },
    { PA_GX_GMU_CBCR, 4 },                 /* round-2 P2 */
    { PA_RSCC_STATUS0, 4 }, { PA_RSCC_SEQBUSY, 4 },
    { PA_GMU_SYSRESET, 4 }, { PA_GMU_FWINIT, 4 },
    { PA_GMU_HFI, 4 }, { PA_GMU_BREADCRUMB, 4 },
    { PA_RBBM_STATUS, 4 }, { PA_RBBM_SECVID, 4 },
    { PA_GBIF_HALT, 4 }, { PA_CP_SQE_CNTL, 4 },
    { PA_CP_SQE_BASE, 8 }
};
```

```c
/* mmio read, src:575 */
Va = MmMapIoSpaceEx(P, MapLen, PAGE_READONLY | PAGE_NOCACHE);
__try {
    for (i = 0; i < Len / 4; i++)
        Out[i] = READ_REGISTER_ULONG((volatile ULONG *)(Va + Off + i * 4));
} __except (EXCEPTION_EXECUTE_HANDLER) { ... }
MmUnmapIoSpace(Va, MapLen);
```

```c
/* stage C gate, src:1058 */
E->GxPwrOn = (E->Gx.V >> 31) & 1;
E->GxClamp = E->GxMisc.V & 1;
E->GmuEnable = E->GmuClk.V & 1;
E->GmuClkOff = (E->GmuClk.V >> 31) & 1;
E->GxGmuEnable = E->GxGmuClk.V & 1;
E->GxGmuClkOff = (E->GxGmuClk.V >> 31) & 1;
E->GxGateOk = (E->GxPwrOn && !E->GxClamp) ? 1 : 0;
E->GmuGateOk = (E->GmuEnable && !E->GmuClkOff) ? 1 : 0;
E->GxGmuGateOk = (E->GxGmuEnable && !E->GxGmuClkOff) ? 1 : 0;
E->C_GateOk = (E->GxGateOk && E->GmuGateOk && E->GxGmuGateOk) ? 1 : 0;
if (!E->C_GateOk) { ... goto disarm; }  /* тело C не читается */
```

---

## 12. Итог

Собран `out\elishgpu.unsigned.sys` (ARM64, 74752 байта, SHA1
`aced56145c854b99a9921512500aaf2a631670f2`), INF, install helper, INSTALL и
REPORT. Драйвер реализует read-only MMIO с allowlist, Guard, version gate и
поэтапными gate'ами A/B/C, без записей в железо и без потоков опроса.
Runtime-значения не снимались: это следующий шаг координатора под kd, по
одному этапу на загрузку.

---

## 13. Правки раунд 2 (2026-11-07)

Внесены правки по независимой проверке P1/P2/P3. Пересобрано, обновлены
`out\elishgpu.unsigned.sys`, `out\pe.txt`, `out\disasm.txt`, `sha1`,
`sha1.txt`, `out\sha1`, `out\sha1.txt`, `build.log`, `out\build.log`.

### 13.1 P1 — breadcrumb `0x03D74FDC` → `0x03D73FDC`

Изменено:

| Место | Было | Стало |
|---|---|---|
| `src\elishgpu.c:133` (`PA_GMU_BREADCRUMB`) | `0x03D74FDCULL` | `0x03D73FDCULL` |
| `src\elishgpu.c:164` (allowlist) | через макрос | через макрос, значение новое |
| `src\elishgpu.c:89` (шапка) | `0x03D74FDC` | `0x03D73FDC` |
| `INSTALL.md:150,199` | `0x03D74FDC` | `0x03D73FDC` |
| `REPORT.md` §3/§4/§12 | `0x03D74FDC` | `0x03D73FDC` (кроме §13.1 и §7 п.12, где описано расхождение) |

Проверка: `grep -i 74FDC` по `src\elishgpu.c` — 0 совпадений.

**ФАКТ (источники):**

- `a6xx_reg.h:991` — `#define A6XX_GMU_CM3_DTCM_START 0x1C400`;
- `adreno_a6xx_gmu.c:397-402` — комментарий «dtcm byte offset 0x3fdc» и
  чтение `A6XX_GMU_CM3_DTCM_START + (0x3fdc >> 2)`;
- `kgsl_gmu_core.c:199-212` — `offsetwords -= gmu2gpu_offset; reg =
  reg_virt + (offsetwords << 2)`;
- `kgsl_gmu.c:1345-1346` — `gmu2gpu_offset = (gmu->reg_phys -
  device->reg_phys) >> 2`;
- `elish.dts:38857-38860` — GMU `reg = <0x3d6a000 0x30000 ...>`;
  GPU base `0x03D00000` (`PLAN.md:57`, DT:38258).

**Расхождение, которое нельзя замолчать (ГИПОТЕЗА/открытый вопрос):**
буквальная арифметика по этим фактам даёт **`0x03D74FDC`**:

```
gmu2gpu_offset = (0x03D6A000 - 0x03D00000) >> 2 = 0x1A800
addr = 0x03D6A000 + ((0x1C400 - 0x1A800 + (0x3FDC >> 2)) << 2)
     = 0x03D6A000 + ((0x1C00 + 0xFF7) << 2)
     = 0x03D6A000 + 0xAFDC = 0x03D74FDC
```

Значение `0x03D73FDC` получается, если `DTCM_START = 0x1C000`
(`0x1C000<<2 = 0x70000`, что в точности совпадает с «байт 0x70000» из
формулировки проверки), а не `0x1C400` (`0x1C400<<2 = 0x71000`, как в
`PLAN.md:70`). То есть проверка, вероятно, использовала `0x1C000` вместо
`0x1C400`; разница — ровно `0x1000`. Драйвер собран с `0x03D73FDC`
**согласно заданию**; если приоритет у буквального кода ядра, правится одна
строка `src\elishgpu.c:133` обратно на `0x03D74FDC`. Это надо подтвердить
на железе/решением координатора; в отчёте значение помечено как принятое по
проверке, а не как доказанное арифметикой.

### 13.2 P2 (этап A) — SMMU только при CX on + `gpu_cc_ahb`

**ФАКТ (источники):**

- `gpucc-kona.c:132-144` — `gpu_cc_ahb_clk`:
  `halt_reg = 0x1078`, `enable_reg = 0x1078`, `enable_mask = BIT(0)`,
  `halt_check = BRANCH_HALT_DELAY`, `flags = CLK_IS_CRITICAL`;
- `clk-branch.c:47` — `BRANCH_CLK_OFF = BIT(31)`;
  `clk-branch.c:52-68` — `clk_branch2_check_halt` проверяет bit31;
  `clk-branch.c:263,306` — это ops `clk_branch2_ops`;
- `elish.dts:3725-3728` — GPUCC `reg = <0x3d90000 0x9000>`, значит
  PA = `0x03D90000 + 0x1078 = 0x03D91078` (`PLAN.md:83`).

**Сделано:**

- макрос `PA_GPUCC_AHB_CBCR 0x03D91078` (`src:118`);
- allowlist `{ PA_GPUCC_AHB_CBCR, 4 }` (`src:151`);
- в Stage A после CX on читается CBCR (`src:769`), вычисляются
  `AhbEnable = V & 1`, `AhbClkOff = (V >> 31) & 1`,
  `AhbGateOk = enable && !clk_off` (`src:796-805`);
- SMMU читается только при `CxOn && AhbGateOk` (`src:760-811`);
- при закрытом gate SMMU не читается, лог содержит ровно
  `gate closed: gpu_cc_ahb clock off` (`src:1194-1195`);
- read failure или `0xFFFFFFFF` AHB — `A_Done=0`, Guard остаётся 1, SMMU не
  читается (`src:769-794`);
- Snap: `AhbClkCbcr_Raw`, `AhbClk_Enable`, `AhbClk_ClkOff`, `AhbClk_GateOk`,
  `Smmu_GateReason`; в лог добавлены `ahb_ok/ahb_en/ahb_clk_off/gpu_cc_ahb`.

**ГИПОТЕЗА:** у `gpu_cc_ahb` `halt_check = BRANCH_HALT_DELAY`, поэтому Linux
не опрашивает halt-бит этой ветки; трактовка bit31 как CLK_OFF — из общего
`clk_branch2_check_halt`, для AHB рантаймом не подтверждена.

**Доказательство сборки:** `out\disasm.txt:2607` — `w2=0x202`; `:2612` —
`add x0,x0,#0x78` после маппинга страницы `0x03D91000`; `:2636-2639` —
`lsr #31`, `and #1`, `cmp` (проверка битов).

### 13.3 P2 (этап C) — GX clock gate

**ФАКТ (источники):**

- в `gpucc-kona.c` **нет** `gpu_cc_gx_gfx3d_clk` (grep по файлу: только
  `GPUCC_GPU_CC_GFX3D_AON_BCR`); ветки `gpu_cc_gx_gfx3d_clk` есть в
  `gpucc-bengal.c`, `gpucc-lagoon.c`, `gpucc-scuba.c`, но не в kona;
- `gpucc-kona.c:280-296` — `gpu_cc_gx_gmu_clk`:
  `halt_reg = 0x1064`, `enable_reg = 0x1064`, `enable_mask = BIT(0)`,
  `halt_check = BRANCH_HALT`;
- PA = `0x03D90000 + 0x1064 = 0x03D91064` (`PLAN.md:85`).

**Сделано (регистр определён надёжно, поэтому C не заблокирован):**

- макрос `PA_GX_GMU_CBCR 0x03D91064` (`src:126`);
- allowlist `{ PA_GX_GMU_CBCR, 4 }` (`src:158`);
- Stage C читает его как четвёртый gate-вход (`src:1042`);
- `GxGmuGateOk = (bit0==1 && bit31==0)`;
- `C_GateOk = GxGateOk && GmuGateOk && GxGmuGateOk` (`src:1058-1063`);
- при красном gate — `gate closed: stageC gx_clock_off`, тело C не читается
  (`src:1076-1081`);
- Snap/лог: `GxGmuClkCbcr_Raw`, `GxGmuClk_Enable`, `GxGmuClk_ClkOff`,
  `GxGmuGate_Ok`, `gxclk_*`.

**ГИПОТЕЗА:** `gpu_cc_gx_gmu_clk` — GX-доменный GMU-клок, а не сам gfx3d core
clock; он используется как единственный доступный GX CBCR в этом ядре.
Гейт консервативный (при выключенном GX GMU-клоке C не читается), но его
достаточность для gfx3d — не доказана.

**Доказательство сборки:** `out\disasm.txt:4734-4737` — `mov w0,#0x1064` +
`movk w0,#0x3d9` → вызов `MmioRead` с PA `0x03D91064`.

### 13.4 P3 — Guard fail closed

**Сделано:**

- новый `RegGetDwordEx` (`src:394-422`) различает три состояния:
  `REGVALUE_OK`, `REGVALUE_MISSING` (только `STATUS_OBJECT_NAME_NOT_FOUND`),
  `REGVALUE_BAD` (любая другая ошибка, не-REG_DWORD, `DataLength != 4`);
- `RegGetDword` для конфигурационных значений остался «OK или default 0»
  (`src:421-423`), поэтому поведение `OneShot/Snap/StageB/StageC` не
  изменилось;
- в `Start` (`src:1453-1467`): `REGVALUE_BAD` **или** `Guard != 0` →
  блокировка, `Snap_GuardBlocked=1`, ни одного MMIO, Code 10;
  только `REGVALUE_MISSING` считается «Guard не выставлен»;
- добавлены `Snap_GuardRead` (0 missing / 1 ok / 2 bad) и
  `Snap_GuardValue`; в guard-лог пишется `guard_read=2 ... (2 means Guard=1)`
  (`src:1292-1294`).

### 13.5 Пересборка и артефакты — ФАКТ

Команда: `powershell -NoProfile -ExecutionPolicy Bypass -File
.\build-elishgpu.ps1`. `clang exit: 0`, `lld-link exit: 0`; 15 warning'ов —
все из заголовков WDK (`arm64_neon.h`, `wdm.h`, `ntddk.h`), из
`elishgpu.c` warning'ов нет.

```
SYS: 74752 bytes
SHA1 SYS:    ACED56145C854B99A9921512500AAF2A631670F2
SHA1 source: A297120B4222BD589AE31E8E0CB068444E92EB35
SHA1 build:  047F4BA66216460646EA543D6A3DAEA7E751F2D5
```

- `out\pe.txt:7` ARM64, `:40` NATIVE, `:61` `CertificateTableSize: 0x0`,
  `:106` единственный импорт-модуль `ntoskrnl.exe`; `WRITE_REGISTER_*` в
  импортах нет.
- `out\disasm.txt:2323` — `w2=0x202` (`PAGE_READONLY|PAGE_NOCACHE`);
  `:16315-16318` — `READ_REGISTER_ULONG`: `dsb sy; ldr w0,[x8]; ret`, store в
  MMIO нет.
- `src\elishgpu.c` — 1693 строки; allowlist — 21 диапазон
  (`src:148-170`).
- `sha1`, `sha1.txt`, `out\sha1`, `out\sha1.txt` перезаписаны build-скриптом;
  `out\pe.txt` перегенерирован `llvm-readobj`; `out\disasm.txt` перегенерирован
  `llvm-objdump -d`.

### 13.6 Что надо поправить вне этого каталога (сам не трогал)

Файлы принадлежат `C:\elish-pc\work\dev\gpu-clean`, запись туда запрещена;
ниже — только список для координатора:

1. `PLAN.md:70` — заменить breadcrumb `0x03D74FDC` на `0x03D73FDC`
   (по заданию). **Осторожно:** в той же строке стоят `<<2 = 0x71000` и
   абсолютный `0x03D71000`, которые соответствуют `DTCM_START=0x1C400`, а
   `0x03D73FDC` соответствует `0x1C000`; без решения по §13.1 строка будет
   несогласованной.
2. `checks\04-gmu-rscc.txt:60` и `:62` — `!dd [uc] 0x03D74FDC L1` →
   `0x03D73FDC` (строка 62 закомментирована `$$`, но содержит тот же адрес).
3. Для полной согласованности, если решение по P1 — `0x03D73FDC`, тот же
   адрес встречается ещё в: `PLAN.md:209,320`, `gpu-clean\REPORT.md:163,191`,
   `gpu-clean\README.md:158`. Это не правилось и в задании не перечислено —
   только зафиксировано grep'ом.

### 13.7 Итог раунда 2

P1 применён (с оговоркой §13.1), P2-A (AHB-гейт SMMU) и P2-C (GX GMU CBCR в
gate C) реализованы, P3 (Guard fail closed) реализован. Сборка проходит,
PE/импорты/read-only-свойства не изменились, allowlist расширен до 21
диапазона. На железе не запускалось; значения и достаточность гейтов —
по-прежнему ГИПОТЕЗА до первого прогона под kd.
