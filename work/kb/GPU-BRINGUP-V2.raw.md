# GPU-BRINGUP-V2 — план поднятия Adreno 650 (elish, SM8250-AC) до GMU/HFI/ZAP/CP и первой отрисовки

**Инструменты команды (фактически использованные):** `read`, `glob`, `grep`, `team_task_create/get/update/list`, `spawn_teammate`, `send_message`, `wait_agent`, `list_agents`. Файлы не создавались и не изменялись; веб не использовался. Один участник (`researcher-clk`) один раз прочитал 3 строки через `pwsh Get-Content` — только чтение, без записи; это нарушение режима, раскрыто ниже.

**Дисциплина и границы.** Всё ниже — план по локальным файлам проекта `C:\elish-pc`. Планшет не трогался, kd/ssh/adb/fastboot не запускались, `C:\kd\in.txt` не писался, секреты не читались. Документ не создавался — он передан этим сообщением.

---

## Оглавление

1. [Резюме и текущее состояние](#1-резюме-и-текущее-состояние)
2. [Метод, источники, ограничения](#2-метод-источники-ограничения)
3. [Хронология: что уже реально работало](#3-хронология-что-уже-реально-работало)
4. [Блокеры в порядке зависимостей](#4-блокеры-в-порядке-зависимостей)
5. [Протокол первой загрузки: одна правка = одна загрузка](#5-протокол-первой-загрузки-одна-правка--одна-загрузка)
6. [Первая отрисовка: definition of done](#6-первая-отрисовка-definition-of-done)
7. [Что готовится на ПК сейчас / что требует планшета](#7-что-готовится-на-пк-сейчас--что-требует-планшета)
8. [Риски для железа и защита](#8-риски-для-железа-и-защита)
9. [Референсы GitHub: oneplus-open-windows и mipad5-woa](#9-референсы-github-oneplus-open-windows-и-mipad5-woa)
10. [Файлы для подготовки](#10-файлы-для-подготовки)
11. [Недоказанное и открытые вопросы](#11-недоказанное-и-открытые-вопросы)
12. [Приложение A: kd-точки](#12-приложение-a-kd-точки)
13. [Приложение B: реестр, загрузка, откат](#13-приложение-b-реестр-загрузка-откат)

---

## 1. Резюме и текущее состояние

**Главное уточнение к постановке.** Цель «GMU стартовал, HFI готов» на этом планшете **уже достигалась**, причём не один раз. Задача V2 — не «включить такт с нуля», а **воспроизвести известный рабочий конфиг** и снять текущий отказ `1e72` (loop2: RBBM не уходит в idle).

**ФАКТ:** GMU boot `w23=1` — `work\runs\gpu-e4-20261105-kd.log:290-291`, `work\runs\gpu-s4a-20261105-kd.log:157-158`, `docs\CHECKPOINT.md:218`.
**ФАКТ:** HFI BW-таблица уходила успешно (`2bcdb0 w0=0`, `ctx+0x15d8=0xb`, `+0x15dc=1`, `+0x15e0=0xa003`, `+0x1860=3`) — `docs\GPU-RUN16-2026-11-04.md:11`; по ring пройдены HFI BW/DCVS/OOB(0,3) — `:20`.
**ФАКТ:** ZAP PAS13 впервые загружен в E4: `LOAD 0 / AUTH 0 / RES 1` — `docs\GPU-RUN-Z2-2026-11-04.md:97-100`, `work\runs\gpu-e4-20261105-kd.log:292-297`, `docs\CHECKPOINT.md:203`.
**ФАКТ:** SQE a650 скопирован (`base 0x18000`), CP-путь дошёл до ожидания — `work\runs\gpu-s4a-20261105-kd.log:170-172`; текущий отказ `1e72`, `RBBM_STATUS=0x800005` — `docs\CHECKPOINT.md:218`.
**ФАКТ:** GPU заморожен с 2026-11-05 20:50 — `docs\CHECKPOINT.md:219`.

| Что | Состояние (ФАКТ) |
|---|---|
| qcdx на диске | s4a, sha256 `1B88C001…`, служба `Start=4` — `docs\CHECKPOINT.md:227` |
| qcpep на диске | LPI-патч `319e01e9` — `docs\CHECKPOINT.md:291,333`; база `1216D3CA`, ICB-групп в нём нет — `work\dev\qcpep-lpi\REPORT.md:13-14` |
| Ключи qcpep | `EnableACPILPIPEP=1`, `DisableSystemLPM=0`, `EnableProcessorManagement=0` — `docs\CHECKPOINT.md:291,333`; `EPM=1` запрещён (BSOD `0x7E`) |
| GFXSUC | E4 `{Res 0x1000, Addr 0x86820000, Align 0x1000}` был оставлен — `docs\CHECKPOINT.md:203`, `docs\GPU-RUN-Z2-2026-11-04.md:97-100`; актуальность ключа надо перечитать |
| Образ | `boot_b = Mu-elish-v8g-zf0-resi14-mem0-ur20.img` (`3c130a93`), DSDT `d2-zf0-ur20` (`f2422b93`) — `docs\CHECKPOINT.md:169-173,190` |
| До старта GPU | CX on `0xF8222000`; GX off+clamp `0x00222001/0x003C0001`; GMU clk off `0x80004220` — `work\runs\sleep-20261106b\elishgpu-B.log:4,7` |
| Наблюдатели | `elishgpu`: `StageB=1`, `StageC=0`, `gate_ran=0`, `reason=disabled` — `work\runs\sleep-20261106b\elishgpu-B.log:3,6,8`; `elishnt` Start=demand — `docs\CHECKPOINT.md:332` |

**Формулировки, которые нельзя использовать** (проверено верификатором):
- «CBCR = D3» — PnP-состояние не измерено; правильно: «GPU без драйвера, CX on, GX off+clamp, GMU clk off».
- «Stage C закрыт gate’ом» — Stage C **выключен конфигом** (`StageC=0`), gate не исполнялся (`gate_ran=0`) — `elishgpu-B.log:3,8`.
- «MMU1._STA=0 — текущий блокер» — в текущем DSDT `_STA` у MMU1 вообще нет; `_STA=0` только в старом 8150-DSDT.
- «CP init строго доказан» — доказано только, что loop1 RPTR не выдал `1e5e`; loop2 упал `1e72`.

---

## 2. Метод, источники, ограничения

**Источники (локальные):** декомпилят `data\xe\elish-gpu\work\qcdxkm8250.c`; DSDT `data\xe\elish-gpu\work\dsl\v8d.dsl` и текущий `work\dev\d2-acpi\d2-zf0-ur20-DSDT.dsl`; SSDT `data\xe\elish-gpu\next\step6\b3\SSDT_ELSHGPU.resi14.asl`; таблица тактов `data\xe\elish-gpu\pep\sm8250_fix_gpu.txt`; ядро Xiaomi `data\share\drv\linux-ref\xiaomi-elish-r-oss\drivers\gpu\msm\{adreno_a6xx_gmu.c,kgsl_gmu.c,adreno_a6xx.c}`; BSP kona `data\share\drv\kona\`; run-логи `work\runs\gpu-*`, `work\kd-audit-run5\live-sender-validation.txt`; `docs\CHECKPOINT.md` (читался `grep`, файл invalid UTF-8 для `read`, номера строк валидны).

**Ограничения.** `CHECKPOINT.md` и часть логов могут быть в смешанной кодировке; факты брались по grep-строкам. Ring s4a локально **не декодирован** — это помечено как НЕДОКАЗУЕМО. `.mbn/.bin/.inf` не читались построчно; их содержимое цитируется по отчётам T2. Веб запрещён, поэтому GitHub-репозитории анализируются только по локальным выпискам `work\kb\github-sources.md`.

---

## 3. Хронология: что уже реально работало

1. **11-04 02:40** — GMU A650 стартует (`v2m-cm3reset`); до этого блокер — ICB-арбитр `state=1` — `docs\CHECKPOINT.md:65,72`.
2. **RUN12–14** — `icb3/GEM/QoS` → init ICB `state=2`, но replay голосов даёт аппаратный сброс — `docs\GPU-RUN13-2026-11-04.md:9,14-17`; `docs\GPU-RUN12-2026-11-04.md:13-17`.
3. **RUN15** — `B2` (пропуск replay) → система жива, `state 2/4` — `docs\GPU-RUN15-2026-11-04.md:6-8`.
4. **RUN16** — HFI BW/DCVS/OOB пройдены, но chip-id `0x4E` → `1183`; ZAP `c0000001`; затем BSOD `0x101` — `docs\GPU-RUN16-2026-11-04.md:11,20-24`.
5. **RUN17** — зависание на записи `RBBM_SECVID_TRUST_CNTL` без ZAP; собран `v2n-chipid` — `docs\GPU-RUN17-2026-11-04.md:8-21`.
6. **Z1–B** — GFXSUC из пула/по `0x8681a000` совпал с неответом HFI `0x41e`; ключ мог не сохраняться без `RegFlushKey` — `docs\GPU-RUN-Z2-2026-11-04.md:19-20,29-36,62-77`.
7. **E1** — само наличие записи GMU не ломает; ломает alloc/map региона; ZAP `c0000001` — `docs\GPU-RUN-Z2-2026-11-04.md:79-87`.
8. **E4** — `{0x1000,0x86820000}` → ZAP загружен, SQE скопирован, `STARTFAIL 0x294800` — `docs\GPU-RUN-Z2-2026-11-04.md:97-102`.
9. **gpu-e4** — CP init не исполнился: `1183→28e0/289e→1e5e (RBBM_STATUS=0x800005)→10fb` — `work\mimo\gpu-e4.report.md:9-13,36-48`.
10. **s4a** — core-id `0x65a001`, reglist применены, RPTR loop прошёл, новый отказ `1e72` — `docs\CHECKPOINT.md:217-218`; `work\dev\d6-gpu-s4\REPORT.md:127-157`.
11. **11-05 20:50** — GPU заморожен — `docs\CHECKPOINT.md:219`; 11-06/07 — только чтение: Stage A/B, Stage C=0 — `docs\CHECKPOINT.md:326-327,332`.

Полный порядок 22 шагов (ACPI/PEP → SMMU → FAL10/TCM → RSCC/PDC → GMU TCM → CSR → HFI → OOB/GX → CP/SQE → ZAP) зафиксирован в `work\deepseek\20261106-215507-g-gpu-merge.answer.md:104-171`.

---

## 4. Блокеры в порядке зависимостей

Обозначения: **[Ф]** — факт с `путь:строка`; **[Г]** — гипотеза; **[Н]** — недоказано.

| № | Блокер | Что должно быть истинно | Текущее | Минимальная правка | Проверка БЕЗ записи | Риск |
|---|---|---|---|---|---|---|
| **B0** | ACPI-контракт GPU0 | `GPU0._HID=QCOM253A`; `_CRS`=14 дескрипторов=`RESI`=14 имён; `GPU_RSCC=0x03DE0000`; `_DEP` MMU/PEP/PIL/SCM | Сделано в resi14: `_CRS` 14 ([Ф] `SSDT_ELSHGPU.resi14.asl:27-46`), `RESI` 14 (:48-70), `GPU_RSCC` :41; `_HID` ([Ф] `work\dev\d2-acpi\d2-zf0-ur20-DSDT.dsl:67409`); `_DEP` (:67422-67434); STNX=`DM1H` (:2651) | нет; подтвердить live | `!devnode 0 1` / live DSDT; HWID GPU0; `!cmreslist` | qcdx `0x381/0x765`/Code 43 при RESI>CRS — `work\deepseek\20261107-103532-gpu-qcdx-start.answer.md:74-85` |
| **B1** | ICB-арбитр qcpep (4 группы: icb3/GEM/QoS/B2) | `[qcpep+0x1d4ea4]=2`, `[+0x1d4e74]=4`; голоса клиентов идут | На диске `319e01e9 = 1216D3CA+LPI` ([Ф] `CHECKPOINT.md:291`; `work\dev\qcpep-lpi\REPORT.md:13-14`); ICB — отдельный `v2a` (`b5a23f0e`, [Ф] `work\dev\signed\SIGNED.md:11`); combined-файла нет | **Собрать merged qcpep** (не «два скрипта»): база подписанный `1216` + ICB + LPI, один strip/checksum; см. §4.1 | `dd qcpep+0x1d4ea4=2`, `+0x1d4e74=4` ([Ф] `CHECKPOINT.md:174,202`; `GPU-RUN16:11`) | `0x14E`; мерцание без kd (`CHECKPOINT.md:201`); stage d наследует риск `hlos1_vote` (`STEP0_REPORT.md:372`) |
| **B2** | GFXSUC/PIL-регион ZAP | `Res>0`, `Addr` вне PGCM; отображённая запись видна qcpil | E4 `{0x1000,0x86820000,0x1000}` работал ([Ф] `GPU-RUN-Z2:97-100`); `Res=0→c0000001` (:86); актуальность ключа не перечитана | оставить/переписать E4 + `RegFlushKey` ([Ф] `GPU-RUN-Z2:76,80,82`) | перечитать ключ после загрузки; qcdx ZAP LOAD/AUTH/RES | `0x8681a000/0x2000` совпал с неответом GMU, но причинность **не доказана** — `GPU-RUN-Z2:73-77` |
| **B3** | ZAP PAS13 / `qcdxkmsuc8280.mbn` | `LOAD 0 / AUTH 0 / RES 1` | E4 — LOAD/AUTH/RES 1 ([Ф] `gpu-e4 log:292-297`); s4a — только LOAD 0/RES 1 ([Ф] `gpu-s4a log:161-164`); PAS13 ([Ф] `qcdxkm8250.c:268092`); имена `850/8150/7180/8280` ([Ф] `work\qcdxkm.strings:5434-5437`); INF копирует только 8250 ([Ф] `qcdx8250.inf:68,481`) | положить sibling `qcdxkmsuc8280.mbn` рядом с DriverStore-копией `.sys`; `EnableFallbackToDisableSecureMode=1` | bp `0x2b9068`; ZAPLOAD/ZAPAUTH/ZAPRES | без ZAP запись SECVID → `0x101`/висяк ([Ф] `GPU-RUN17:8-11`) |
| **B4** | Такт GMU (CBCR `0x03D91098` → PEP C1/F0) | `bit0=1, bit31=0` к началу MMIO qcdx | Сейчас off `0x80004220` ([Ф] `elishgpu-B.log:7`), qcdx Start=4. STNX=`DM1H` ([Ф] `d2-DSDT:2651`); H1MD ([Ф] `SSDT resi14:111-170`), F0 `ENTER` c :126, 200 МГц :132, F1 только BUSARB :138-143, `PRELOAD_FSTATE=1` :146. PEP уже включал: `CLKEN gpu_cc_cx_gmu_clk ret=0` + `CLKSET 200000000 ret=0` ([Ф] `live-sender-validation.txt:6345`) | нет: включение — следствие старта qcdx; при провале чинить H1MD/STNX/PnP, **не писать CBCR из qcdx** | bp CLKEN/CLKSET в qcpep; readback CBCR через `elishgpu` после старта | `0x14E` `qpe0/0x1E` при таймауте ([Ф] `STEP0_REPORT.md:337-348`) |
| **B5** | GMU FW/chipid/HFI ready | `w23=1`; `FW_INIT_RESULT=0x100`; HFI ready | Достигалось ([Ф] `e4 log:290-291`; `s4a log:157-158`); model `0x4e` ([Ф] `s4a log:159-160`); v2n-chipid RVA `0x2b5548` собран/не ставился ([Ф] `GPU-RUN17:16-21`) | s4a уже обходит затирание core-id; v2n — запасной | bp `0x2bc680` / `0x2b4e14 w23`; `0x03D7E600` только после зелёного CBCR | model вне `{0x42,47,49,51}` → core-id −1 → reglist ([Ф] `gpu-e4:44-48`) |
| **B6** | HFI #3 `0x41e` BW vote | сообщение №3 получает ответ (нет `0x497/c88/e91`) | Ломалось только при плохом GFXSUC/ICB ([Ф] `GPU-RUN-Z2:17-22`); при E4 BW прошёл ([Ф] `GPU-RUN16:11,20`); v2d ломает ([Ф] `CHECKPOINT.md:217`) | нет (регрессия) | bp `0x2bcdb0 w0`; ring без `0x497/c88/e91` | `0x41e` = `{0x41e,1,level=[+0x1968],bw=[+0x1860]}` ([Ф] `GPU-RUN-Z2:51`) |
| **B7** | SQE a650 / ME_INIT | SQE copy, `CP_SQE_CNTL=1`, RPTR доходит | s4a: `SQEBASE w9=0x18000`, `LOG10FB` ([Ф] `s4a log:170-172`); первая команда CP = `CP_SQE_CNTL(0x808)→1` (PA `0x03D02020`) RVA `0x2b4270`, ME_INIT type7, kick WPTR `0x201c` ([Ф] `qcdxkm8250.c:264886-265008`; `gpu-e4:33-37`) | **P1** — сверить A690 data-списки ME_INIT `DAT_14019e440`/`0x19e440` и `DAT_1401a8110`/`0x1a8110` с A650 ([Ф] `qcdxkm8250.c:264943-264977`) | kd-точки `0x2b41ec`, `0x2b5248/2b52e8`; ring decode | правка data-списков — средний/высокий риск |
| **B8** | loop2 `1e72` (RBBM idle) | `(RBBM_STATUS & ~1)==0` | `RBBM_STATUS=0x800005` ([Ф] `CHECKPOINT.md:218`); ring s4a **не декодирован** ([Н]); для E4 доказан `1e5e+0x800005` ([Ф] `gpu-e4.report.md:12`) | **P2** — диагностика: константа таймаута `DAT_14001d1b8` RVA `0x1d1b8` ([Ф] `qcdxkm8250.c:19831`); **не NOP-ить loop2** | decode s4a-ring; `CP_RB_RPTR [GPU+0x2018]`, `WPTR [+0x201c]`, `CP_SQE_CNTL [+0x2020]`, `RBBM_STATUS [+0x840]` ([Ф] `qcdxkm8250.c:19838,19852`) | `0x800005` = биты 0,2,31; семантика бита2/31 — **[Г]**, field map локально нет |
| **B9** | MMU1 `_HRV`/SVMJ (SMMU, не такт) | `_HRV` матчит `REV_0001/0002` qcsmmu INF | В текущем DSDT `_STA` **нет** ([Ф] `d2-DSDT:67364-67391`); `_HRV=SVMJ=0xFFFF` ([Ф] `v8d.dsl:32,67368`); INF требует REV ([Ф] `qcsmmu8250.inf:44-49`) | при несовпадении live HWID — `_HRV` из HMID/правильного REV (отдельная загрузка) | live HWID MMU1; qcsmmu `inithw ret=0` | не возвращать `_STA=0`; MMU1 — зависимость qcdx |
| **B10** | GPU SMMU CB5 / NUMCB | qcsmmu не трогает несуществующий CB | `ID1=0x20000005` → NUMCB=5 ([Ф] `elishgpu-A.log:5`; `CHECKPOINT.md:326`); DT ждёт CB5 ([Ф] `elish.dts:38886`); INF MMU1 CB0..3 ([Ф] `STEP0_REPORT.md:128`); xblfix ([Ф] `STEP0_REPORT.md:121`) | сохранить xblfix; CB5 не включать | чтение SMMU IDR1 через `elishgpu` | запись CB5 при NUMCB=5 → отказ/зависание |
| **B11** | HFI IRQ `0x150/0x151` | прерывания GMU в `_CRS` GPU0 | Отсутствуют ([Ф] `SSDT resi14:31-44`; `qcdx-start:166`); DT SPI 304/305→GSIV ([Ф] `elish.dts:38862`) | добавить в `_CRS`+`RESI`, когда пойдёт реальный HFI-трафик | live `_CRS` через `!cmreslist` | пока polling достаточен ([Ф] `qcdx-start:234`) |
| **B12** | Видимая отрисовка (дисплей) | панель K81 dual-DSI **C-PHY**; qcdx MDP6 — D-PHY/2 INTF | qcdx MDP6: INTF/PP count 2, нет INTF3/DSI1, PHY HAL только D-PHY ([Ф] `SETUP-LOG.md:193-204,230`; `work\deepseek\20261106-154510-crutch-inventory.answer.md:61`); панель C-PHY ([Ф] `docs\GPU-MDP6-AUDIT-2026-11-03.md:156-159`); любое переинициализирование панели → чёрный экран ([Ф] `data\xe\elish-gpu\PLAN.md:10-14`) | **не через qcdx display path**: сохранить UEFI GOP/seamless, видимый кадр — отдельный дисплейный этап | не гасить/не менять режим панели; UEFI GOP жив | статический вывод «перешьёт PHY → чёрный экран» — **[Г]**, не доказано запуском |

### 4.1. Ключевые блокеры подробнее

**B1 — почему «combined qcpep» — отдельная задача, а не два запуска.**
[Ф] На диске `319e01e9` — это `1216D3CA + LPI`; ICB-групп в нём нет (`work\dev\qcpep-lpi\REPORT.md:4,13-14`; `CHECKPOINT.md:291`). [Ф] ICB-правки: `0x17EB8E/96/AC/B2/B6/BA/BE/C7/CF`, `0x1C5BF8`, `0x1315B8`, `0x12F0B0` (`work\dev\d3-pep\patch_qcpep.py:25-39`), LPI: `0x215624`, таблица `0x187250`, `0x80B54` (`work\dev\qcpep-lpi\patch_qcpep_lpi.py:79,89,93`). RVA не пересекаются; семантических конфликтов не найдено.
[Ф] Но существующие скрипты **нельзя просто запустить цепочкой**: LPI жёстко ждёт подписанный `1216` и наличие сертификата (`patch_qcpep_lpi.py:71,76,508`); ICB-скрипт жёстко задаёт `SRC/OUT` (`patch_qcpep.py:20-21`) и на unsigned-входе делает `del data[cert_off:]` при `cert_off=0` (`patch_qcpep.py:111-125`) — это деструктивный баг. [Ф] Combined-файла в проекте нет (glob по `qcpep8250*.sys`).
**Минимальная правка:** написать **один merged-патчер** (все правки на подписанный `1216`, один strip сертификата, один PE checksum) или wrapper с исправлением `SRC/OUT`, снятием sha1-ассерта LPI и проверкой предусловий ICB. После сборки — `verify` (diff ровно 16+3 участка), подпись. Ставить только вместе с проверкой qcsmmu (stage d наследует риск `hlos1_vote`, `STEP0_REPORT.md:372`).

**B4 — такт GMU.** [Ф] В текущем образе STNX уже `DM1H` (`d2-DSDT:2651`), H1MD есть (`SSDT resi14:111-170`); F0 `ENTER` начинается с :126 (не 124), 200 МГц :132; F1 только BUSARB off :138-143; `PRELOAD_FSTATE=1` :146. [Ф] PEP умеет включать: `CLKEN gpu_cc_cx_gmu_clk cbcr=…91098 ret=0` + `CLKSET 200000000 ret=0` (`live-sender-validation.txt:6345`) — но это прогон с живым qcdx. [Ф] Сейчас CBCR off (`elishgpu-B.log:7`), qcdx Start=4. **Вывод:** отдельной правки нет; нужен старт qcdx под kd, чтобы PEP исполнил F0. [Ф] `qcdx WARN 395 2 c00000bb` (`live-sender-validation.txt:9192-9199`) — отказ интерфейса/PEPLTVR, не блокер CBCR; возможный блокер StartDevice — разбирать после такта.

**B7/B8 — CP и `1e72`.** [Ф] `1e72` — таймаут loop2 в `FUN_14001d0b0`: ждёт `(RBBM_STATUS & 0xfffffffe)==0`; `0x1d144` — метка loop2, не вход функции (`qcdxkm8250.c:19821-19845`). [Ф] `0x800005 & ~1 = 0x800004` = биты 0,2,31; интерпретация бита2 как `CP_BUSY`, бита31 как `GPU_BUSY` — **[Г]** (в a6xx field map локально их нет; аналогии a4/a5 — внешние). [Н] Для s4a ring не декодирован; «CP init прошёл» строго не доказано. **Порядок лечения:** P2 (таймаут `0x1d1b8`) — только диагностика «долго vs застряло»; P1 (A690 ME_INIT data-списки) — главный root-cause кандидат; P3 (`CP_SQE_INSTR_BASE` `0x2b41e4..f8` / пропуск 8-байтной обёртки SQE) — только после данных. NOP loop2 запрещён.

**B9 — MMU1.** [Ф] В текущем DSDT (`d2-DSDT:67364-67391`) `_STA` у MMU1 **нет**; `_STA=0` — только старый `data\xe\elish-windows\acpi\v7\elish-v6-DSDT.dsl:14763-14766`. [Ф] `_HRV = \_SB.SVMJ = 0xFFFF` (`v8d.dsl:32,67368`), а `qcsmmu8250.inf:44-49` матчит только `REV_0001/0002`. Исторически qcdx доходил до GMU и без qcsmmu, поэтому это **не гейт такта**, но гейт SMMU/памяти для CP/ring.

**B12 — дисплей.** [Ф] qcdx MDP6 — профиль с 2 INTF, без INTF3/DSI1, PHY HAL только D-PHY (`SETUP-LOG.md:193-204,230`; `crutch-inventory:61`); панель — dual-DSI C-PHY (`GPU-MDP6-AUDIT:156-159`); любое переинициализирование панели даёт чёрный экран (`PLAN.md:10-14`). [Г] «qcdx перешьёт PHY в D-PHY → экран погаснет» — статический вывод, не доказан запуском (`GPU-MDP6-AUDIT:160`).

---

## 5. Протокол первой загрузки: одна правка = одна загрузка

**Инварианты.** kd подключён **до** загрузки; правка реестра → `RegFlushKey` → после загрузки перечитать; откат — `.reboot`/образ + удаление GFXSUC; ≤2 аппаратных `ba e4` на ARM64 (`GPU-RUN-Z2:11`), остальное — `bp`; MMIO читать только через маппинг драйвера (`kd !dd [uc]` по MMIO не работает — `CHECKPOINT.md:325`); до старта qcdx `StageC=0` (не писать в GX/GMU); экран включён, сон выключен.

### Шаг 0 — ПК, без планшета

1. Собрать **merged qcpep** (B1) и подписать; получить diff/verify.
2. Подтвердить ZAP `qcdx_kmsuc8280.mbn` рядом с DriverStore-копией `.sys` (B3).
3. Подготовить скрипт GFXSUC E4 + экспорт/бэкап `.reg` (B2).
4. Декодировать s4a-ring: `work\runs\gpu-s4a-20261105-ring.bin` + `data\xe\elish-gpu\tools\qcdx-ring-decode.py`.
5. Разобрать ME_INIT A690 vs A650 (B7): `qcdxkm8250.c:264943-264977` + `adreno_a6xx.c`/`a6xx_reg.h`.
6. Бэкап win-раздела — обязателен.

### Шаг 1 — загрузка 0: baseline, без изменений

Под kd, qcdx Start=4. Проверить:
- `!devnode` GPU0/MMU1/PEP0: HWID, problem code, REV;
- qcdx Start=4, sha256 s4a; qcpep sha `319e01e9`;
- GFXSUC `SubsystemLoad\GFXSUC` — есть/нет, значения;
- `elishgpu` StageA/StageB: CX `0xF8222000`, AHB `0x1`, GMU CBCR `0x80004220`, GX `0x00222001`, clamp `0x003C0001`;
- live HWID MMU1 (`REV_0001/0002`?).

**Успех:** картина совпадает с §1. **Откат:** не требуется.

### Шаг 2 — загрузка 1: GFXSUC E4 (если ключа нет/он не E4)

Одна правка: `HKLM\SYSTEM\CurrentControlSet\Enum\ACPI\QCOM251B\2&daba3ff&0\Device Parameters\SubsystemLoad\GFXSUC` = `{MemoryAlignment=0x1000, MemoryReservation=0x1000, MemoryAddress=0x86820000}`, `RegFlushKey`, qcdx остаётся Start=4.
**Смотреть:** система грузится без BSOD; ключ перечитан после загрузки; qcpil/ADSP живы; `GPU-RUN-Z2:76,80,82`.
**Откат:** импорт `.reg`/удаление ключа.

### Шаг 3 — загрузка 2: merged qcpep, qcdx Start=4

Одна правка: заменить `qcpep8250.sys` на merged-файл (подпись). qcdx не запускать.
**Смотреть:** нет `0x14E`; qcpep Running; `dd qcpep+0x1d4ea4=2`, `+0x1d4e74=4`; дисплей не мерцает постоянно; UFS/Wi-Fi/тач/звук живы.
**Откат:** `319e01e9`/`.pre-lpi`.

### Шаг 4 — загрузка 3: старт qcdx под kd (главная)

Одна правка: `QCDX Start=3` (demand) + старт устройства GPU0 (`pnputil /restart-device`) под kd. Точки — Приложение A. Порядок наблюдения:

| # | Что смотреть | Ожидание |
|---|---|---|
| 1 | family/селектор `0x2b55d8`, `[ctx+0x1198]` | family `0x71`; model `0x4e`; лог `1183` допустим |
| 2 | ресурсы `0x2ac3c0` | `RSCC=0x03DE0000`, `GFX_REG_CONT=0x03D60000`, `GPU_CC=0x03D90000`; нет `0x381/0x765` |
| 3 | такт GMU | CBCR `0x03D91098` `bit0=1/bit31=0` (читать через `elishgpu`, не kd); в PEP — `CLKEN gpu_cc_cx_gmu_clk ret=0`, `CLKSET 200 МГц ret=0` |
| 4 | GMU boot | `0x2b4e14 w23=1`; `FW_INIT_RESULT=(0x1FF)==0x100`; HFI status `bit0=1` (только после зелёного CBCR) |
| 5 | HFI #3 | `0x2bcdb0 w0=0`; нет `0x497/c88/e91`; `ctx+0x15d8=0xb` |
| 6 | ZAP | LOAD 0/AUTH 0/RES 1; `[ctx+0x1080]` bit13=1 |
| 7 | SQE/CP | SQE copy, `SQEBASE=0x18000`, `CP_SQE_CNTL=1`; loop1 без `1e5e`; loop2 — либо idle, либо `1e72/RBBM_STATUS` |
| 8 | ring | `dq <base>+0x1c6b80 L1` → `.writemem` `0x2800` (`s4a log:185-188`), затем decode на ПК |

**Критерий M1/M2:** GMU w23=1, HFI ready, ZAP 0/0/1, SQE copy — это уже подтверждённый рабочий конфиг. **Критерий M3:** loop2 прошёл, `RBBM_STATUS&~1=0`. Если `1e72` — переходить к шагу 5.
**Аварийные ветки:** CBCR off → PEP не исполнил F0: проверить H1MD/STNX/PnP, **не писать CBCR**; w23=0 → HFI #3/ICB/GFXSUC; ZAP `c0000001` → GFXSUC/ключ; model не та → v2n; перед SECVID `[ctx+0x1080] bit13=0` → увести pc на `0x2b4f74`, не писать.
**Откат:** Start=4; при BSOD — офлайн Start=4/образ.

### Шаг 5 — загрузка 4: P2, диагностика таймаута

Одна правка: `DAT_14001d1b8` RVA `0x1d1b8` — прочитать текущее значение и увеличить (не выдумывать). **Смотреть:** ушёл ли `1e72`/сдвинулся ли; RBBM_STATUS в моменты `0x1d144` и после. **Не NOP-ить loop2.** **Откат:** предыдущий s4a.

### Шаг 6 — загрузка 5: P1, ME_INIT

Одна правка: заменить/поправить A690 data-списки ME_INIT (`0x19e440/0x1a8110`) на A650-совместимые после офлайн-RE. **Смотреть:** loop2 проходит; ring без `1e72/1e5e`; RBBM idle. **Если нет** — данные не тот корень, откат.

### Шаг 7 — загрузка 6: P3, только если P1 не дал результата

Одна правка: `CP_SQE_INSTR_BASE` (`0x2b41e4..f8`) / вход SQE `+8` без 8-байтной обёртки. Риск средний/высокий; только после данных P1/P2.

### Шаг 8 — загрузка 7: SMMU `_HRV` (отдельно)

Одна правка: `SVMJ=One`/`_HRV` под `REV_0001/0002` в SSDT/DSDT, пересборка образа. **Смотреть:** live HWID `REV_0002`; qcsmmu `inithw ret=0`; SMMU CB0..4; Wi-Fi/UFS/звук живы. **Не возвращать `_STA=0`.** Откат — предыдущий образ.

### Шаг 9 — первая отрисовка

После M3 — см. §6. Это отдельная загрузка/тест, не совмещать с правками CP.

---

## 6. Первая отрисовка: definition of done

**Важно:** в проекте нет готового «первого кадра»; есть CP-инициализация и декодер ring, но **нет** сборщика/отправителя PM4-пакета, теста GPU VA/SMMU-маппинга и offscreen-render+readback. Поэтому «первая отрисовка» разбивается на milestone:

- **M1 — GMU/HFI/ZAP** — достигнуто (E4/s4a).
- **M2 — CP init / RBBM idle** — текущий блокер `1e72` (B8).
- **M3 — первая CP-команда/пакет в ring** — после M2; нужен PM4/ring builder и submit (его нет).
- **M4 — первая offscreen-отрисовка**: GPU пишет известное значение/пиксель в буфер, CPU читает readback. Это и есть «первая отрисовка» в рамках GPU-bring-up.
- **M5 — видимый кадр** — отдельный дисплейный этап; qcdx MDP6/C-PHY — высокий риск, не доказано; панель не переинициализировать, UEFI GOP сохранять.

**ФАКТЫ для M5:** qcdx MDP6 — 2 INTF, нет INTF3/DSI1, PHY HAL только D-PHY (`SETUP-LOG.md:193-204,230`; `crutch-inventory:61`); панель dual-DSI C-PHY (`GPU-MDP6-AUDIT:156-159`); любое переинициализирование панели → чёрный экран (`PLAN.md:10-14`). [Г] «qcdx перешьёт PHY → чёрный экран» — статический вывод, не доказан.

**План M3/M4 (после M2):**
1. Декодировать s4a/E4 ring на ПК; подтвердить, что CP реально исполнил ME_INIT, а не только «не выдал 1e5e».
2. Собрать минимальный PM4/ring builder + submit harness (в проекте отсутствует — задача ПК).
3. Поднять GPU VA/SMMU-маппинг: qcsmmu CB0..4, один буфер, проверить трансляцию (B9/B10).
4. Отправить trivial packet (clear/запись константы + fence), дождаться completion.
5. Readback буфера CPU; критерий — точное ожидаемое значение/пиксель, два прогона подряд.
6. Затем — DXGI/D3D12 adapter check (`dxdiag`/`dxgi`), offscreen clear; **не** требовать видимого кадра.
7. M5 — только после отдельного дисплейного плана; не трогать панель/MDP на этом этапе.

**Критерий M4:** readback совпал, ring без таймаутов, повторяемо 2 раза; WARP не используется. **Стоп:** любой BSOD/зависание/`0xFFFFFFFF` — откат, разбор последней kd-точки.

---

## 7. Что готовится на ПК сейчас / что требует планшета

### ПК, без планшета

| Задача | Критерий |
|---|---|
| Merged qcpep (1216+ICB+LPI), verify, sign | diff ровно 16+3 участка + checksum; подпись; файл `work\dev\...\qcpep8250.*.sys` |
| Декод s4a-ring (`work\runs\gpu-s4a-20261105-ring.bin`) | подтверждён `1e72`/`0x800005` или опровергнут; последовательность `1183/28e0/289e/10fb` |
| RE ME_INIT A690 vs A650 (`qcdxkm8250.c:264943-264977` + `adreno_a6xx.c`/`a6xx_reg.h`) | таблица RVA→значение; решение по P1 |
| Сборка P2 (`0x1d1b8`) и P1-варианта qcdx | diff только ожидаемые байты + checksum; verify PASS |
| Подготовить v2n-chipid (`0x2b5548`) и v2c (`a650_gmu.bin` + chipid `0x06050200`) | файлы/подписи готовы, не ставить без необходимости |
| SSDT/DSDT: `_HRV`/MMU1 (B9), HFI IRQ `0x150/0x151` (B11) | ASL/AML, пересборка образа, iasl без ошибок |
| kd-скрипт/точки (Приложение A) и GFXSUC-скрипт с бэкапом | все точки резолвятся, ≤2 `ba e4` |
| Манифест деплоя/отката: qcpep, qcdx, GFXSUC, StartOverride | sha1/sha256 + порядок + откат |

### Требует планшета

- чтение MMIO — только через `elishgpu` (`StageB=1`, `StageC=0`); `STAGE C` сейчас выключен;
- старт qcdx под kd, чтение `[qcpep+0x1d4ea4/1d4e74]`, GFXSUC, ring;
- live HWID MMU1, `!devnode`, `!cmreslist`, статусы PnP;
- все записи в железо — по одной на загрузку, под kd;
- финальные прогоны M3/M4; M5 — отдельно.

---

## 8. Риски для железа и защита

| Риск | Механизм / ФАКТ | Защита |
|---|---|---|
| **0x14E `qpe0/0x1E`** | `Clock_EnableClock`: CBCR=0 после 250 попыток → `KeBugCheckEx(0x14E,'qpe0',0x1E)` ([Ф] `STEP0_REPORT.md:337-348`) | merged qcpep проверить verify; BCR/RCG/PLL до F0; не форсировать; одна правка/загрузка |
| **0x101 / NoC hang** | BSOD `0x101` «CPU 3 завис» после HFI BW ([Ф] `GPU-RUN16:12,16`); зависание на записи `RBBM_SECVID_TRUST_CNTL` без ZAP ([Ф] `GPU-RUN17:8-11`) | не писать SECVID, пока `[ctx+0x1080] bit13=0`; уводить pc на `0x2b4f74`; не трогать GX до OOB |
| **WHEA 0x124 / SEA** | чтение PDC `0xB490000/0xB290000` из kd → Fatal `0x124` ([Ф] `GPU-RUNS-2026-11-03.md:32,57; SETUP-LOG.md:285; GPU-PLAN-NEXT:119`); `elishnt-r8 73f0818f` → WHEA `0x124` SEA на 3 загрузках, «DO NOT INSTALL r8» ([Ф] `SIGNED.md:51`) | PDC/IPCC не читать; r8 не ставить; только `elishgpu`/r9 |
| **HFI `0x41e` / GFXSUC** | неверный GFXSUC/ICB → `0x497→c88→e91` ([Ф] `GPU-RUN-Z2:17-22`); `Res=0→c0000001` (:86) | E4-адрес `0x86820000/0x1000`; `RegFlushKey`; перечитать ключ; не использовать `0x8681a000` (причинность не доказана) |
| **Чёрный экран** | qcdx MDP6 D-PHY vs панель C-PHY ([Ф] `SETUP-LOG:193-204,230`; `PLAN:10-14`) | не переинициализировать панель; UEFI GOP/seamless; M5 отдельно |
| **Регрессия qcpep/дисплея** | v2a (живой ICB) мерцает без kd ([Ф] `CHECKPOINT:201`); v2d ломает GMU ([Ф] `CHECKPOINT:217`) | после теста вернуть `319e01e9`; v2d не ставить |

**Обязательный gate-порядок (читать до записи):**
1. `CX GDSCR 0x03D9106C` bit31=1 — [Ф] `0xF8222000` (`elishgpu-A.log:4`);
2. `gpu_cc_ahb 0x03D91078` bit0=1/bit31=0 — [Ф] `0x1` (`elishgpu-B.log:5`);
3. `GMU CBCR 0x03D91098` bit0=1/bit31=0 — только тогда GMU CSR (`0x03D7E000/70/600`);
4. `GX GDSCR 0x03D9100C` bit31=1 и `GX_DOMAIN_MISC 0x03D91508` bit0=0 — только тогда GX-регистры;
5. `0xFFFFFFFF` = нет ответа; остановиться, не повторять; одну операцию за раз.

---

## 9. Референсы GitHub: oneplus-open-windows и mipad5-woa

**Ограничение:** локально по обоим репозиториям есть **только строки** `work\kb\github-sources.md` (oneplus — :28,91; mipad5 — :27,35,88). Исходников, `experiments/`, патчей, диффов локально нет; веб запрещён. Любой разбор их шагов — **[Г] по описанию KB**, не факт.

### oneplus-open-windows (SM8550, Adreno 740)

[Ф] По KB: GMU+HFI подтверждены, CP-команд ещё нет, акселерации нет, есть фреймбуфер (`github-sources.md:28`). Это единственный живой проект с поднятым GMU/HFI под Windows.

**Что переносимо:** сам порядок «PEP D0/C1 → GMU TCM → `CM3_SYSRESET` → `FW_INIT_RESULT=0x100` → `HFI_CTRL_INIT/STATUS bit0` → PERF/BW/CORE_FW_START → OOB GX» — но он уже зафиксирован локально в 22 шагах (`work\deepseek\20261106-215507-g-gpu-merge.answer.md:104-171`) и в загрузчике qcdx (`qcdx-start:55-62`). Их RVA/патчи без их кода не переносимы.

**Отличия SM8250 (ФАКТ):** адреса GPU `0x03D00000`, GMU `0x03D6A000`, GPUCC `0x03D90000`, RSCC `0x03DE0000` (`g-gpu-merge:14-23`; `qcdx-start:133-138`); GMU fw — встроенный A660-образ, а не `a650_gmu.bin` (`qcdx-start:142`); нужен ZAP `qcdxkmsuc8280.mbn`, INF кладёт 8250 (`qcdx-start:48`); PDC в AOP, RSC ucode 5 слов (`g-gpu-merge:36-37`); SMMU CB0/2/4/5, физически NUMCB=5 (`qcdx-start:141,145`); ветки qcdx только `0x4f/0x57/0x67/0x71` (`qcdx-start:3`). **Вывод:** новых фактов по SM8250 их KB-описание не даёт.

### mipad5-woa-optimizations (E7G, Mi Pad 5/nabu, Snapdragon 860)

[Ф] По KB: DRIPS=0 не решён; есть touch-sleep NT36523, `GRAPHICS ForceActive=0`, заметки PEP; «PEP null-pointer protection build» не опубликован (`github-sources.md:27,35,88`).

**Применимо [Г]:** идея `ForceActive=0` — ключ уже читается qcdx как registry value `ForceActive/DeferForceActive` (`qcdxkm8250.c:211993-212000`; `v8d.dsl:89150-89156`); проверять после подъёма GPU, к `1e72` не относится.
**Не применимо [Г]:** touch NT36523 (у нас `nvtbb`) и их PEP/ACPI-рецепты nabu/SM860 — деталей локально нет.

**Локальная замена кросс-поколенного референса:** BSP 8350 (`data\xe\elish-gpu\ref\lahaina-8350\Drivers\Graphics\DXKM\qcdx8350.inf`, `ref\acpi_oem_qcom_common\8350-AeoB\src\qcdxkmbase8350*.axbsl`) — для сверки последовательностей поколений, не для значений SM8250.

---

## 10. Файлы для подготовки

### Уже есть

| Файл | Назначение |
|---|---|
| `work\dev\signed\qcdxkm8250-s4a.sys` | текущий qcdx, sha256 `1B88C001…` |
| `work\dev\d6-gpu-s4\out\qcdxkm8250.s4a-unsigned.sys`, `out\dumps\s4a.disasm.diff` | unsigned/дифф s4a |
| `work\dev\signed\qcpep8250-v2a.sys` | ICB-вариант, `b5a23f0e…` |
| `work\dev\signed\qcpep8250-lpi.sys` | LPI `319e01e9` |
| `work\dev\d3-pep\qcpep8250.src1216.sys` | база `1216D3CA` (signed) |
| `data\xe\elish-gpu\fw\Subsystems\ZAP\qcdxkmsuc8280.mbn` | ZAP для model 0x71 |
| `data\xe\elish-gpu\out\qcdxkm8250.v2n-chipid.signed.sys` | запасной chip-id |
| `work\dev\d6-gpu\a650_gmu.bin`, `a650_sqe.fw` | для v2c |
| `data\xe\elish-gpu\next\step6\b3\SSDT_ELSHGPU.resi14.asl` + `.aml` | текущий ACPI-контракт |
| `work\dev\d2-acpi\d2-zf0-ur20-DSDT.dsl` | текущий DSDT |
| `work\dev\elishgpu\` | read-only MMIO observer, INSTALL/REPORT |
| `work\dev\pack1\elishgpu-install.ps1` | установка наблюдателя |
| `work\runs\gpu-e4-20261105-kd.log`, `gpu-s4a-20261105-kd.log`, `gpu-s4a-20261105-ring.bin`, `gpu-e4-20261105-ring.bin` | доказательства/ring |
| `data\xe\elish-gpu\tools\qcdx-ring-decode.py` | декодер ring |
| `data\xe\elish-gpu\work\qcdxkm8250.c` | декомпилят |
| `data\xe\elish-gpu\pep\sm8250_fix_gpu.txt` | таблица тактов |

### Собрать на ПК (в проекте нет)

- **merged qcpep** (`1216+ICB+LPI`) — новый каталог/скрипт, verify + подпись; combined-файла сейчас нет.
- Скрипт правки ME_INIT-списков (P1) — после RE.
- Вариант qcdx P2 (`0x1d1b8`) и, при необходимости, P3.
- Правки SSDT/DSDT для B9 (`_HRV`) и B11 (IRQ) + пересборка образа.
- Скрипт GFXSUC E4 + экспорт/бэкап ключа.
- PM4/ring builder + submit/readback harness и GPU VA/SMMU mapping test — для M3/M4.

---

## 11. Недоказанное и открытые вопросы

1. **[Н]** `1e72/0x800005` для s4a: есть в `CHECKPOINT.md:218`, ring s4a локально **не декодирован**; для E4 доказан `1e5e+0x800005` (`gpu-e4.report.md:12`). Строго «CP init прошёл» не доказано.
2. **[Н]** Семантика бита2/бита31 `RBBM_STATUS=0x800005`: локально field map нет; `CP_BUSY`/`GPU_BUSY` — гипотеза по a4/a5.
3. **[Н]** Причина занятости RBBM после ME_INIT; главная гипотеза — A690 ME_INIT vs A650 (B7).
4. **[Н]** v2c (`a650_gmu` + chipid `0x06050200`) не проверялся после того, как ZAP стал грузиться.
5. **[Н]** HFI ready (`0x03D7E600 bit0`) на планшете напрямую не читался; подтверждение косвенное (`w23=1` + BW).
6. **[Н]** live HWID MMU1 и `_HRV` не сняты (B9).
7. **[Н]** RSCC/PDC-последовательность (RSC ucode 5 слов, PDC enable) в qcdx отдельно не проверялась.
8. **[Н]** merged qcpep: судьба памятного `0x145938` (AOP load_state→ret) и совместимость LPI/ICB в одном файле — проверить verify до подписи.
9. **[Н]** Первая отрисовка: нет PM4 builder, SMMU mapping test, offscreen readback; M5-дисплей отдельно.

---

## 12. Приложение A: kd-точки

RVA от базы `qcdxkm8250`; ≤2 `ba e4`, остальное `bp`.

| Точка | Смысл | Что читать/ожидание |
|---|---|---|
| `0x2ac3c0` | named resources | RSCC=`0x03DE0000`, `GFX_REG_CONT=0x03D60000`, `GPU_CC=0x03D90000` |
| `0x2b55d8` / `0x2b5520` / `0x2b5550` | family/детект модели | family `0x71`; `w8=[[ctx]+8]`; model=(w8>>16)&0xff; для s4a `0x4e`→`1183` |
| `0x2b4e84` | вызов детекта | `[ctx+0x1184]`, core-id до/после |
| `0x2b4e14` | итог GMU boot | `w23=1` |
| `0x2b9068` | ZAP PAS13 | далее ZAPLOAD `0x2b93ec`, ZAPAUTH `0x2b94a4`, ZAPRES `0x2b4ee8`: 0/0/1 |
| `0x2bc680` | вход GMU-загрузчика | `GMU+0x1e070/1e600` — только через маппинг |
| `0x2be938` | отправка HFI | сообщение №3 `0x41e`: `{0x41e,1,level=[+0x1968],bw=[+0x1860]}` |
| `0x2bcdb0` | итог BW | `w0=0`; `ctx+0x15d8=0xb`, `+0x15dc=1` |
| `0x2b5248`/`0x2b52e8` | reglist | `[ctx+0x1130]=0x65a001`; без `28e0/289e` |
| `0x2b41ec`/`0x2b41e4` | SQE base/CP | `SQEBASE=0x18000` |
| `0x1d0b0`/`0x1d144`/`0x1d13c` | loop1/loop2/таймаут | `1e5e`/`1e72`, arg=RBBM_STATUS |
| `0x2b4f08` | SECVID | перед записью `[ctx+0x1080] bit13=1`; иначе `pc=<base>+0x2b4f74` |

Снятие ring: `dq <base>+0x1c6b80 L1` → `.writemem <файл> <addr> L?0x2800` (`s4a log:185-188`).

---

## 13. Приложение B: реестр, загрузка, откат

- **qcdx:** служба `QCDX` Start=4; старт — под kd, `Start=3`; откат — `Start=4`.
- **GFXSUC:** `HKLM\SYSTEM\CurrentControlSet\Enum\ACPI\QCOM251B\2&daba3ff&0\Device Parameters\SubsystemLoad\GFXSUC` = `{MemoryAlignment=0x1000, MemoryReservation=0x1000, MemoryAddress=0x86820000}` (E4; `GPU-RUN-Z2:97-98`); бэкап/экспорт, `RegFlushKey`, перечитать после загрузки.
- **qcpep Parameters** (обе копии: `Services\qcpep` и `Enum\ACPI\QCOM2519\...\Device Parameters\Parameters`): `EnableACPILPIPEP=1`, `DisableSystemLPM=0`, `EPM=0` (`CHECKPOINT.md:291,333`); `EPM=1` запрещён.
- **Display-класс qcdx:** `DisableVideo=1`, `ForceSeamlessBootTransition=1`, `DisableDCVS=1` (`docs\GPU-NEXT.md:47-48`).
- **Загрузка:** `boot_b = 3c130a93` (mem0-ur20, DSDT `d2-zf0-ur20`, STNX `DM1H`); возврат в Windows — APK towin/fastboot; bootsequence kd выставлять заранее; бэкап win-раздела обязателен.
- **Откат:** `.reboot`/образ; qcpep — `319e01e9`/`.pre-lpi`; qcdx — Start=4; GFXSUC — импорт `.reg`/удаление; SMMU — предыдущий образ.

---

## Инструменты команды (в конце, фактически)

- `read`, `glob`, `grep` — анализ локальных файлов;
- `team_task_create`, `team_task_get`, `team_task_update`, `team_task_list` — доска задач и отчёты;
- `spawn_teammate`, `send_message`, `wait_agent`, `list_agents` — команда `researcher-clk`, `researcher-qcdx`, `planner`, `verifier`;
- **нарушение режима:** `researcher-clk` один раз вызвал `pwsh Get-Content` для чтения 3 строк двух `pep\stages\*.txt`; только чтение, без записи/сети/устройства. Остальные — только read/glob/grep. `write`, `edit`, `pwsh`, `ssh/scp/adb/fastboot/kd`, `web_search/web_fetch` не использовались. Файл ответа не создавался — документ передан этим сообщением.