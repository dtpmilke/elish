# D5 p3b — исправление дефектов ревью p3 (mimo-dev, 2026-11-05)

Задача: исправить дефекты ревью p3 (`p3\REPORT.md`, список D1–D7) в elishwav.
Эталон: `C:\elish-pc\data\share\drv\linux-ref\v6.6\sound\pci\hda\cs35l41_hda.c` (HDA) и
`sound\soc\codecs\cs35l41-lib.c` (lib, `cs35l41_global_enable`).

Песочница `C:\elish-pc\work\dev\d5-audio\p3b\`:
- `src\` — копия `p3\src` с правками (dsp.h, plat.c); `src\dsp.h.orig`, `src\plat.c.orig` — копии
  исходных файлов до правок (для дифов; новые файлы, удаление запрещено — остались);
- `diff-dsp.h.diff`, `diff-plat.c.diff` — полные unified diff p3→p3b (также в §3);
- `out\elishwav-p3b.unsigned.sys` — выход сборки; `out-wsl\` — артефакты сборки (obj/map);
- `build.log` — полный лог сборки (bash -x: команды clang/lld-link, warning, shasum);
- `src\build.sh` — рецепт p3 без изменений (unsigned; подпись — координатор).

Оригиналы (`data\share\src`, `data\xe`, `p3\`, `docs\`) не изменялись; чтение — только эталонов
`data\share\drv\linux-ref\…` и Android-дампов `data\xe\elish-audio\cs35l41-dsp\android-regs\`.

---

## 1. По каждому дефекту: что сделано (файл:строка → Linux путь:строка)

### D1 (высокий) — GLOBAL_EN по логике cs35l41_global_enable

Разбор эталона (FACT): `cs35l41_global_enable` [cs35l41-lib.c:1195–1349] для нашего типа буста
(внутренний буст = ветка INT_BOOST :1272–1288) пишет: `PWR_CTRL1` GLOBAL_EN (update_bits),
затем ждёт `IRQ1_STATUS1 & PUP_DONE/PDN_DONE` (read_poll_timeout 1000 мкс / 100000 мкс),
очищает статус записью `IRQ1_STATUS1`. Ранний выход, если бит уже в нужном состоянии
[:1218–1224]. Ветки SHD/EXT_BOOST (:1227–1271, :1289–1341) содержат mdsync-последовательности
с задержками 3000 мкс и «safe↔active»-патчи — у нас их аналог: `cs35l41_pup_patch`/`cs35l41_pdn_patch`
(TEST_2084 = 0x002F1AA0/0x002F1AA3, K81/ML, `cs35l41_regs.h:444–457`) вокруг GLOBAL_EN, как
в проверенном этапе 1 (`amp.h` AmpUp:205 / AmpDown:239).

Сделано (новая функция `DspGlobalEn`, `dsp.h:453–486`):
- **on=1**: pup_patch → `PWR_CTRL1` GLOBAL_EN=1 → опрос PUP_DONE (1 мс × 100) → очистка
  PUP_DONE; **on=0**: GLOBAL_EN=0 → опрос PDN_DONE → очистка PDN_DONE → pdn_patch
  («power-down patch», как AmpDown:239). Таймаут PDN_DONE в stop-направлении логируется
  (`PdnPolls`) и не прерывает стоп. Ранний выход по текущему состоянию бита — как [:1218–1224].
- **DspPlayStart** (`dsp.h:636–669`): после `AMP_EN=1` [:662, HDA play_start :560] —
  `DspGlobalEn(TRUE)` [:663] (HDA play_done :573–577: `cs35l41_global_enable(..., 1, ...)`).
- **DspPlayStop** (`dsp.h:674–700`): порядок mute [:679] → `DspGlobalEn(FALSE)` [:681]
  (HDA pause_start :591–593: mute → `global_enable(..., 0, ...)`) → AMP_EN=0 [:682, HDA :603] →
  PAUSE [:683, HDA :607] → VMON/IMON=0 [:691, HDA :608–610] → release [:693–695, HDA :522–527].
  Release строго после GLOBAL_EN=0 — комментарий HDA :529 «Global Enable must be cleared first».
- **Загрузка, шаг H** (`dsp.h:595–608`): при `DspLife=1` GLOBAL_EN **не включается** до play
  (HDA: `smart_amp`/`init_dsp` не трогают GLOBAL_EN вообще — play_done :573 включает на первом
  play); при `DspLife=0` — как p2: `DspGlobalEn(TRUE)` сразу [:605–608]. Pup-патч и PUP_DONE
  переехали в `DspGlobalEn` (лог `PupPolls` теперь `Dsp<PFX>_PupPolls`, раньше `Amp<PFX>_PupPolls`).

### D2 (средний) — ApplyVolumes: MUTED/OFF и «заглушенные»

Трактовка (HYPOTHESIS, см. §5): формулировка ревью «пропускает усилители с AmpMode MUTED/OFF и
не поднимает громкость на заглушенных (после DspPlayStop и после отказа монитора)» реализована как
**требуемое поведение**: ApplyVolumes не трогает MUTED/OFF и не поднимает громкость на усилителях,
заглушенных DspPlayStop (пока поток стоит) и монитором (MUTED) — подъём только на легитимном
старте (run-фронт: DspPlayStart сбрасывает `AmpVolCur=MUTE`, затем ApplyVolumes пишет уровень).

Дефект p3, который это чинит (FACT по коду p3): после DspPlayStop усилитель заглушен
(`AmpVolCur=MUTE`, `AmpMode` остаётся DSP) — при смене громкости в остановленном потоке
(VolWorker→ApplyVolumes) p3 **писал** пользовательскую громкость в остановленный усилитель;
кроме того OFF+AmpOn (крайний случай) мог получить запись громкости (VolRegAmp для OFF возвращает
пользовательскую громкость).

Сделано (`plat.c:513–525`):
- `plat.c:524` — явный пропуск `AmpMode == ELW_AM_MUTED || ELW_AM_OFF`;
- `plat.c:525` — при `DspLife && !DspPlayOn && AmpMode==DSP` не пишем (mute от DspPlayStop держится
  до run-фронта);
- подъём на старте сохранён и гарантирован: `DspPlayStart` ставит `AmpVolCur=MUTE` (dsp.h:641),
  Worker зовёт `ApplyVolumes` на run-фронте (plat.c:998) — HDA аналогично размучивает в play_done
  (`cs35l41_hda_unmute_dsp`, :575–577).

### D3 — вуфер с отказом DSP получает стоп «как DspPlayStop»

Сделано (`dsp.h:969–974`, ветка вуфера в DspMonitor): при отказе (монитор снимает бит DspOkMask,
как было :961) вуфер получает **полный `DspPlayStop`** при AmpOn: mute → GLOBAL_EN=0 → AMP_EN=0 →
PAUSE → VMON/IMON=0 → release (HDA pause_start :584–594 + pause_done :596–613). Раньше p3 только
писал цифровой mute (без GLOBAL_EN/AMP_EN=0). AmpMode=MUTED сохраняется, `AmpOn` не снимается.

### D5 — таймаут HALO = 15 мс + отказ загрузки; источник значения HALO RUN

Сделано (`dsp.h:71–77` defines, `dsp.h:556–569` цикл):
- `ELW_HALO_BOOT_TIMEOUT_US = 15000` (15000 мкс = 15 мс) вместо `ELW_HALO_BOOT_TIMEOUT_MS = 15000`
  (p3 ждал 15 с — ошибка чтения единиц). Цикл: ≤15 опросов по 1 мс [HDA :947–951
  `read_poll_timeout(..., 1000, 15000, false, ...)`; единицы — микросекунды (FACT):
  `xiaomi-elish-r-oss/include/linux/iopoll.h:31–34` («@sleep_us: … in us», «@timeout_us: Timeout in us»)
  и тело macro [:43–59: `ktime_add_us(ktime_get(), __timeout_us)`, `usleep_range(__sleep_us…)`];
  generic `read_poll_timeout` из mainline v6.6 (его зовёт cs35l41_hda.c:947; в подмножестве v6.6
  файла iopoll.h нет, в vendor-дереве есть только readx-варианты) имеет те же sleep_us/timeout_us].
- При таймауте (HALO_STATE ≠ RUN за 15 мс) — **отказ загрузки этого усилителя**: `Result = 0xEEEE0251`
  (новый код `DSP_S_HALO`, dsp.h:54), `goto out` → `DspAmpsUp` зовёт `DspFallback` → усилитель
  не попадает в DspOkMask — как `goto clean_dsp` [HDA :953–957, :969–971]. Никаких 15-секундных
  ожиданий. Применяется к обоим режимам DspLife (в D5 нет исключения; p3 при DspLife=0 делал одно
  чтение и продолжал — отклонение от HDA, где таймаут = clean_dsp).

**Значение HALO_STATE_CODE_RUN = 2 — откуда (по заданию проверено повторно):**
- **FACT (Android-дампы):** `data\xe\elish-audio\cs35l41-dsp\android-regs\brl_play.txt:84`
  `0x2800780 0x00 0x00 0x00 0x02`, `tll_play.txt:84` то же, `brl_rawplay.txt:395` `0x2800780 0x00000002`,
  `brl_idle.txt:395` `0x2800780 0x00000000`. Играет = 2, idle = 0.
- **FACT (дерево):** в v6.6 `HALO_STATE_CODE_RUN` **используется** в `cs35l41_hda.c:948`, но
  **не определён** ни в одном файле дерева: `cs35l41_hda.h` отсутствует (проверено по всему
  `linux-ref`, включая полный `xiaomi-elish-r-oss` — там файлов cs35l41 нет вообще);
  `include/sound/cs35l41.h` — без HALO_STATE; `hda_cs_dsp_ctl.h`, `cs_dsp.h` — без HALO_STATE.
- **ВЫВОД:** значение 2 — FACT по дампам; C-макрос в доступных деревьях не найден (как и было
  отмечено в p3). Контроль фактического значения — `Dsp<PFX>_HaloState` в диагностике.

### D6 — проверка ответа mailbox в PlayStart/Stop; без ACK не поднимать питание

Сделано:
- `dsp.h:657–661` (DspPlayStart): если `DspMbox(RESUME/REINIT)` вернул не 0 (0x70 = нет ACK,
  0x71 = не тот статус) — `AMP_EN/GLOBAL_EN=1` **не ставятся**, лог `MboxRc` + счётчик
  `Dsp<PFX>_MboxErr` (новое поле `DspMboxErr[8]`, plat.c:162).
- `dsp.h:687–690` (DspPlayStop): ответ на PAUSE проверяется, ошибка идёт в тот же счётчик
  (стоп продолжается — питание снимать обязательно).
- Счётчик сбрасывается в PlatStart (plat.c:1123).
- Эталон: HDA не проверяет ответ (play_start :556 вызывает `cs35l41_set_cspl_mbox_cmd` без
  проверки rc) — D6 усиливает HDA; семантика ACK — `cs35l41_dsp_seq.h:261–290` (K81
  `cs35l41_set_csplmboxcmd`).

### D4 — замер длительности DspPlayStart/Stop

Сделано:
- `dsp.h:143–148` — `UsSince()` (микросекунды через `KeQueryPerformanceCounter` и `c->Freq`);
- `plat.c:980–997` (Worker, фронт потока): замер всего цикла DspPlayStart/DspPlayStop по всем
  усилителям (это блокировка Worker'а; `KeQueryPerformanceCounter` до/после), максимум в
  `DspPlayStartUs` / `DspPlayStopUs` (мкс) → реестр `DspPlayStartUs` / `DspPlayStopUs`.
- **Порог 20 мс при 8 усилителях:** на железе смотреть эти ключи; если max > 20000 мкс — по
  заданию перенос в отдельный поток — **следующий шаг, не сейчас**. Оценка (HYPOTHESIS): DspPlayStart
  на усилитель = mailbox до 10 опросов × 1 мс (DspMbox, dsp.h:296) + ~15 I2C-записей; при 8
  усилителях с ACK по первому опросу — единицы мс; при потере ACK — до ~10 мс/усилитель ≈ 80 мс
  (целевой сценарий для замера). Фактические значения — только на устройстве.

### D7 — REPORT без неточностей, лог сборки в build.log

- `build.log` — полный лог сборки (команды, warning, shasum).
- Неточности p3 исправлены в этом отчёте: таймаут HALO = 15 мс (не 15 с); play/pause-ссылки HDA
  уточнены (play_done :566–582 / pause_start :584–594 — их p3 не цитировал); PupPolls сменил префикс
  (Amp→Dsp); каждый пункт помечен FACT/HYPOTHESIS.

**Не менялось** (как и в p3): уровни/буст/AMP_GAIN (DspPath пишет те же безопасные значения),
DspMask/fallback, DspAmpDown (teardown), burst-загрузка/верификация, stage1-путь,
`PlatStreamSetState`, шаги C/D/E/F/I загрузки (кроме H и HALO).

---

## 2. Карта вызовов (изменения относительно p3)

```
Worker (plat.c:979) — фронт run != DspPlayOn [DspLife=1]
  ├─ DspPlayStart(i)                       dsp.h:636
  │    ├─ DspPath / SP_ENABLES / VMON+IMON  dsp.h:642-646
  │    ├─ DspMbox(RESUME|REINIT)            dsp.h:652
  │    ├─ [D6] без ACK → выход, MboxErr++   dsp.h:657-661   (AMP_EN/GLOBAL_EN не ставим)
  │    ├─ AMP_EN=1                          dsp.h:662       [HDA :560]
  │    └─ [D1] DspGlobalEn(TRUE)            dsp.h:663       [HDA play_done :573-577]
  │         pup_patch → GLOBAL_EN=1 → PUP_DONE → clear      dsp.h:466-474
  ├─ [D4] замер фронта → DspPlayStartUs     plat.c:984-997
  ├─ ApplyVolumes (только run)              plat.c:998      [D2: см. ниже]
  └─ DspPlayStop(i)                         dsp.h:674
       ├─ mute + AmpVolCur=MUTE             dsp.h:679-680
       ├─ [D1] DspGlobalEn(FALSE)           dsp.h:681       [HDA pause_start :592-593]
       │    GLOBAL_EN=0 → PDN_DONE → clear → pdn_patch      dsp.h:475-483
       ├─ AMP_EN=0                          dsp.h:682       [HDA :603]
       ├─ [D6] DspMbox(PAUSE), MboxErr++    dsp.h:683-690   [HDA :607]
       ├─ VMON/IMON=0                       dsp.h:691       [HDA :608-610]
       └─ release 0→0x7E→0                  dsp.h:693-695   [HDA :522-527, «cleared first» :529]

