# D5 «audio-dsp» — отчёт (mimo-dev, 2026-11-05)

Задача: два отдельных патча elishwav — p1 «дефолт DspRawDump=0 при отсутствии значения в реестре»,
p2 (поверх p1) «ASPRX1/2 + мониторы VMON/IMON/... ДО CORE_EN, как в K81». Сборки unsigned в WSL по build.sh.

Песочница `C:\elish-pc\work\dev\d5-audio\`:
- `src\` — нетронутая копия `data\share\src\elishwav` (эталон для diff; оригиналы в `data\` не менялись)
- `p1\src\`, `p2\src\` — рабочие копии; `p1\out\`, `p2\out\` — выходы сборок; `diffs\` — diff-файлы

---

## p1 — DspRawDump=0 по умолчанию

**Результат: патч ПУСТ (`diffs\p1.diff`, 0 байт). Требуемое поведение уже реализовано в исходнике.**

- **ФАКТ:** `src\dsp.h:239` — `c->DspRaw = RegGet(c, L"DspRawDump", 0) ? 1 : 0;`
  третий аргумент `0` сверен побайтово (hex строки: `2C 20 30 29` = `, 0)`).
- **ФАКТ:** `src\plat.c:200-214` — `RegGet(c, name, def)`: если значения нет в реестре (или оно не
  REG_DWORD/не 4 байта), возвращается `def`. Значит при отсутствии `DspRawDump` в Device Parameters
  драйвер берёт 0 — отладочный режим выключен.
- **ФАКТ:** `src\dsp.h:212-251` — `DspReadCfg` читает параметры; вызывается безусловно в
  `PlatStart` (`src\plat.c:1083`) до старта потоков (`plat.c:1105-1107`). Других читателей
  `DspRawDump` в коде нет (grep по всему дереву исходников).
- **ФАКТ:** так и задокументировано: `src\DESIGN.md:232` «DspRawDump = 1 (по умолчанию 0…)»,
  `data\xe\elish-audio\cs35l41-dsp\STAGE3_REPORT.md:473` — таблица параметров, «По умолч. 0».

### Почему отладочный режим всё-таки включён на планшете (и как его выключить)

- **ФАКТ:** в реестре планшета значение прописано ЯВНО = 1: `data\xe\elish-audio\PLAN.md:132`
  («Параметры: … DspRawDump=1»), экспорт `data\xe\elish-audio\cs35l41-dsp\android-regs\win_raw.reg:337`
  (`"DspRawDump"=dword:00000001`), `work\mimo\audit.report.md:78` («в реестре, журнал п.28 ставил»).
  Это пережиток STAGE3-диагностики.
- **Вывод:** правка кода/сборки НЕ выключит режим, пока в реестре стоит 1. Действие координатора на
  устройстве (шаг 0 из `work\mimo\audio-parity.report.md:89`): в
  `HKLM\SYSTEM\CurrentControlSet\Enum\ACPI\ELSH3541\0\Device Parameters` удалить значение
  `DspRawDump` (или dword:0), disable/enable устройства. После этого действует дефолт 0 (уже есть).
  Проверка выключения: `DspCfgRawDump` = 0 (эхо эффективного значения, `plat.c:1099`), `DspRawRuns`
  не растёт, отсутствуют `DspBRL_RawIdle/Raw0/Raw`, период опроса VolWorker ≈ `DspMonMs` = 2000 мс,
  а не ≤250 мс (`plat.c:537-545`).
- **ГИПОТЕЗА:** формулировка задания исходила из предположения, что дефолт в коде ≠ 0
  (строка `DESIGN.md:232` начинается с «DspRawDump = 1» — читается наоборот). Дефолт 0 стоит во всех
  версиях исходника; в развёрнутом `elishwav b99f4aa4` тоже (ГИПОТЕЗА: сборка 11/2 23:16:04 сделана от
  исходника 23:15:06 — таймстампы; строка с `, 0)` присутствует как контекст в
  `data\xe\elish-audio\dsp-fix\elishwav-dsp.diff:41`, который диффится именно об этот исходник).
- Если координатор хочет выключить режим ЖЁСТКО (игнорируя реестр =1, без правки реестра) — это
  отдельная однострочная правка `c->DspRaw = 0;`. Её НЕ делал: противоречит «если значения нет в
  реестре» и ломает запланированную диагностику rawdiff (`audio-parity.report.md:94` — снятие
  `DspBRL_Raw` при DspRawDump=1).

**Сборка p1** — контрольная пересборка базы (код идентичен `src\`), чтобы был бинарь под эту ступень.

---

## p2 — ASPRX1/2 и мониторы ДО CORE_EN (поверх p1)

**Изменение: одно место — `DspAmpUp` в `dsp.h`.**

- Было (база, `dsp.h:469-488`): MPU → скорости → **CORE_EN (:472)** → 5 мс → DspPath →
  включение ASPRX1/2 + CLASSH + мониторов (**:483-486**) → mailbox → power-up (GLOBAL_EN).
- Стало (`p2\src\dsp.h:469-493`): включение **ASPRX1/2** (SP_ENABLES биты 16/17) + **мониторов**
  (PWR_CTRL2_DSP_MONITORS) → MPU → скорости → **CORE_EN (:480)** → 5 мс → DspPath → CLASSH →
  mailbox → power-up.

Почему так (эталон K81, `data\xe\elish-audio\cs35l41\ref\xiaomi-k81\cs35l41.c`):
- **ФАКТ:** ASPRX1/2 — `SND_SOC_DAPM_AIF_IN(..., CS35L41_SP_ENABLES, 16/17, 0)` — K81:1914-1915;
  VMON/IMON/VPMON/VBSTMON/TEMPMON — `SND_SOC_DAPM_ADC(..., CS35L41_PWR_CTRL2, 12/13/8/9/10, 0)` —
  K81:1921-1925. Совпадает с нашими масками: `CS35L41_ASP_RX1_EN=0x10000` (bit16),
  `CS35L41_ASP_RX2_EN=0x20000` (bit17), `CS35L41_PWR_CTRL2_DSP_MONITORS = VMON|IMON|VPMON|VBSTMON|TEMPMON`
  — `src\cs35l41_regs.h:206-210, 272-273, 768-769`.
- **ФАКТ:** DSP1 — `SND_SOC_DAPM_OUT_DRV_E(..., cs35l41_dsp_load_ev, POST_PMU|PRE_PMD)` — K81:1909-1911;
  маршруты «DSP1» ← IMON/VMON/VBSTMON/VPMON/TEMPMON ADC — K81:2031-2035; мониторы ← ASPRX1 — K81:2021-2025.
  То есть входные виджеты включаются ДО «DSP1».
- **ФАКТ:** в POST_PMU `cs35l41_dsp_load_ev` вызывает `wm_adsp_event` (K81:167-170) — это и есть наш
  E-блок «MPU → скорости → CORE_EN» (комментарий базы `dsp.h:469` «[K81 wm_adsp_event POST_PMU]»).
  Значит входы должны быть включены до E целиком — вставка сделана в начало E (до MPU), а не только
  до строки CORE_EN. Если нужна строгая позиция «между rates и CORE_EN» — перенос на 2 строки ниже, скажите.
- **ФАКТ:** Main AMP в K81 включается после (POST_PMU: pup patch → GLOBAL_EN → 1 мс — K81:1830-1839);
  у нас power-up (H) оставлен после mailbox без изменений.

Что НЕ трогали («остальной порядок не менять», громкость/усиление/буст — запрещено):
- CLASSH (PWR_CTRL3 bit4) остался в G, там же где был (после CORE_EN, до mailbox). Задание перечисляет
  только ASPRX и `PWR_CTRL2_DSP_MONITORS`; в K81 CLASS H — отдельный ADC-виджет (K81:1926) и **не входит
  в зависимости DSP1** (K81:2031-2035), а у нас он дополнительно пишется в `cs35l41_dsp_power_up_pre`
  (`cs35l41_dsp_seq.h:248`) перед GLOBAL_EN — т.е. до старта каскада в любом случае.
- DspPath (F), `cs35l41_dsp_path` (уровни/буст), `cs35l41_dsp_power_up_pre` (H), mailbox-логика,
  DspFinalCheck — без изменений.
- Код ошибки перенесённого блока оставлен `DSP_S_PATH` (0xEEEE0260) как в базе — семантика
  `Dsp<PFX>_Result` сохранена.

### Полный p2-diff (diffs\p2.diff)

```diff
--- p1/src/dsp.h
+++ p2/src/dsp.h
@@ -466,7 +466,15 @@
         st = DSP_ERR(DSP_S_CAL); goto out;
     }
 
