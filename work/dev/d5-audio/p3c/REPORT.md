# p3c — исправление дефектов ревью p3b (elishwav, DspLife-фронт)

Задача: минимальные правки 5 пунктов ревью p3b. Песочница `work\dev\d5-audio\p3c\`,
исходники скопированы из `p3b\src` по одному файлу без `*.orig` (и без `*.bak*`/`*.pre-*`
в src — они не участвуют в сборке; `smmu.h.bak-smr8`, `minwave.cpp.pre-intersect`
скопированы как есть). `p3b` не тронут. Уровни/буст/AMP_GAIN не менялись.
Путь `DspLife=0` (загрузка/RESUME/GLOBAL_EN в H, поведение p2) не тронут (п.5).

Изменённые файлы: `src/plat.c`, `src/dsp.h`. Полные diff'ы: `diff-plat.c.diff`, `diff-dsp.h.diff`
(ниже — фрагменты). Единственный артефакт вне исходников: `enc-test.txt` (проверка кодировки
UTF-8 перед правками кириллических комментариев; удаление запрещено, оставлен на месте).

---

## Пункт 1 (высокий) — порядок DspPlayOn / ApplyVolumes на run-фронте

**Дефект (p3b, plat.c:998-1000):** `ApplyVolumes` вызывался ДО `c->DspPlayOn = run`, а
`ApplyVolumes` (plat.c:525, `[D2]`) пропускает DSP-усилители при `!DspPlayOn` → после
`DspPlayStart` (который ставит `AmpVolCur=MUTE`) размьюта не происходило до ближайшего
события громкости.

**Исправлено:** `plat.c:1003-1006` — `c->DspPlayOn = run` теперь строго **до** `ApplyVolumes`;
в ветке `!c->AmpsReady` флаг тоже выставляется (else-ветка).

```diff
                     }
+                    /* [1] флаг строго ДО ApplyVolumes: иначе [D2] пропускает DSP-усилители при !DspPlayOn
+                     * и после DspPlayStart размьюта не происходит. Стоп-фронт: ApplyVolumes не зовём
+                     * вовсе — громкость на стопе не поднимаем. */
+                    c->DspPlayOn = run;
                     if (run) ApplyVolumes(c);
+                } else {
+                    c->DspPlayOn = run;
                 }
-                c->DspPlayOn = run;
                 AmpUnlock(c);
```

**Стоп-фронт (громкость не поднимать) — проверено (FACT по коду):**
`ApplyVolumes` на стоп-фронте не вызывается вовсе (`if (run) ApplyVolumes(c)`), т.е.
`DspPlayStop` оставляет `AmpVolCur=MUTE`, и ни одна ветка фронта громкость не пишет.
Поздний `VolWorker`-`ApplyVolumes` (EvVol) пропускает DSP-усилители по [D2] при
`!DspPlayOn` — mute держится. Усилители этапа 1 (не DSP) пишутся как в p2 — не трогали.

---

## Пункт 2 (средний) — DspPlayStop из DspMonitor/Worker: поток, параллельность, двойной стоп

**(а) Честно о потоке (FACT по коду p3b/p3c):** `DspPlayStop` вызывается из `DspMonitor`
(`dsp.h:1013` в p3c) в потоке **VolWorker** (`plat.c:556/562` — таймаут/`DspRawTick` →
`DspMonitor`), а не в Worker. Уровень PASSIVE (VolWorker — системный поток, ожидание
`KeWaitForMultipleObjects`), всё под `AmpLock` (KMUTEX): `DspMonitor` берёт `AmpLock`
на входе (`dsp.h:897`), фронт потока в Worker держит `AmpLock` вокруг цикла
Start/Stop (`plat.c:983-1007`). Это допустимо (mailbox/I2C — PASSIVE-операции), но
стоп выполняется не в том потоке, где выполняется фронт — это было так и в p3b.

**(б) Дважды/параллельно:**
- *Параллельно* исключено (FACT): оба пути идут под одним `AmpLock` — сериализация.
- *Дважды* исключено маской **`DspStopMask`** (новое поле, `plat.c:161`):
  - `DspPlayStop` (`dsp.h:689,692`): при уже установленном бите — выход (`StopSkip=1`);
    после входа бит закрепляется.
  - `DspQuickOff` (`dsp.h:722,725`) — то же (`StopSkip=2`).
  - `DspPlayStart` (`dsp.h:641`) снимает бит.
  - Инициализация `plat.c:1134` (`= 0`, «ни один не остановлен»).
  Типовой сценарий двойного стопа: Worker-стоп-фронт останавливает все DSP-усилители,
  затем монитор находит отказ уже остановленного вуфера → второй `DspPlayStop`
  пропускается. Обратный порядок (монитор остановил → Worker) и так фильтруется
  `DspOkMask`/`AmpMode!=DSP` в цикле фронта, маска — вторая линия защиты.

---

## Пункт 3 (средний) — ветка вуфера в мониторе: AmpOn, живой/мёртвый DSP

**Дефект (p3b, dsp.h:966-973):** безусловный `DspPlayStop` при любом отказе; для мёртвого
DSP `DspMbox(PAUSE)` ждал бы ACK до 10 опросов (`dsp.h:296`).

**Исправлено:** `dsp.h:1003-1015`:
- `DspPlayStop` только при **AmpOn** (`c->AmpOn & (1u << i)`);
- DSP жив (отвечает) → полный `DspPlayStop` (mute → GLOBAL_EN=0 → AMP_EN=0 → PAUSE → …);
- DSP мёртв (`fault & (DSP_F_HB | DSP_F_IO)` — heartbeat завис / I2C-канал молчит —
  либо есть накопленные ошибки mailbox `c->DspMboxErr[i]`) → **`DspQuickOff`**
  (`dsp.h:719-737`): сразу `mute + GLOBAL_EN=0 + AMP_EN=0`, **без PAUSE** и без опросов
  mailbox; GLOBAL_EN=0 пишется напрямую, без ожидания PDN_DONE (100 мс).

```diff
-                /* D3: вуфер с отказом DSP — полный стоп «как DspPlayStop» при AmpOn: ... */
                 c->AmpMode[i] = ELW_AM_MUTED;