ApplyVolumes (plat.c:517) [D2]
  ├─ пропуск: !AmpOn                        plat.c:523
  ├─ пропуск: MUTED/OFF                     plat.c:524
  ├─ пропуск: DspLife && !DspPlayOn && DSP  plat.c:525   (mute от DspPlayStop держится)
  └─ запись где reg != AmpVolCur             plat.c:526+

DspFwLoad (dsp.h:491)
  ├─ E CORE_EN                              (без изменений)
  ├─ [D5] HALO_STATE==RUN, ≤15×1 мс         dsp.h:556-569  [HDA :947-957]
  │    таймаут → Result=0xEEEE0251, goto out → DspFwLoad≠0 → DspFallback (не в DspOkMask)
  ├─ F DspPath / G mailbox PAUSE (DspLife=1) (без изменений)
  └─ H power_up_pre … [D1] GLOBAL_EN только при DspLife=0   dsp.h:595-608

DspMonitor (dsp.h:958-975) [D3]
  ├─ твитер: DspAmpDown + OFF               (как p3)
  └─ вуфер: AmpMode=MUTED + DspPlayStop(i)  dsp.h:970-973  (PAUSE/AMP_EN=0/GLOBAL_EN=0/release при AmpOn)
```

---

## 3. Unified diff p3→p3b (полный; также файлы `diff-dsp.h.diff`, `diff-plat.c.diff`)

```diff
--- p3/src/dsp.h	2026-11-05 18:55:42.042289600 +0400
+++ p3b/src/dsp.h	2026-11-05 20:07:58.241736700 +0400
@@ -7,7 +7,9 @@
  *   B  ядро стоит: wmfw-блоки (5×XM, YM, PM), затем bin-блоки (YM packed, YM unpacked) чанками;
  *   C  проверка: ID-заголовок XM (11 слов), контрольное слово YM, полная сверка XM/YM unpacked24;
  *   D  калибровка CAL_AMBIENT = 23 / CAL_R / CAL_STATUS = 1 / CAL_CHECKSUM = R + 1 (ядро ещё стоит);