-    /* E: MPU → скорости → CORE_EN [K81 wm_adsp_event POST_PMU] */
+    /* E: входы DSP включаются ДО запуска ядра — порядок DAPM K81: ASPRX (AIF_IN, SP_ENABLES
+     * биты 16/17) и VMON/IMON/... (ADC, PWR_CTRL2_DSP_MONITORS) раньше "DSP1" (OUT_DRV,
+     * POST_PMU = wm_adsp_event) [K81:1914-1925, 2021-2035] */
+    if (!AmpUpd(c, t, CS35L41_SP_ENABLES, CS35L41_ASP_RX1_EN | CS35L41_ASP_RX2_EN,
+                CS35L41_ASP_RX1_EN | CS35L41_ASP_RX2_EN) ||
+        !AmpUpd(c, t, CS35L41_PWR_CTRL2, CS35L41_PWR_CTRL2_DSP_MONITORS, CS35L41_PWR_CTRL2_DSP_MONITORS)) {
+        st = DSP_ERR(DSP_S_PATH); goto out;
+    }
+    /* MPU → скорости → CORE_EN [K81 wm_adsp_event POST_PMU] */
     if (!WRSEQ(cs35l41_halo_mpu_cfg) || !UPDSEQ(cs35l41_halo_rates)) { st = DSP_ERR(DSP_S_CORE); goto out; }
     UsDelay(CS35L41_HALO_RATE_SETTLE_US);
     if (!UPDSEQ(cs35l41_halo_start)) { st = DSP_ERR(DSP_S_CORE); goto out; }