-                DspPlayStop(c, i);
+                if (c->AmpOn & (1u << i)) {
+                    if ((fault & (DSP_F_HB | DSP_F_IO)) || c->DspMboxErr[i])
+                        DspQuickOff(c, i);      /* DSP мёртв: без PAUSE */
+                    else
+                        DspPlayStop(c, i);      /* DSP отвечает: полный стоп */
+                }
```

Комментарий p3b «полный стоп … при AmpOn» фактически не проверял AmpOn — теперь проверяет.
Классификация «мёртвый»: `DSP_F_HB` (heartbeat stalled ≥2 тика) или `DSP_F_IO` (I2C-чтения
падают ≥3) или `DspMboxErr[i] > 0` (mailbox уже не отвечал на RESUME/PAUSE). При
`DSP_F_CSPL`/`DSP_F_MPU` (DSP отвечает, но в ошибке) — полный стоп, PAUSE уместен.

---

## Пункт 4 — проверка AmpUpd(AMP_EN) и DspGlobalEn(TRUE) в DspPlayStart

**Дефект (p3b, dsp.h:662-663):** результаты `AmpUpd(AMP_EN)` и `DspGlobalEn(TRUE)`
игнорировались.

**Исправлено:** `dsp.h:663-673` — оба результата проверяются (короткое замыкание: при
отказе `AMP_EN` `GLOBAL_EN` не поднимаем — порядок [HDA play_done :573-577]):
при ошибке — счётчик `DspEnErr[i]` (`plat.c:164`, реестр `Dsp<PRFX>_EnErr`) + лог
`Dsp<PRFX>_EnErr` + **fallback-глушение этого усилителя**: запись `AMP_DIG_VOL_CTRL=MUTE`,
`AmpVolCur[i]=DspMuteReg`, `AmpMode[i]=ELW_AM_MUTED` — дальше и `ApplyVolumes` его не
тронет ([D2] пропускает MUTED), и монитор пропустит (цикл только по `ELW_AM_DSP`).

---

## Пункт 5 — путь DspLife=0 не трогать (поведение p2)

**Соблюдено (FACT по diff):** не изменены: `DspReadCfg`/`DspFwLoad` ветки `DspLife=0`
(GLOBAL_EN в H, RESUME один раз на загрузке, `DspFinalCheck`-ветки), фронт потока в
Worker по-прежнему полностью под `if (c->DspLife && …)` (`plat.c:980`), т.е.
`DspPlayStart`/`DspPlayStop` из Worker при `DspLife=0` не вызываются.
Нюанс (честно): `DspPlayStop`/`DspQuickOff` из **монитора** — общий код для обоих
режимов (так было и в p3b, где D3 применили к обоим режимам); пункты 2/3 меняют эту
общую ветку и для `DspLife=0` тоже (там это safety-логика отказа, а не путь жизненного
цикла). Путь жизненного цикла `DspLife=0` не тронут.

---

## Diff p3b → p3c (сводный)

Полные: `diff-plat.c.diff` (42 строки), `diff-dsp.h.diff` (96 строк).
Файл:строка по пунктам:

| Пункт | Файл:строка (p3c) | Что |
|---|---|---|
| 1 | plat.c:999-1008 | `c->DspPlayOn = run` до `ApplyVolumes`; else-ветка для `!AmpsReady` |
| 2 | plat.c:161, 1134 | поле `DspStopMask`, инициализация |
| 2 | dsp.h:689, 692 | guard/установка маски в `DspPlayStop` |
| 2 | dsp.h:722, 725 | guard/установка маски в `DspQuickOff` |
| 2 | dsp.h:641 | снятие маски в `DspPlayStart` |
| 3 | dsp.h:719-737 | новый `DspQuickOff` (mute+GLOBAL_EN=0+AMP_EN=0, без PAUSE) |
| 3 | dsp.h:1003-1015 | ветка вуфера: AmpOn, живой→DspPlayStop, мёртвый→DspQuickOff |
| 4 | plat.c:164, 1131 | счётчик `DspEnErr[8]` + обнуление |
| 4 | dsp.h:663-673 | проверка `AmpUpd(AMP_EN)`/`DspGlobalEn(TRUE)`, fallback-глушение |

---

## Сборка

- WSL: `bash -x build.sh` (clang-cl + lld-link, ARM64, WDK 10.0.28000 / KMDF 1.17),
  `OUT=out-wsl` внутри песочницы. Лог: `build.log`.
- Выход: `out\elishwav-p3c.unsigned.sys` (= `out-wsl\elishwav.unsigned.sys`),
  размер **170496** байт, **SHA1 = 9cd32a85b0d6542a3125c7d920b0580ab2523ba4**.
- Предупреждения: ровно одно, прежнее — `minwave.cpp(257,37): missing field 'Data2'
  initializer` (было в p3b, не наш код). Ошибок нет. Подпись не выполнялась
  (osslsigncode запрещён — координатор).

## Как тестировать на устройстве

1. Деплой подписанного `elishwav-p3c.unsigned.sys` (подпись — координатор), `DspEnable=1`,
   `DspLife=1`, перезагрузка.
2. **П.1:** запустить воспроизведение → звук должен появиться сразу после старта потока,
   без задержки до первого события громкости. Проверка: `Dsp*_PlayStarts` растут,
   `AMP_DIG_VOL_CTRL` у DSP-усилителей != MUTE во время RUN. Стоп → тишина; `Dsp*_PlayStops`
   +1, громкость в реестре не менялась на стопе (`VolWrites` не растёт от стопа).
3. **П.2:** серия RUN/STOP/PAUSE — `Dsp*_PlayStops` растёт не более чем по одному на фронт;
   при повторном стопе уже остановленного (симуляция отказа монитора) появится
   `Dsp<PRFX>_StopSkip` и `PlayStops` не увеличится.
4. **П.3:** если монитор поднимет `Dsp*_Fault` у вуфера: при живом DSP — `PlayStops` +1 и
   `PdnPolls` мал (полный стоп); при мёртвом — `Dsp*_QuickOff=1`, `PlayStops` +1,
   `Mbox`/`MboxRc` **не** пишутся (нет ожидания PAUSE).
5. **П.4:** `Dsp*_EnErr` остаётся 0 в норме; при ошибке включения — `EnErr` растёт,
   усилитель в `AmpMode=MUTED`, звука с него нет, остальные играют.

## Риски

- **R1 (HYPOTHESIS):** классификация «мёртвый DSP» (`DSP_F_HB | DSP_F_IO | DspMboxErr[i]`)
  — трактовка «heartbeat/mbox fail» из ревью; если mbox-ошибка была разовой и
  восстановился, ветка будет брать `DspQuickOff` (без PAUSE) — безопасно (только
  mute/питание), но release ошибок защиты и VMON/IMON при этом не отрабатываются.
- **R2 (FACT):** `DspQuickOff` не пишет `PROTECT_REL_ERR_IGN`-release и не гасит
  VMON/IMON — для мёртвого DSP это осознанный компромисс (задача: «сразу mute +
  GLOBAL_EN=0 + AMP_EN=0»); при следующем старте `DspPlayStart`/`DspPath` всё настраивает.
- **R3 (FACT):** при ошибке `AMP_EN`/`GLOBAL_EN` (п.4) усилитель уходит в `ELW_AM_MUTED`
  до перезапуска драйвера (фронт и монитор его больше не трогают) — так задумано
  («fallback-глушение этого усилителя»), но самоисцеления нет.
- **R4 (FACT):** `DspPlayStop` из монитора выполняется в потоке VolWorker — так и было в
  p3b; сериализован `AmpLock`, IRQL PASSIVE. Осознанно оставлено (п.2а).