- *   E  MPU, скорости RX/TX, CORE_EN; ожидание HALO_STATE == RUN (2), опрос ~1 мс, таймаут 15 с;
+ *   E  MPU, скорости RX/TX, CORE_EN; ожидание HALO_STATE == RUN (2), опрос 1 мс, таймаут 15 мс
+ *      [HDA cs35l41_hda.c:947-951 read_poll_timeout(...,1000,15000,...) = сон 1 мс, таймаут 15000 мкс];
+ *      при таймауте — отказ загрузки усилителя (fallback, как goto clean_dsp);
  *   F  маршрут DSP (DAC ← DSPTX1, DSP RX1/2 ← ASPRX1/2), AMP_GAIN, цифра = MUTE, буст;
  *   G  DspLife=1: mailbox PAUSE — прошивка после загрузки стоит в PAUSE [HDA init_dsp :959];
  *      DspLife=0 (p2): mailbox RESUME (или REINIT) — ACK от прошивки = ядро живое;
@@ -22,8 +24,9 @@
  *
  * Жизненный цикл потока (DspLife=1, «как cs35l41_hda»; audio-from-kernel.report.md §4): после I
  * прошивка в PAUSE, цифра = MUTE. На фронте старта потока Worker зовёт DspPlayStart (маршрут +
- * SP_ENABLES RX1/2 + VMON/IMON + RESUME/REINIT + AMP_EN; уровни — только ApplyVolumes), на фронте
- * стопа — DspPlayStop (mute, AMP_EN=0, PAUSE, VMON/IMON=0, release ошибок защиты). DspLife=0 —
+ * SP_ENABLES RX1/2 + VMON/IMON + RESUME/REINIT + AMP_EN + GLOBAL_EN; уровни — только ApplyVolumes), на
+ * фронте стопа — DspPlayStop (mute, GLOBAL_EN=0, AMP_EN=0, PAUSE, VMON/IMON=0, release ошибок защиты).
+ * DspLife=0 —
  * без фронтов, RESUME один раз на загрузке (поведение p2, откат без замены драйвера).
  *
  * Ядро между потоками не останавливается (как DSP1 Preload Switch = 1 в Android): усилители и DSP
@@ -48,6 +51,7 @@
 #define DSP_S_RDIO         0x33u   /* I2C чтение при сверке                              */
 #define DSP_S_CAL          0x40u   /* запись/чтение CAL_*                                */
 #define DSP_S_CORE         0x50u   /* MPU / скорости / CORE_EN                           */
+#define DSP_S_HALO         0x51u   /* HALO_STATE != RUN за 15 мс [HDA goto clean_dsp]    */
 #define DSP_S_PATH         0x60u   /* маршрут / уровни                                   */
 #define DSP_S_MBOX_ACK     0x70u   /* нет ACK на команду mailbox                         */
 #define DSP_S_MBOX_STS     0x71u   /* статус после команды не тот (DspLife: PAUSE→PAUSED) */
