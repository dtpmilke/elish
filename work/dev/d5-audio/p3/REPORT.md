# D5 p3 — жизненный цикл DSP CS35L41 «как cs35l41_hda» (mimo-dev, 2026-11-05)

Задача: реализовать раздел «# 4» отчёта `C:\elish-pc\work\mimo\audio-from-kernel.report.md`
(план A–D) в elishwav — разделение «загрузка ≠ воспроизведение»: после загрузки прошивка стоит
в PAUSE, RESUME/PAUSE идут на фронтах потока (Worker), уровни — только через ApplyVolumes.

Песочница `C:\elish-pc\work\dev\d5-audio\p3\`:
- `src\` — копия `p2\src` с правками (dsp.h, plat.c); `diff-dsp.h.diff`, `diff-plat.c.diff` — полные unified diff p2→p3;
- `out\elishwav-p3.unsigned.sys` — выход сборки; `out-wsl\` — артефакты сборки (obj/map/log);
- `build.sh` — рецепт p2 без изменений (unsigned; подпись — координатор).

Оригиналы (`data\share\src`, `data\xe`, `docs\`) не трогались; правки только в песочнице.
Нюанс: два черновых дифа при генерации случайно ушли на уровень выше (`d5-audio\diffs-p3-*.diff`) —
это новые файлы, не оригинал; удаление запрещено правилами, они остались. Авторитетные дифы — в `p3\`.

---

## 1. Что изменилось и почему (по файлам)

### `src\dsp.h`

| Место | Что | Почему (источник) |
|---|---|---|
| шапка :1–33 | описания шагов G/I и новый абзац «Жизненный цикл потока» | план §4C: философия «RESUME один раз на загрузке» неверна (HDA и K81 шлют RESUME/PAUSE per-stream) |
| :67–77 | новые defines: `ELW_HALO_STATE_RUN=2`, `CS35L41_HALO_BOOT_POLL_US=1000`, `ELW_HALO_BOOT_TIMEOUT_MS=15000`, `CS35L41_PROTECT_REL_ALL` (все 6 RLS-бит, 0x7E) | A1 (ожидание RUN), A3 (release) |
| `DspReadCfg` :249–251 | `c->DspLife = RegGet(L"DspLife", 1)` | реестровый откат «0 = поведение p2» |
| :441–444 | **`DspAmpUp` → `DspFwLoad`** (переименование, вызов в `DspAmpsUp` :763 тоже) | план A: «разбить DspAmpUp на DspFwLoad + DspPlayStart» |
| шаг D :474–477 | дописан `ELISH_CTL_CAL_AMBIENT = 23` **перед** CAL_R | план A.1; HDA `apply_calibration` пишет AMBIENT первым (:361–391). **ФАКТ:** 23 = значение в образе wmfw (`cs35l41_dsp_seq.h:79`, `tools\dsptest.c:145–147`), Linux пишет ambient из EFI |
| после CORE_EN :509–524 | **новое: ожидание `ELISH_CTL_HALO_STATE == 2` (RUN)** опросом ~1 мс, до 15 с, лог `HaloPolls`/`HaloState`; при `DspLife=0` — одно чтение (только лог) | A1. Таймаут не вешает: при не-RUN просто лог и продолжение (ворота — DspFinalCheck) |
| шаг G :526–546 | `DspLife=1` → **`DspMbox(PAUSE)`** вместо RESUME/REINIT; `DspLife=0` → как p2 (REINIT при `RDY_FOR_REINIT`, иначе RESUME) | A1/C: «mailbox PAUSE вместо RESUME/REINIT» |
| после PUP_DONE :566 | повтор RESUME/REINIT (`MboxLate`) теперь только при `DspLife=0` | план C: «повтор RESUME после PUP_DONE — заменяется per-stream RESUME» |
| :587–615 | **новая `DspPlayStart(i)`**: `DspPath` (маршрут DAC=0x32, RX1/2=ASPRX1/2, RX3=VMON, RX4=IMON, слоты; цифра остаётся MUTE) + `SP_ENABLES \|= RX1\|RX2` + `PWR_CTRL2 \|= VMON\|IMON` + `DspMbox(RESUME)` (REINIT при `RDY_FOR_REINIT`) + `AMP_EN=1`; `AmpVolCur=MUTE` (чтобы ApplyVolumes точно переписал цифру); логи `MboxPre/Mbox/MboxRun/MboxRc/PlayStarts` | A2 по образцу HDA `play_start` :536–563 (config_dsp :551 → VMON/IMON :553–555 → RESUME :556 → AMP_EN :559) |
| :617–640 | **новая `DspPlayStop(i)`**: mute (`DspMuteReg`), `AMP_EN=0`, `DspMbox(PAUSE)`, `VMON/IMON=0`, release: `PROTECT_REL_ERR_IGN` **0 → 0x7E → 0**; логи `Mbox/MboxRun/MboxRc/PlayStops` | A3 по образцу HDA `pause_done` :596–613 (mute из pause_start, AMP_EN=0 :605, PAUSE :607, VMON/IMON :608–610, `cs35l41_irq_release` :612 = `error_release` :522–527 «0→mask→0») |
| `DspFinalCheck` :676–677, :708–718 | `DspLife=1`: требовать **`MboxRun == PAUSED (1)`**; CSPL≠ERROR; MPU=0; HB в ворота не входит (лог `Hb0/Hb1` остаётся). `DspLife=0`: ровно как p2 (HB растёт + `MBOX=RUNNING`) | A1 «DspFinalCheck ждёт PAUSED». **Уточнение к плану** (см. §4): HB при PAUSE может стоять |
| `DspMonitor` :868–876 | stall-проверка heartbeat только при `!DspLife \|\| DspPlayOn`; при остановленном потоке `DspHbStall=0` | уточнение задания про монитор + приёмка §4E «на стопе **Fault не растёт**» |

### `src\plat.c`

| Место | Что | Почему |
|---|---|---|
| :157–161 | поля `DspLife`, `DspPlayOn`, `DspPlayStarts[8]`, `DspPlayStops[8]` | состояние цикла и счётчики |
| `PlatStart` :1104–1106 | сброс полей при старте | как у остальных Dsp* |
| `PlatStart` :1126 | эхо `DspCfgLife` | как `DspCfg*` |
| `Worker` :968–985 | **детектор фронта `run != DspPlayOn`** сразу после вычисления `run` (≈963): `!run→run` → `DspPlayStart` по битам `DspOkMask` (только `ELW_AM_DSP`), затем `ApplyVolumes`; `run→!run` → `DspPlayStop`. Под `AmpLock`, не под спинлоком, не в `StateChange` | B: вызовы из Worker (фронты ~963, IdleTicks ~975, TopUp ~783–790 — возврат из PAUSE ловится тем же фронтом `!run→run`) |

**Не менялось** (план D): безопасные уровни (`ELISH_STAGE2_*`, DspPath пишет −20 дБ/gain 0 — выше не стало),
DspMask/fallback, `DspAmpDown` (PAUSE → power-down → `DspCoreStop`), DspDacSrc/DspRxMode-пробы,
burst-загрузка/верификация, stage1-путь для усилителей вне DspMask, `PlatStreamSetState`.

---

## 2. Что где вызывается (карта)

```
PlatStart
  └─ DspReadCfg                       dsp.h:229  → c->DspLife (реестр DspLife, default 1)