@@ -476,14 +484,11 @@
     /* F */
     if (!DspPath(c, t, i)) { st = DSP_ERR(DSP_S_PATH); goto out; }
 
-    /* G: как DAPM K81: ADC-мониторы и ASPRX (виджеты adc/aif) включаются раньше "DSP1" (out_drv,
-     * POST_PMU = CORE_EN + mailbox), а AMP_EN / GLOBAL_EN ("Main AMP") — после.
+    /* G: Class-H (PWR_CTRL3) остаётся здесь (порядок не меняли); AMP_EN / GLOBAL_EN ("Main AMP") —
+     * в H, после mailbox [K81 main_amp_event POST_PMU].
      * RDY_FOR_REINIT → REINIT, иначе RESUME [K81 cs35l41_dsp_load_ev]. Если ACK нет до GLOBAL_EN —
      * повторяем после PUP_DONE (цифра всё ещё MUTE, так что это безопасно). */
-    if (!AmpUpd(c, t, CS35L41_SP_ENABLES, CS35L41_ASP_RX1_EN | CS35L41_ASP_RX2_EN,
-                CS35L41_ASP_RX1_EN | CS35L41_ASP_RX2_EN) ||
-        !AmpUpd(c, t, CS35L41_PWR_CTRL3, CS35L41_CLASSH_EN, CS35L41_CLASSH_EN) ||
-        !AmpUpd(c, t, CS35L41_PWR_CTRL2, CS35L41_PWR_CTRL2_DSP_MONITORS, CS35L41_PWR_CTRL2_DSP_MONITORS)) {
+    if (!AmpUpd(c, t, CS35L41_PWR_CTRL3, CS35L41_CLASSH_EN, CS35L41_CLASSH_EN)) {
         st = DSP_ERR(DSP_S_PATH); goto out;
     }
     AmpRd(c, t, CS35L41_CSPL_MBOX_STS, &pre);
```

---

## Сборки (WSL Ubuntu-24.04, build.sh: clang-cl + lld-link, WDK 10.0.28000.2526)

- Выход unsigned: шаг подписи (osslsigncode, ~/nvtbb-cert2) в рабочих копиях build.sh отключён
  (подпись запрещена правилами блока; подпись делает координатор). Это изменение инфраструктуры
  сборки, НЕ часть патча: `diffs\p1-buildsh.diff`.
- Ошибок нет. Предупреждение ровно одно, **предсуществующее** (не связано с правками):
  `minwave.cpp(257,37): missing field 'Data2' initializer` (строка `ElwWildcard = { 0 }`).

| Файл | SHA1 |
|---|---|
| `p1\out\elishwav-p1.unsigned.sys` (166912 байт) | `836404E9DE22D970A1DA81ADCB98283EFEE661A1` |
| `p2\out\elishwav-p2.unsigned.sys` (166912 байт) | `72EBD9C568F08B8046E5336D614DDA1D2E426E4F` |
| `diffs\p1.diff` (пустой) | `DA39A3EE5E6B4B0D3255BFEF95601890AFD80709` |
| `diffs\p2.diff` | `EC341E1E25529EC4ACA76A347027BFF164AE92A1` |
| `diffs\p1-buildsh.diff` | `EA3C7A507CE3B5B5A4AB9E7200E2CDD15B87A943` |

Эталоны для сравнения: исходный `src\elishwav.sys` (прежняя подписанная сборка 11/3) — SHA1
`EDFE98A046F08FC6FA26814D77D1CB756038ECCF`, 169216 байт; развёрнутый на планшете
`data\share\pkg-elishwav-dsp\elishwav.sys` — SHA1 `B99F4AA402EB286A3DE83569B110AA43BEC1AB35`
(PLAN.md:132 «elishwav b99f4aa4 в DriverStore»).

---

## Как проверить на планшете

Предусловия (одна правка на одну загрузку, под kd, как в задании): `DspEnable=1`, `DspMask=4`
(только BRL), громкость/буст НЕ поднимать. Перед p1/p2 выполнить чистку реестра
(`DspRawDump` → удалить/0, disable/enable) — иначе отладочный режим останется и запутает проверку.

**p1** (контрольная; код идентичен базе — регрессий быть не должно):
- DSP-логика не изменилась: `DspBRL_Result=0`, `DspBRL_CalRRb=9538`, `DspBRL_Hb0/Hb1` растут,
  `DspBRL_Temp` = `0x64000` (стоит), `DspBRL_TempChg` = 0, `DspBRL_ExcMax` = `0x1B58`
  (базовые значения: PLAN.md:138-139).
- Отладочный режим выключен: `DspCfgRawDump=0`, `DspRawRuns` не растёт, нет `DspBRL_RawIdle/Raw0/Raw`,
  опрос VolWorker раз в ~2000 мс, а не ≤250 мс.

**p2** (главный тест гипотезы «тишина из-за поздних входов», answer-cspl-silence.md:9-17):
- Воспроизведение (тон 1 кГц ~15 с, поток не останавливать), читать `DspBRL_Temp`
  (CSPL_TEMPERATURE 0x02800260), `DspBRL_TempChg`, `DspBRL_ExcMax`.
- **Ожидание: температура CSPL начинает меняться** — `Temp` ≠ `0x64000`, `TempChg` ≠ 0, `ExcMax`
  сдвигается с пола `0x1B58` («модель катушки обновляется»). Сопутствующее: `DspBRL_Result=0`,
  `DspBRL_Mbox=0` (RUNNING), `MboxEarly=0` (ACK до GLOBAL_EN), `PupPolls` < лимита, Hb растёт.
- Если `Temp` осталась `0x64000` — гипотеза порядка входов ослабляется; следующие пробы из
  answer-cspl-silence.md: `DspRxMode=1` (слоты), `DspNoiseGate=0` (гейт), сырой дамп против
  Android (`rawdiff.py`), `DspMask=0xFF` — по одному биту (почему 0xFF не стартует — неизвестно).

---

## Откат

- Прежний драйвер — в DriverStore (копия: `data\share\pkg-elishwav-dsp\elishwav.sys`,
  SHA1 `B99F4AA402EB286A3DE83569B110AA43BEC1AB35`). Вернуть его же или p1-сборку, disable/enable;
  при переходе со старого образа — снять `StartOverride` (CLAUDE.md, правило 7).
- p2 откатывается к p1/базе одной заменой .sys — патч единственный и обратимый.

---

## Риски

- **p2, низкий:** мониторы/ASPRX включаются на ~10–20 мс раньше (до MPU) — так же, как в K81.
  Если CORE не стартует, ошибка теперь может выстрелить до MPU: `DspBRL_Result=0xEEEE0260`
  (DSP_S_PATH) вместо `0xEEEE0250` (DSP_S_CORE) — для нового порядка это нормальная диагностика.
- **p2, средний:** главная причина тишины DSP не доказана (answer-cspl-silence.md:1
  «Причина пока не доказана»; audio-parity.report.md:121). p2 проверяет гипотезу №1 — не гарантия звука.
- Громкость/усиление/буст не поднимали: динамики без подтверждённой защиты; `DspAmpGain=18` и цифра
  0 дБ — только после заработавшей CSPL (audio-parity.report.md:27, 114).
- unsigned-сборки ставить только тестовой подписью (координатор); я подписывал ничего.

## Что не сделано

- CLASSH не переносили (см. p2) — если нужно полное соответствие K81 (CLASS H как ADC вместе с
  мониторами, K81:1926) — дополнительная однострочная правка.
- Реестр планшета (`DspRawDump=1`) — правит координатор (я без доступа к устройству).
- Вариант «форс-0» DspRawDump (игнор значения реестра =1) — не делал, см. p1.
- Не проверял на железе (только сборка и статический разбор) — прогоны по плану выше.