@@ -65,10 +69,12 @@
 #define DSP_F_IO      8u
 
 /* HALO_STATE: RUN = 2 — по Android-дампам (brl_play/brl_rawplay/tll_play = 2, brl_idle = 0);
- * в дереве v6.6 нет cs35l41_hda.h с HALO_STATE_CODE_RUN — считаем 2, контроль HaloState в логе */
+ * в дереве v6.6 НЕТ cs35l41_hda.h с HALO_STATE_CODE_RUN (нет и в include/sound/cs35l41.h,
+ * нет в xiaomi-elish-r-oss) — считаем 2, контроль HaloState в логе */
 #define ELW_HALO_STATE_RUN          2u
-#define CS35L41_HALO_BOOT_POLL_US   1000u    /* опрос HALO_STATE, как [HDA] ~1 мс            */
-#define ELW_HALO_BOOT_TIMEOUT_MS    15000u   /* таймаут ожидания RUN, как [HDA] 15 с         */
+#define CS35L41_HALO_BOOT_POLL_US   1000u    /* опрос HALO_STATE: [HDA :949] sleep_us = 1000 */
+#define ELW_HALO_BOOT_TIMEOUT_US    15000u   /* таймаут: [HDA :949] timeout_us = 15000 мкс = 15 мс
+                                              * (не 15 с: 15000 — микросекунды) */
 /* release ошибок защиты [HDA cs35l41_error_release :522: PROTECT_REL_ERR_IGN 0 → mask → 0];
  * накопителя irq_errors у нас нет — крутим все биты RLS (mask = 0x7E) */
 #define CS35L41_PROTECT_REL_ALL     (CS35L41_AMP_SHORT_ERR_RLS | CS35L41_BST_SHORT_ERR_RLS | \
@@ -134,6 +140,12 @@
     LARGE_INTEGER n = KeQueryPerformanceCounter(NULL);
     return (ULONG)((n.QuadPart - t0) * 1000 / c->Freq);
 }
+/* D4: длительность в микросекундах (KeQueryPerformanceCounter) */
+static ULONG UsSince(PELISH_PLAT c, LONGLONG t0)
+{
+    LARGE_INTEGER n = KeQueryPerformanceCounter(NULL);
+    return (ULONG)((n.QuadPart - t0) * 1000000 / c->Freq);
+}
 
 /* ---------- этап 3б: пробы и диагностика «DSP работает, звука нет» ---------- */
 /* DspDacSrc: источник ЦАП в DSP-режиме. 1 и 2 — только вуферы (твитер всегда DSPTX1: без
@@ -438,6 +450,41 @@
     UPDSEQ(cs35l41_halo_stop);
 }
 
+/* D1: GLOBAL_EN через логику cs35l41_global_enable [cs35l41-lib.c:1195-1349; наш буст —
+ * ветка INT_BOOST :1272-1288: PWR_CTRL1 GLOBAL_EN → ожидание PUP_DONE/PDN_DONE (опрос 1 мс,
+ * таймаут 1000 мкс×100 = 100 мс [CS35L41_PUP_PDN_POLL_*]) → очистка статуса IRQ1_STATUS1].
+ * Ранний выход, если бит уже в нужном состоянии [:1218-1224]. Патчи pup/pdn вокруг GLOBAL_EN —
+ * как этап 1 (AmpUp/AmpDown, K81/ML: TEST_2084 = 0x002F1AA0/0x002F1AA3).
+ * on=1: pup_patch → GLOBAL_EN=1 → PUP_DONE; on=0: GLOBAL_EN=0 → PDN_DONE → pdn_patch.
+ * 0 = ок; в stop-направлении таймаут PDN_DONE не останавливает последовательность (лог). */
+static ULONG DspGlobalEn(PELISH_PLAT c, WDFIOTARGET t, ULONG i, BOOLEAN on)
+{
+    ULONG v = 0, k;
+    if (!AmpRd(c, t, CS35L41_PWR_CTRL1, &v)) return DSP_ERR(DSP_S_PUP);
+    if (on ? (v & CS35L41_GLOBAL_EN) : !(v & CS35L41_GLOBAL_EN)) return 0;  /* уже в нужном состоянии */
+    if (on) {
+        if (!WRSEQ(cs35l41_pup_patch) ||
+            !AmpUpd(c, t, CS35L41_PWR_CTRL1, CS35L41_GLOBAL_EN, CS35L41_GLOBAL_EN)) return DSP_ERR(DSP_S_PUP);
+        for (k = 0; k < CS35L41_PUP_PDN_POLL_TRIES; k++) {
+            if (AmpRd(c, t, CS35L41_IRQ1_STATUS1, &v) && (v & CS35L41_PUP_DONE)) break;
+            UsDelay(CS35L41_PUP_PDN_POLL_US);
+        }
+        DspRes(c, i, L"PupPolls", k);
+        if (k == CS35L41_PUP_PDN_POLL_TRIES) return DSP_ERR(DSP_S_PUP);
+        AmpWr(c, t, CS35L41_IRQ1_STATUS1, CS35L41_PUP_DONE);
+    } else {
+        if (!AmpUpd(c, t, CS35L41_PWR_CTRL1, CS35L41_GLOBAL_EN, 0)) return DSP_ERR(DSP_S_PUP);
+        for (k = 0; k < CS35L41_PUP_PDN_POLL_TRIES; k++) {
+            if (AmpRd(c, t, CS35L41_IRQ1_STATUS1, &v) && (v & CS35L41_PDN_DONE)) break;
+            UsDelay(CS35L41_PUP_PDN_POLL_US);
+        }
+        DspRes(c, i, L"PdnPolls", k);
+        AmpWr(c, t, CS35L41_IRQ1_STATUS1, CS35L41_PDN_DONE);   /* очистка и при таймауте, как AmpDown */
+        WRSEQ(cs35l41_pdn_patch);                              /* power-down patch [AmpDown:239] */
+    }
+    return 0;
+}
+
 /* A–H для усилителя i — загрузка прошивки (DspFwLoad): DspLife=1 финализируется в PAUSE,
  * RESUME/REINIT — в DspPlayStart на фронте потока. 0 = DSP запущен и усилитель включён
  * (режим ещё не DSP: ждёт шага I). */
@@ -506,27 +553,27 @@
     core = TRUE;
     UsDelay(5000);
 