Worker (plat.c, цикл)                 plat.c:946
  ├─ run = (State==RUN && Buf)        plat.c:967
  ├─ фронт run != DspPlayOn           plat.c:972   [DspLife=1, под AmpLock]
  │    ├─ DspPlayStart(i)             dsp.h:590    для бит DspOkMask & ELW_AM_DSP
  │    │    ├─ DspPath                dsp.h:367    маршрут+слоты+MUTE+буст (как шаг F)
  │    │    ├─ SP_ENABLES |= RX1|RX2  dsp.h:599
  │    │    ├─ PWR_CTRL2 |= VMON|IMON dsp.h:601    [HDA :553-555]
  │    │    ├─ DspMbox(RESUME|REINIT) dsp.h:607    RDY_FOR_REINIT → REINIT [HDA :556]
  │    │    └─ PWR_CTRL2 |= AMP_EN    dsp.h:611    [HDA :559]
  │    ├─ ApplyVolumes                plat.c:528   уровни ТОЛЬКО отсюда (не выше текущих)
  │    └─ DspPlayStop(i)              dsp.h:620
  │         ├─ mute DspMuteReg        dsp.h:625
  │         ├─ PWR_CTRL2 AMP_EN=0     dsp.h:627    [HDA :605]
  │         ├─ DspMbox(PAUSE)         dsp.h:628    [HDA :607]
  │         ├─ PWR_CTRL2 VMON/IMON=0  dsp.h:631    [HDA :608-610]
  │         └─ PROTECT_REL_ERR_IGN    dsp.h:633-635  0→0x7E→0 [HDA :522-527, вызов :612]
  └─ SessOpenNow / TopUp / IdleTicks  plat.c:986+  без изменений