-    /* новое [HDA smart_amp :947-953]: дождаться HALO_STATE == RUN (2), опрос ~1 мс, таймаут 15 с.
-     * RUN = 2 — по Android-дампам (brl_play/brl_rawplay/tll_play = 2, brl_idle = 0); в дереве
-     * v6.6 нет cs35l41_hda.h с HALO_STATE_CODE_RUN. DspLife=0: одно чтение (только лог, как p2).
-     * Таймаут не вешает: лог HaloPolls/HaloState и продолжение — ворота всё равно DspFinalCheck. */
+    /* D5 [HDA smart_amp :947-957]: дождаться HALO_STATE == RUN (2), опрос 1 мс, таймаут 15 мс
+     * (read_poll_timeout(...,1000,15000,...) = sleep 1000 мкс, timeout 15000 мкс). При таймауте —
+     * отказ загрузки этого усилителя: как goto clean_dsp [HDA :969] — уходит в fallback, не в
+     * DspOkMask. Без 15-секундных ожиданий (p3 ждал 15 с — ошибка чтения единиц). */
     {
-        LARGE_INTEGER ht = KeQueryPerformanceCounter(NULL);
         v = 0xFFFFFFFF;
-        for (k = 0; ; k++) {
+        for (k = 0; k * CS35L41_HALO_BOOT_POLL_US < ELW_HALO_BOOT_TIMEOUT_US; k++) {
             if (AmpRd(c, t, ELISH_CTL_HALO_STATE, &v) && (v & 0xFFFFFF) == ELW_HALO_STATE_RUN) break;
-            if (!c->DspLife || MsSince(c, ht.QuadPart) >= ELW_HALO_BOOT_TIMEOUT_MS) break;
             UsDelay(CS35L41_HALO_BOOT_POLL_US);
         }
         DspRes(c, i, L"HaloPolls", k);
         DspRes(c, i, L"HaloState", v);
+        if ((v & 0xFFFFFF) != ELW_HALO_STATE_RUN) { st = DSP_ERR(DSP_S_HALO); goto out; }
     }
 
     /* F */
     if (!DspPath(c, t, i)) { st = DSP_ERR(DSP_S_PATH); goto out; }
 
-    /* G: Class-H (PWR_CTRL3) остаётся здесь (порядок не меняли); AMP_EN / GLOBAL_EN ("Main AMP") —
-     * в H, после mailbox [K81 main_amp_event POST_PMU].
+    /* G: Class-H (PWR_CTRL3) остаётся здесь (порядок не меняли); AMP_EN ("Main AMP") —
+     * в H, после mailbox [K81 main_amp_event POST_PMU]; GLOBAL_EN: DspLife=0 — в H,
+     * DspLife=1 — в DspPlayStart/DspPlayStop (как HDA play_done/pause_start).
      * DspLife=1: mailbox PAUSE — прошивка после загрузки стоит в PAUSE [HDA init_dsp :959],
      * RESUME/REINIT переехали в DspPlayStart (фронт потока). DspLife=0: как p2 — RDY_FOR_REINIT →
      * REINIT, иначе RESUME [K81 cs35l41_dsp_load_ev]; если ACK нет до GLOBAL_EN — повтор после
@@ -545,24 +592,20 @@
         DspRes(c, i, L"MboxEarly", mb);        /* 0 = ACK до GLOBAL_EN (как K81) */
     }
 
-    /* H: питание с мониторами, GLOBAL_EN, PUP_DONE (как этап 1) */
+    /* H: питание с мониторами; GLOBAL_EN: DspLife=0 — сразу (как p2), DspLife=1 — НЕ включаем
+     * до play [HDA: после smart_amp GLOBAL_EN=0, play_done :573-577 включает на первом play] */
     AmpDump(c, t, i, L"Pre");
     if (!UPDSEQ(cs35l41_dsp_power_up_pre) ||
         (c->DspAspTx && elish_amps[i].android_tx_ref &&
-         !AmpUpd(c, t, CS35L41_SP_ENABLES, CS35L41_ASP_TX1_EN, CS35L41_ASP_TX1_EN)) ||
-        !WRSEQ(cs35l41_pup_patch) ||
-        !AmpUpd(c, t, CS35L41_PWR_CTRL1, CS35L41_GLOBAL_EN, CS35L41_GLOBAL_EN)) {
+         !AmpUpd(c, t, CS35L41_SP_ENABLES, CS35L41_ASP_TX1_EN, CS35L41_ASP_TX1_EN))) {
         c->AmpOn |= 1u << i;           /* что-то могло включиться: выключать через AmpDown */
         st = DSP_ERR(DSP_S_PUP); goto out;
     }
     c->AmpOn |= 1u << i;
-    for (k = 0; k < CS35L41_PUP_PDN_POLL_TRIES; k++) {
-        if (AmpRd(c, t, CS35L41_IRQ1_STATUS1, &v) && (v & CS35L41_PUP_DONE)) break;
-        UsDelay(CS35L41_PUP_PDN_POLL_US);
-    }
-    AmpRes(c, i, L"PupPolls", k);
-    if (k == CS35L41_PUP_PDN_POLL_TRIES) { st = DSP_ERR(DSP_S_PUP); goto out; }
-    AmpWr(c, t, CS35L41_IRQ1_STATUS1, CS35L41_PUP_DONE);
+    if (!c->DspLife) {
+        r = DspGlobalEn(c, t, i, TRUE);            /* pup_patch → GLOBAL_EN → PUP_DONE [как этап 1] */
+        if (r) { st = r; goto out; }
+    }
     if (mb && !c->DspLife) {           /* DspLife=1: повтора RESUME нет — он per-stream */
         AmpRd(c, t, CS35L41_CSPL_MBOX_STS, &pre);
         r = DspMbox(c, t, pre == CS35L41_MBOX_STS_RDY_FOR_REINIT ? CS35L41_MBOX_CMD_REINIT : CS35L41_MBOX_CMD_RESUME, &sts);
@@ -584,8 +627,11 @@
     return st;
 }
 
-/* ---------- жизненный цикл потока (DspLife=1) [HDA play_start :536 / pause_done :596] ---------- */
-/* Старт потока: маршрут DSP + ASPRX1/2 + VMON/IMON + RESUME (REINIT при RDY_FOR_REINIT) + AMP_EN.
+/* ---------- жизненный цикл потока (DspLife=1) [HDA play_start :536 / play_done :566 /
+ * pause_start :584 / pause_done :596] ---------- */
+/* Старт потока: маршрут DSP + ASPRX1/2 + VMON/IMON + RESUME (REINIT при RDY_FOR_REINIT) + AMP_EN
+ * + GLOBAL_EN [HDA play_done :573-577: global_enable(1) после AMP_EN].
+ * D6: AMP_EN/GLOBAL_EN=1 не ставим без ACK на RESUME (лог + счётчик ошибок).
  * Уровни не трогаем: цифра остаётся MUTE из DspPath, реальную громкость пишет ApplyVolumes. */
 static VOID DspPlayStart(PELISH_PLAT c, ULONG i)
 {
@@ -608,7 +654,13 @@
     DspRes(c, i, L"Mbox", sts);
     DspRes(c, i, L"MboxRun", sts);     /* [4E] на старте потока: 0 = RUNNING */
     DspRes(c, i, L"MboxRc", mb);       /* 0 = ACK; 0x70 = нет ACK; 0x71 = не тот статус */
+    if (mb) {                          /* D6: без ACK на RESUME питание не поднимаем */
+        c->DspMboxErr[i]++;
+        DspRes(c, i, L"MboxErr", c->DspMboxErr[i]);
+        goto out;
+    }
     AmpUpd(c, t, CS35L41_PWR_CTRL2, CS35L41_AMP_EN, CS35L41_AMP_EN);   /* [HDA :559] */
+    DspGlobalEn(c, t, i, TRUE);        /* D1: GLOBAL_EN после AMP_EN [HDA play_done :573-577] */
     c->DspPlayStarts[i]++;
     DspRes(c, i, L"PlayStarts", c->DspPlayStarts[i]);
 out:
@@ -616,7 +668,9 @@
     WdfObjectDelete(t);
 }
 
-/* Стоп потока [HDA pause_done :596-613]: mute, AMP_EN=0, PAUSE, VMON/IMON=0, release ошибок. */
+/* Стоп потока [HDA pause_start :584-594 + pause_done :596-613]: mute → GLOBAL_EN=0 → AMP_EN=0 →
+ * PAUSE → VMON/IMON=0 → release; release строго после GLOBAL_EN=0 [HDA :528 «Global Enable must
+ * be cleared first»]. D6: ответ mailbox проверяем (лог + счётчик), но стоп продолжаем. */
 static VOID DspPlayStop(PELISH_PLAT c, ULONG i)
 {
     WDFIOTARGET t = AmpOpen(c, i);
@@ -624,11 +678,16 @@
     if (!t) { DspRes(c, i, L"PlayIo", 2); return; }
     AmpUpd(c, t, CS35L41_AMP_DIG_VOL_CTRL, CS35L41_AMP_PCM_VOL_MASK | CS35L41_AMP_SFT_RAMP_MASK, DspMuteReg);
     c->AmpVolCur[i] = DspMuteReg;
+    DspGlobalEn(c, t, i, FALSE);       /* D1: GLOBAL_EN=0 + PDN_DONE + pdn_patch [HDA pause_start :592-593] */
     AmpUpd(c, t, CS35L41_PWR_CTRL2, CS35L41_AMP_EN, 0);               /* [HDA :605] */
     mb = DspMbox(c, t, CS35L41_MBOX_CMD_PAUSE, &sts);                 /* [HDA :607] */
     DspRes(c, i, L"Mbox", sts);
     DspRes(c, i, L"MboxRun", sts);     /* [4E] на стопе потока: 1 = PAUSED */
     DspRes(c, i, L"MboxRc", mb);
+    if (mb) {                          /* D6: счётчик ошибок mailbox */
+        c->DspMboxErr[i]++;
+        DspRes(c, i, L"MboxErr", c->DspMboxErr[i]);
+    }
     AmpUpd(c, t, CS35L41_PWR_CTRL2, CS35L41_VMON_EN | CS35L41_IMON_EN, 0);   /* [HDA :608-610] */
     /* release ошибок защиты [HDA error_release :522-527: PROTECT_REL_ERR_IGN 0 → mask → 0] */
     AmpWr(c, t, CS35L41_PROTECT_REL_ERR_IGN, 0);
@@ -908,14 +967,10 @@
                 DspAmpDown(c, i);
                 c->AmpMode[i] = ELW_AM_OFF;
             } else {
+                /* D3: вуфер с отказом DSP — полный стоп «как DspPlayStop» при AmpOn: mute →
+                 * GLOBAL_EN=0 → AMP_EN=0 → PAUSE → VMON/IMON=0 → release [HDA pause_start/pause_done] */
                 c->AmpMode[i] = ELW_AM_MUTED;
-                t = AmpOpen(c, i);
-                if (t) {
-                    if (AmpUpd(c, t, CS35L41_AMP_DIG_VOL_CTRL, CS35L41_AMP_PCM_VOL_MASK | CS35L41_AMP_SFT_RAMP_MASK, DspMuteReg))
-                        c->AmpVolCur[i] = DspMuteReg;
-                    WdfIoTargetClose(t);
-                    WdfObjectDelete(t);
-                }
+                DspPlayStop(c, i);
             }
         }
     }
```

```diff
--- p3/src/plat.c	2026-11-05 18:55:19.811541300 +0400
+++ p3b/src/plat.c	2026-11-05 19:53:46.232475500 +0400
@@ -159,6 +159,8 @@
     ULONG               DspLife;
     BOOLEAN             DspPlayOn;       /* фронт потока: PlayStart отправлен, ждём PlayStop */
     ULONG               DspPlayStarts[8], DspPlayStops[8];
+    ULONG               DspMboxErr[8];   /* D6: ошибки ответа mailbox в PlayStart/PlayStop */
+    ULONG               DspPlayStartUs, DspPlayStopUs;   /* D4: максимум, мкс (весь фронт, все усилители) */
     CS_WMFW            *Fw;              /* только на время AmpsUp */
     CS_BIN             *Bin;
     DECLSPEC_ALIGN(8) UCHAR Burst[8 + 4080 + 8];   /* burst I2C: BE32 адрес + чанк / чтение с +8 */
@@ -508,7 +510,10 @@
 
 #include "dsp.h"
 