AmpsUp → DspAmpsUp                    plat.c:581
  └─ DspFwLoad(i)                     dsp.h:444    (бывш. DspAmpUp)
       A DspPrep / B wmfw+bin / C DspVerify
       D CAL_AMBIENT=23, CAL_R, CAL_STATUS, CAL_CHECKSUM=R+1
       E MPU → rates → CORE_EN
       + ожидание HALO_STATE==2        dsp.h:509    [HDA :947-953], лог HaloPolls/HaloState
       F DspPath
       G DspLife? Mbox(PAUSE) : Mbox(REINIT|RESUME)   dsp.h:537
       H power_up_pre → GLOBAL_EN → PUP_DONE
       (+ повтор RESUME только при DspLife=0)        dsp.h:566
       → DspFinalCheck                 dsp.h:679    DspLife: MboxRun==PAUSED; иначе HB+RUNNING

VolWorker → DspMonitor                dsp.h:825    (раз в DspMonMs, под AmpLock)
  └─ HB-stall только при активном потоке (DspLife)  dsp.h:868
  └─ отказ → DspAmpDown(твитер)/mute(вуфер) — телеметрия teardown; сам монитор
     НЕ шлёт RESUME/PAUSE (единственный PAUSE вне фронтов — teardown в DspAmpDown:
     AmpsDown plat.c:606 / монитор dsp.h:789 / DspFallback — это выключение, не фронт;
     бит DspOkMask снимается ДО DspAmpDown, поэтому DspPlayStart/Stop такой усилитель не трогают)