-/* под AmpLock: записать громкость во все включённые усилители, где она изменилась */
+/* под AmpLock: записать громкость во все включённые усилители, где она изменилась.
+ * D2: усилители с AmpMode MUTED/OFF не трогаем и громкость на заглушенных не поднимаем —
+ * mute после DspPlayStop (DspLife, поток стоит) и после отказа монитора (MUTED) держится до
+ * легитимного старта: run-фронт зовёт DspPlayStart (AmpVolCur=MUTE) и затем ApplyVolumes. */
 static VOID ApplyVolumes(PELISH_PLAT c)
 {
     ULONG i;
@@ -516,6 +521,8 @@
         ULONG reg;
         WDFIOTARGET t;
         if (!(c->AmpOn & (1u << i))) continue;
+        if (c->AmpMode[i] == ELW_AM_MUTED || c->AmpMode[i] == ELW_AM_OFF) continue;   /* [D2] */
+        if (c->DspLife && !c->DspPlayOn && c->AmpMode[i] == ELW_AM_DSP) continue;      /* [D2] */
         reg = VolRegAmp(c, i);
         if (reg == c->AmpVolCur[i]) continue;
         t = AmpOpen(c, i);
@@ -970,14 +977,24 @@
              * не под спинлоком и не в StateChange (mailbox/I2C занимают мс); только биты DspOkMask;
              * возврат из PAUSE (TopUp) — тот же фронт !run→run. Уровни — только ApplyVolumes. */
             if (c->DspLife && run != c->DspPlayOn) {
-                ULONG i;
+                ULONG i, us;
+                LARGE_INTEGER pt0;
                 AmpLock(c);
                 if (c->AmpsReady) {
+                    pt0 = KeQueryPerformanceCounter(NULL);          /* D4: замер фронта */
                     for (i = 0; i < 8; i++) {
                         if (!(c->DspOkMask & (1u << i)) || c->AmpMode[i] != ELW_AM_DSP) continue;
                         if (run) DspPlayStart(c, i);
                         else     DspPlayStop(c, i);
                     }
+                    us = UsSince(c, pt0.QuadPart);
+                    if (run) {
+                        if (us > c->DspPlayStartUs) c->DspPlayStartUs = us;
+                        RegDw(c, L"DspPlayStartUs", c->DspPlayStartUs);
+                    } else {
+                        if (us > c->DspPlayStopUs) c->DspPlayStopUs = us;
+                        RegDw(c, L"DspPlayStopUs", c->DspPlayStopUs);
+                    }
                     if (run) ApplyVolumes(c);
                 }
                 c->DspPlayOn = run;
@@ -1103,6 +1120,8 @@
     RtlZeroMemory(c->DspTempPrev, sizeof(c->DspTempPrev));
     RtlZeroMemory(c->DspPlayStarts, sizeof(c->DspPlayStarts));
     RtlZeroMemory(c->DspPlayStops, sizeof(c->DspPlayStops));
+    RtlZeroMemory(c->DspMboxErr, sizeof(c->DspMboxErr));
+    c->DspPlayStartUs = c->DspPlayStopUs = 0;
     c->DspPlayOn = FALSE;
     c->DspOkMask = c->DspFailMask = c->DspFaultMask = c->DspCoreMask = 0;
     DspReadCfg(c);                     /* до создания Topology: от неё зависит диапазон громкости */
```

---

## 4. Сборка (WSL Ubuntu-24.04, clang 18.1.3, lld-link 18.1.3, WDK 10.0.28000.2526)

Рецепт — `p3b\src\build.sh` (байт-в-байт как p3; шаг подписи отключён — подпись делает координатор).
Полный лог — `p3b\build.log` (bash -x: команды компиляции/линковки, warning, shasum).

| Файл | SHA1 | Размер |
|---|---|---|
| `p3b\out\elishwav-p3b.unsigned.sys` | `8F59EC1F590857D6D8483377B1A98E4654BABA16` | 169 984 байт |
| `p3b\build.log` | (полный лог, 1 warning) | |
| `p3b\diff-dsp.h.diff` / `p3b\diff-plat.c.diff` | (247 / 67 строк, полные unified p3→p3b) | |

**Ошибок нет. Предупреждение ровно одно, предсуществующее** (p1/p2/p3, не связано с правками):
`minwave.cpp(257,37): missing field 'Data2' initializer` (`ElwWildcard = { 0 }`).

Примечание (FACT): повторная сборка даёт другой SHA1 при тех же исходниках — lld-link ставит
PE-timestamp; эталоном считать хеш выше (артефакт в `out\`).

Эталоны для сравнения: `p3\out\elishwav-p3.unsigned.sys` = `59BF7E7E…`, 168 960 байт
(размер вырос: новые функции DspGlobalEn/UsSince + код D5/D6). Исходники p3 не изменялись.

---

## 5. FACT / HYPOTHESIS

**FACT (проверено по файлам):**
- `cs35l41_global_enable` [cs35l41-lib.c:1195–1349]: ранний выход [:1218–1224]; INT_BOOST
  [:1272–1288] = PWR_CTRL1 GLOBAL_EN + read_poll_timeout IRQ1_STATUS1 (PUP/PDN_DONE, 1000/100000 мкс)
  + очистка статуса; SHD_BOOST [:1227–1271] — mdsync-последовательности с задержками 3000 мкс;
  EXT_BOOST [:1289–1341] — safe↔active-патчи + ожидание PUP/PDN_DONE.
- HDA порядок: play_start :536–564 (config_dsp :551, VMON/IMON :553–555, RESUME :556, AMP_EN :560),
  play_done :566–582 (global_enable(1) :573–577, затем unmute), pause_start :584–594 (mute :591,
  global_enable(0) :592–593), pause_done :596–614 (AMP_EN=0 :603, PAUSE :607, VMON/IMON :608–610,
  irq_release :612); :529 «Clear all errors to release safe mode. Global Enable must be cleared first.»
- `read_poll_timeout` в HDA :947–951 — sleep 1 мс / timeout 15 мс (FACT по единицам параметров:
  «@sleep_us: … in us», «@timeout_us: Timeout in us» и тело macro
  [xiaomi-elish-r-oss/include/linux/iopoll.h:31–59] — `readx_poll_timeout`, `ktime_add_us(..., __timeout_us)`;
  generic `read_poll_timeout` из mainline v6.6 — тот же порядок sleep_us/timeout_us в мкс).
- smart_amp [cs35l41_hda.c:924–972]: таймаут HALO → `goto clean_dsp` [:953–957, :969]; после
  загрузки — mailbox PAUSE [:959], GLOBAL_EN не включается (его включает только play_done :573).
- `HALO_STATE_CODE_RUN` в v6.6 используется (:948), но нигде не определён; `cs35l41_hda.h` нет ни в
  v6.6, ни в xiaomi-elish-r-oss; include/sound/cs35l41.h — без HALO_STATE. Android-дампы:
  brl_play.txt:84 / tll_play.txt:84 / brl_rawplay.txt:395 = 0x2 (HALO_STATE 0x2800780), brl_idle.txt:395 = 0.
- Устройство: `cs35l41_pup_patch`/`cs35l41_pdn_patch` (TEST_2084 0x002F1AA0/0x002F1AA3,
  cs35l41_regs.h:444–457) — тот же паттерн вокруг GLOBAL_EN, что в AmpUp:205/AmpDown:239 (этап 1,
  звук работает) — он и применён в DspGlobalEn.

**HYPOTHESIS:**
- **D2-трактовка.** Формулировка D2 прочитана как требование «ApplyVolumes пропускает MUTED/OFF и
  не поднимает громкость на заглушенных (после DspPlayStop и после отказа монитора)» — реализовано
  буквально (см. §1 D2). Альтернативная трактовка («должен поднимать громкость на заглушенных»)
  сознательно отклонена: она противоречит самой фразе «не поднимает», а запись громкости в
  обесточенный (D1/D3: GLOBAL_EN=0) усилитель звука не даст — визуально отличие только в
  `VolWrites`/`VolErr`. Если координатор имел в виду обратное — правка в 2 строки (plat.c:524–525).
- **HALO RUN = 2** — по дампам (FACT выше); C-константа в дереве не найдена. Контроль на устройстве:
  `Dsp<PFX>_HaloState` = 2 и малый `HaloPolls`. Если не 2 — при таймауте 15 мс усилитель уйдёт в
  fallback (Result=0xEEEE0251), значение `HaloState` прислать — поправим константу.
- **D4-порог.** Фактические `DspPlayStartUs`/`DspPlayStopUs` — только на устройстве (оценка в §1 D4).

---

## 6. Как проверять на устройстве

Предусловия (одна правка на одну загрузку, под kd): `DspEnable=1`, `DspMask=4` (BRL), громкость/буст
НЕ поднимать; `DspLife` не нужен (=1); при старте с прежним драйвером — `StartOverride` снять
(CLAUDE.md п.7). Подпись — координатор (elishwav-p3b.unsigned.sys).

**Загрузка (до тишины):**
- `DspBRL_Result=0`, `DspBRL_HaloState=2`, `DspBRL_HaloPolls` мал (единицы; при ≥15 — таймаут 15 мс,
  `Result=0xEEEE0251` = DSP_S_HALO, усилитель в `DspFailMask`);
- `DspBRL_Mbox=1` (PAUSE после загрузки), `DspBRL_MboxRun=1`, `DspBRL_CalRRb=9538`, `DspCfgLife=1`;
- **новое:** при DspLife=1 сразу после загрузки ключа `DspBRL_PupPolls` ещё нет (GLOBAL_EN не
  включался — PUP_DONE не было); он появляется малым после первого PlayStart (D1). При DspLife=0 —
  `DspBRL_PupPolls` мал уже на загрузке (как p2);
- НЕ должно быть: `Result=0xEEEE0251` (HALO-таймаут), `Result=0xEEEE0283` (статус ≠ PAUSED).

**Старт потока (§4E; тон 1 кГц ~15 с):**
- `Dsp*_MboxRun=0` (RUNNING), `Dsp*_MboxRc=0`, `Dsp*_MboxErr=0` (D6), `Dsp*_PlayStarts` +1;
- `Dsp*_PupPolls` мал (первый play включает GLOBAL_EN, D1); звук слышен; `DspBRL_TempChg>0`;
- **D4:** `DspPlayStartUs` (мкс) — смотреть max; при `DspMask=0xFF` (8 усилителей) если > 20000 —
  отметить (перенос в отдельный поток — следующий шаг).

**Стоп потока (пауза):**
- `Dsp*_MboxRun=1` (PAUSED), `Dsp*_PlayStops` +1, `Dsp*_PdnPolls` мал (D1: GLOBAL_EN=0, PDN_DONE);
  `Dsp*_Fault` не растёт; `DspOkMask` сохраняется; **громкость в паузе не «поднимается»** (D2:
  сменить громкость на паузе — `VolWrites` не растёт по DSP-усилителям, звука нет);
- повторный RUN: `MboxRun=0`, громкость применяется (D2: подъём на run-фронте), звук возвращается.

**D3 (отказ вуфера):** если монитор поднимет `Dsp*_Fault` — у вуфера `PlayStops` +1, `PdnPolls` мал
(полный стоп при AmpOn), `AmpOnMask` бит остаётся, режим MUTED (ApplyVolumes его не трогает).

**Откат без замены драйвера:** `DspLife=0` + disable/enable — как p2 (GLOBAL_EN на загрузке,
фронтов нет). Эхо: `DspCfgLife=0`.

---

## 7. Риски

- **средний (D2-трактовка):** если ревью имело в виду обратное («поднимать громкость на
  заглушенных») — поведение надо перевернуть (2 строки, plat.c:524–525). В обоих случаях звука на
  обесточенных усилителях нет; отличие — только в записях громкости.
- **средний (D5):** если HALO_STATE_CODE_RUN ≠ 2 (константы в дереве нет) — ВСЕ DSP-усилители
  уйдут в fallback за ~15 мс/усилитель (звук — stage1, безопасно); `Dsp*_HaloState` покажет
  фактическое значение. Дампы (3 play-сценария = 2) подтверждают 2.
- **средний (D1):** GLOBAL_EN теперь выключается на каждой паузе и включается на каждом старте
  (цикл power-up/down по play). Если PDN_DONE не придёт — `PdnPolls=100`, стоп продолжится
  (по образцу AmpDown); худший случай — щелчок при старте. Первые прогоны — под kd.
- **низкий (D6):** при потере ACK на RESUME усилитель молчит до следующего старта (`MboxRc`=0x70,
  `MboxErr` растёт) — намеренно (без ACK питание не поднимаем).
- **низкий (D4):** замер пишет реестр на каждом фронте (микро-задержка в Worker); порог 20 мс —
  наблюдение, аварийных действий нет.
- **низкий:** `PupPolls` сменил префикс (Amp→Dsp) — скрипты, ждущие `Amp*_PupPolls`, не найдут
  ключ (логика не менялась).
- Уровни/буст/AMP_GAIN не повышались; stage1-путь и `DspEnable=0` не менялись.

## 8. Что не сделано

- Не проверено на железе (только сборка и статический разбор) — прогоны по §6.
- Перенос DspPlayStart/Stop в отдельный поток — по заданию следующий шаг (если D4 > 20 мс).
- `CSPL_MBOX_CMD_HIBERNATE/OUT_OF_HIBERNATE`, DSP1_STRMARB — не трогали (вне D1–D7).