AmpsDown → DspAmpDown                 plat.c:606   без изменений (PAUSE → power-down → core stop)
```

---

## 3. Сверка источников (FACT / HYPOTHESIS)

**FACT (проверено по файлам комплекта):**
- `cs35l41_hda.c:74` — `DAC_PCM1_SRC = 0x32` (ERR_VOL) в `cs35l41_hda_config_dsp`; `:79-82` — RX1=ASPRX1, RX2=ASPRX1, RX3=VMON(0x18), RX4=IMON(0x19) — сверено побайтово; play_start пишет config_dsp на КАЖДОМ старте (:551), VMON/IMON (:553–555), RESUME (:556), AMP_EN (:559).
- `cs35l41_hda.c:522-527` — `error_release`: `PROTECT_REL_ERR_IGN` write(0) → set(mask) → clear(mask), т.е. 0 → mask → 0; `:530-534` `irq_release` = error_release(irq_errors); вызов в `pause_done` **:612** (после PAUSE :607 и VMON/IMON :608-610).
- `cs35l41_hda.c:947-953` — `read_poll_timeout(..., HALO_STATE == HALO_STATE_CODE_RUN, 1000, 15000, ...)`; `:959` — **PAUSE сразу после загрузки**; `:965` — `firmware_running = true`.
- **`HALO_STATE_CODE_RUN` в дереве v6.6 ОТСУТСТВУЕТ** (нет `cs35l41_hda.h`; grep по `data\share\drv\linux-ref` и K81 — только использование в :948). Значение макроса не выписано.
- Android-дампы `ELISH_CTL_HALO_STATE` (0x2800780): **brl_play = 2, brl_rawplay = 2, tll_play = 2, brl_idle = 0**; `diff.txt` «win=0x2» (наш p2 с RESUMEd). `HALO_HEARTBEAT` (0x2800784): во всех play-дампах ненулевой (0x6558/0x91e2/0x7da3/win 0x1c9e7), в brl_idle = **0**. `CSPL_TEMPERATURE` в idle = 0, в play = 0x776E4.
- K81: RESUME — `cs35l41_dsp_load_ev` POST_PMU (каждое включение DSP1, K81:167–195), PAUSE — `cs35l41_main_amp_event` POST_PMD (K81:1858–1860); PRE_PMD DSP1 ядро не останавливает.
- `CAL_AMBIENT = 23` — значение в образе wmfw (`cs35l41_dsp_seq.h:79`, проверка `tools\dsptest.c:145-147`); Linux пишет ambient из EFI первым (`:366`), checksum = R+status.
- RX1/RX2 маршрута задаются в `cs35l41_dsp_path` (`cs35l41_dsp_seq.h:219-222`), переписываются на каждом PlayStart через `DspPath` (как HDA переписывает config_dsp на каждом play_start).

**HYPOTHESIS (не доказано в дереве, принято как рабочее):**
- `HALO_STATE_CODE_RUN == 2` — вывод из Android-дампов (играть = 2, idle = 0). В коде — `ELW_HALO_STATE_RUN 2` + лог `HaloState`/`HaloPolls` для проверки на первом прогоне. Если RUN ≠ 2 — попытки закончатся по таймауту (15 с), `HaloState` покажет фактическое значение, загрузка продолжится (не зависание).
- HB при mailbox PAUSE может стоять (brl_idle: HB=0; впрочем, idle-дамп мог быть снят и на незапущенном ядре). Поэтому HB исключён из ворот DspFinalCheck при DspLife и из stall-проверки монитора вне потока (см. §4). При активном потоке HB обязан расти (p2: 5→1641 за 300 мс на тишине) — это проверяется монитором.
- Маска release = все 6 RLS-бит (0x7E): накопителя `irq_errors` у нас нет (HDA копит из IRQ-обработчиков). Эквивалент «все накопленные ошибки».

---

## 4. Отклонения от текста плана §4 (обоснование)

1. **DspFinalCheck: HB-рост при DspLife не требуется** (план: «требовать MboxRun == PAUSED…; heartbeat растёт»).
   Подтверждение жизни при PAUSE — ACK команды + `MboxRun == PAUSED` (это строже HB: требует живой прошивки).
   HB логируется (`Hb0/Hb1`). Причина: если HB при PAUSE заморожен (idle-дамп HB=0), требование роста даст
   `Result=0xEEEE0280` и откат ВСЕХ усилителей до первого потока — приёмка §4E не стартует. Если HB всё же
   растёт при PAUSE — ворота просто не мешают, рост виден в `Hb0/Hb1` и в мониторе на потоке.
2. **DspMonitor: stall-проверка HB только при активном фронте** (план D: «монитор оставить как есть»).
   Причина: приёмка §4E требует «на стопе `MboxRun`=1 (PAUSED), **Fault не растёт**» — если HB при PAUSE стоит,
   неизменённый монитор поднимал бы `Fault=0x1` через 2 тика и убивал бы усилители во время обычной паузы
   («RESUME/PAUSE в обход фронтов» — teardown тут же). При `DspLife=0` монитор работает ровно как в p2.
3. **Повтор PAUSE после PUP_DONE при DspLife не делается** (план C требует убрать повтор RESUME; повтор PAUSE
   планом не описан). Если ACK PAUSE задержался — `MboxRun` в DspFinalCheck покажет фактический статус;
   жизнь подтверждается статусом PAUSED, а не ACK.

---

## 5. Сборка (WSL Ubuntu-24.04, clang 18.1.3, lld-link, WDK 10.0.28000.2526)

Рецепт — `p3\src\build.sh` (байт-в-байт как p2; шаг подписи отключён — подпись делает координатор).

| Файл | SHA1 | Размер |
|---|---|---|
| `p3\out\elishwav-p3.unsigned.sys` | `59BF7E7EFC83040A637EAD69E8C9BA27615FC2E6` | 168 960 байт |
| `p3\diff-dsp.h.diff` | (301 строка, полный unified p2→p3) | |
| `p3\diff-plat.c.diff` | (56 строк) | |

**Ошибок нет. Предупреждение ровно одно, предсуществующее** (не связано с правками, есть в p1/p2):
`minwave.cpp(257,37): missing field 'Data2' initializer` (`ElwWildcard = { 0 }`).

Эталоны: `p2\out\elishwav-p2.unsigned.sys` = `72EBD9C5...`, 166 912 байт (размер вырос на 2 КБ — новые функции);
развёрнутый на планшете `elishwav b99f4aa4` (DriverStore). Исходники p2 не изменялись; `p3\src\elishwav.sys`
перезаписан самим build.sh (шаг `cp` в песочнице) — это артефакт сборки, не правка.

---

## 6. Как проверять на устройстве

Предусловия (одна правка на одну загрузку, под kd): `DspEnable=1`, `DspMask=4` (BRL), громкость/буст НЕ поднимать;
`DspLife` в реестре не нужен (=1 по умолчанию); при старте с прежним драйвером — `StartOverride` снять (CLAUDE.md п.7).

**Загрузка (до тишины):**
- `DspBRL_Result=0`, `DspBRL_HaloState=2` (RUN — гипотеза; если не 2 — смотреть `HaloPolls` ≈ 13000+ = таймаут
  15 с, значение `HaloState` прислать — поправим константу), `DspBRL_HaloPolls` мал (единицы/десятки — RUN достигнут быстро);
- `DspBRL_Mbox=1` (PAUSED после загрузки!), `DspBRL_MboxRun=1` (в DspFinalCheck), `DspBRL_CalRRb=9538`,
  `DspBRL_PlayStarts=0`, `DspBRL_PlayStops=0`, `DspCfgLife=1`;
- НЕ должно быть: `Result=0xEEEE0283` (MBOX ≠ PAUSED), `Result=0xEEEE0280` (HB — при DspLife не выставляется).

**Старт потока (§4E; тон 1 кГц ~15 с, поток не останавливать):**
- у всех 8 (при `DspMask=0xFF`): `Dsp*_MboxRun=0` (RUNNING), `Dsp*_PlayStarts` растут, `Dsp*_MboxRc=0`;
- `DspBRL_TempChg>0` (CSPL_TEMPERATURE меняется), `DspBRL_PwrMax`/`ExcMax` живые, `DspBRL_Result=0`, слышен тон;
- на фронте `Dsp*_PlayStarts` увеличивается ровно на 1 (возврат из PAUSE — снова +1: TopUp идёт тем же фронтом).

**Стоп потока (пауза/стоп):**
- `Dsp*_MboxRun=1` (PAUSED), `Dsp*_PlayStops` растут, **`Dsp*_Fault` не растёт** (нет 0x1 от HB), `DspOkMask` сохраняется;
- повторный RUN: `MboxRun` снова 0, звук возвращается.

**Откат без замены драйвера:** `DspLife=0` (DWORD в Device Parameters) + disable/enable — старое поведение p2
(RESUME на загрузке, `MboxRun=0` после загрузки, фронтов нет). Эхо: `DspCfgLife=0`.

**Если тишина сохранится** (гипотеза H1 отчёта не подтвердится) — следующие пробы уже есть в коде:
`DspDacSrc=1` (H2), `DspRxMode=1` (H4), `DspRawDump=1` против Android (H3), `DspMask=0xFF`.

---

## 7. Риски

- **средний:** `HALO_STATE_CODE_RUN=2` — гипотеза по дампам (константы в дереве нет). Обойдено логом и таймаутом;
  при ошибке — 15 с задержки на усилитель при загрузке (8 усилителей ≈ +2 мин максимум) и `HaloState` в реестре.
- **средний:** HB при PAUSE может стоять (и тогда план «heartbeat растёт» невыполним буквально). Обойдено:
  ворота DspFinalCheck при DspLife = `MboxRun==PAUSED`, монитор вне потока HB не режет. Если HB на потоке
  не растёт — `Fault=0x1` как раньше (настоящий отказ).
- **низкий:** mute в `DspPath` при каждом PlayStart + `ApplyVolumes` сразу после — микропауза цифры на старте
  (анти-pop), уровни не выше текущих. Буст/AMP_GAIN пишутся те же безопасные значения, что и на загрузке.
- **низкий:** при `DspMask=0xFF` загрузка 8 усилителей с ожиданием RUN — дольше (до 15 с/усилитель при сбое).
- Уровни/буст/AMP_GAIN не повышались; stage1-путь и поведение без DSP не менялись (`DspEnable=0` — diff не касается).

## 8. Что не сделано

- Не проверено на железе (только сборка и статический разбор) — прогоны по §6.
- `CSPL_MBOX_CMD_HIBERNATE/OUT_OF_HIBERNATE` (suspend/resume §1.4 отчёта) не трогали — вне плана A–D.
- Стример DSP1_STRMARB (гипотеза H3) не трогали — отдельная проба.
