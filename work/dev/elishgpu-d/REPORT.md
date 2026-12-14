# elishgpu — этап D: read-only снимок дисплейного тракта

Рабочая папка: `C:\elish-pc\work\dev\elishgpu-d`
База: `C:\elish-pc\work\dev\elishgpu` (скопирована целиком).
Дата сборки: 2026-11-07.

**На железе драйвер не запускался** (в этой сессии нет планшета/kd/ssh). Всё ниже —
исходники, сборка, статическая проверка и методика разбора. Подпись и установка не
выполнялись и не являются частью работы.

---

## 0. Короткий итог

Сделано:

1. `elishgpu` скопирован в рабочую папку; исходный `REPORT.md` сохранён как
   `REPORT-elishgpu-base.md`.
2. В `src\elishgpu.c` добавлен **этап D** — только чтение, с отдельным gate по
   `mdss_core_gdsc`, allowlist на каждый адрес, журналом `D ...` и параметром
   `Services\elishgpu\Parameters\StageD` (по умолчанию 0).
3. Без `StageD` (0/нет значения) этапы A/B работают ровно как раньше: ни одного
   дисплейного MMIO не читается. Меняются только поля журнала/реестра.
4. Собрано: `out\elishgpu.unsigned.sys`, 109 568 байт, ARM64, WDM/native.
5. Подготовлены `stageD.diff`, `out\build.log`, `out\pe.txt`,
   `out\stageD-allowcheck.txt`.

Ключевая логика: **первым и единственным** чтением до подтверждения питания является
`mdss_core_gdsc` `0x0AF03000`. Если бит 31 == 0 (или слово `0xFFFFFFFF`, или чтение
упало) — больше ничего в MDSS/DSI/dispcc не читается, в журнал пишется `D=off`.
Если бит 31 == 1 — читаются dispcc CBCR, DSI ctrl/status, INTF и PLL.

---

## 1. Что именно изменено

Полный diff: `stageD.diff` (git diff --no-index, 446 добавленных / 12 изменённых
строк). Ниже — карта изменений по исходнику.

| Что | Где в `src\elishgpu.c` | Суть |
|---|---|---|
| Описание этапа D | шапка, строки 41–53 | порядок, gate, что читается |
| Карта адресов D | шапка, строки 110–134 | источник каждого адреса |
| `PA_MDSS_GDSC`, `PA_DISPCC_*`, `PA_DSI*`, `PA_INTF*`, `PA_DSI*_PLL_STATUS` | 180–223 | физические адреса |
| Allowlist | 258–287 | 29 новых 4-байтовых записей |
| `R_DISP_OFF`, `R_DISP_NORESP`, `R_GSTUCK` | 320–322 | причины закрытия gate |
| Поля `D_*` в `EXT` | 370–386 | RV/флаги/время |
| `ReadStageD()` | 570–583 | читает только `Parameters\StageD` |
| `StageD()` | 1317–1449 | сам снимок |
| `BuildDLog()` | 1475–1576 | строки `stageD:` и `D ...` |
| вызов `BuildDLog` | 1691 | в общий блок журнала |
| `Snap_StageD` / `StageD_*` | 1751–1796 | значения в `...\Snap` |
| чтение `StageD` и вызов `StageD()` | 1865, 1871, 1944 | конфиг и запуск после A/B/C |

A/B не переписаны: единственное изменение в их общем пути — вызов `StageD(E)` после
`StageB/StageC` и дополнительные поля в журнале/`Snap`. При `StageD=0` `StageD()`
выходит на первой проверке (строка 1337) до `Arm()`.

---

## 2. Карта адресов (ФАКТ)

Сокращения:

- `live.dts` = `C:\elish-pc\data\share\live.dts`
- `map-disp` = `C:\elish-pc\work\map\map-disp.report.md`
- `xo` = `C:\elish-pc\data\share\drv\linux-ref\xiaomi-elish-r-oss`
- `dispcc-kona.c` = `xo\drivers\clk\qcom\dispcc-kona.c`
- `gdsc.c` = `xo\drivers\clk\qcom\gdsc.c`
- `clk-branch.c` = `xo\drivers\clk\qcom\clk-branch.c`
- `sde_hw_intf.c` = `xo\techpack\display\msm\sde\sde_hw_intf.c`
- `dsi_ctrl_reg.h` = `xo\techpack\display\msm\dsi\dsi_ctrl_reg.h`
- `dsi_ctrl_hw_cmn.c` = `xo\techpack\display\msm\dsi\dsi_ctrl_hw_cmn.c`
- `dsi_pll_7nm.c` = `xo\techpack\display\pll\dsi_pll_7nm.c`

### 2.1 GDSC — единственный предварительный gate

| Адрес | Что | Поле | Источник адреса (ФАКТ) | Источник смысла (ФАКТ) |
|---|---|---|---|---|
| `0x0AF03000` | `mdss_core_gdsc` | +0, бит31 `PWR_ON`, бит0 `SW_COLLAPSE` | `live.dts:3963-3965` (`reg = <0xaf03000 0x04>`), `map-disp:18` | `gdsc.c:26` (`PWR_ON_MASK BIT(31)`), `gdsc.c:32` (`SW_COLLAPSE_MASK BIT(0)`) |

Дополнительное подтверждение, что этот GDSC относится и к PLL: узлы PLL имеют
`reg-names = "pll_base\0phy_base\0gdsc_base\0dynamic_pll_base"` и `gdsc_base =
0xaf03000/0x08` — `live.dts:31285-31287`, `live.dts:31301-31303`.

### 2.2 dispcc (только если GDSC включён)

База dispcc — `0xAF00000/0x20000`: `live.dts:3713-3716`, `map-disp:19`.
В `map-disp` **нет** смещений CBCR, поэтому смещения взяты из
`dispcc-kona.c` (это тот же класс источника, что `gpucc-kona.c` для этапов A/B;
адреса не выдуманы). Смысл: бит0 — enable, бит31 — `CLK_OFF`
(`clk-branch.c:47`, `clk-branch.c:52-68`); маска enable — `BIT(0)` в каждой ветке.

| Адрес | Ветка | `enable_reg` (ФАКТ) |
|---|---|---|
| `0x0AF02004` | `disp_cc_mdss_pclk0_clk` | `dispcc-kona.c:1292` |
| `0x0AF02008` | `disp_cc_mdss_pclk1_clk` | `dispcc-kona.c:1310` |
| `0x0AF0200C` | `disp_cc_mdss_mdp_clk` | `dispcc-kona.c:1239` |
| `0x0AF02014` | `disp_cc_mdss_rot_clk` | `dispcc-kona.c:1328` |
| `0x0AF0201C` | `disp_cc_mdss_mdp_lut_clk` | `dispcc-kona.c:1257` |
| `0x0AF02024` | `disp_cc_mdss_vsync_clk` | `dispcc-kona.c:1382` |
| `0x0AF02028` | `disp_cc_mdss_byte0_clk` | `dispcc-kona.c:879` |
| `0x0AF02030` | `disp_cc_mdss_byte1_clk` | `dispcc-kona.c:915` |
| `0x0AF02038` | `disp_cc_mdss_esc0_clk` | `dispcc-kona.c:1203` |
| `0x0AF0203C` | `disp_cc_mdss_esc1_clk` | `dispcc-kona.c:1221` |
| `0x0AF02080` | `disp_cc_mdss_ahb_clk` | `dispcc-kona.c:861` |
| `0x0AF0400C` | `disp_cc_mdss_rscc_ahb_clk` | `dispcc-kona.c:1346` |

`lut` — ветка `BRANCH_VOTED` (`dispcc-kona.c:1255`), поэтому трактовать её бит31
как «halt» нужно осторожно; в журнале всё равно печатается сырое значение.

### 2.3 DSI controller

| Адрес | Что | Источник адреса (ФАКТ) | Источник смысла (ФАКТ) |
|---|---|---|---|
| `0x0AE94004` | DSI0 `DSI_CTRL` (+0x04), бит0 = `DSI_EN` | `live.dts:31140-31143` (`reg = <0xae94000 0x400 ...>`), `map-disp:32-33`; `dsi_ctrl_reg.h:10` (`DSI_CTRL (0x0004)`) | `dsi_ctrl_hw_cmn.c:598-603` — set/clear `BIT(0)` как `DSI_EN`; `dsi_ctrl_hw_cmn.c:167-169` — очистка бит 0..2 (`DSI_EN`, video, cmd) |
| `0x0AE94008` | DSI0 `DSI_STATUS` (+0x08), сырое | `dsi_ctrl_reg.h:11` (`DSI_STATUS (0x0008)`) | сырое значение; семантика битов не интерпретируется |
| `0x0AE96004` | DSI1 `DSI_CTRL`, бит0 = `DSI_EN` | `live.dts:31182-31187`, `map-disp:32-33` | то же |
| `0x0AE96008` | DSI1 `DSI_STATUS`, сырое | `dsi_ctrl_reg.h:11` | то же |

### 2.4 MDP INTF (кадровый счётчик)

Адрес INTF берётся не из имён каталога, а из `reg` самого DSI-контроллера:
`reg-names = "dsi_ctrl\0disp_cc_base\0mdp_intf_base"`, третий диапазон —
`0xae6b800/0x300` для ctrl0 и `0xae6c000/0x300` для ctrl1
(`live.dts:31144`, `live.dts:31188`; `map-disp:33`). Поэтому читаются именно
`0xAE6B800`/`0xAE6C000`; это снимает неоднозначность «INTF2/INTF3» из каталога
(`map-disp:22` пишет `"dp dsi dsi dp"`).

| Адрес | Что | Смещение | Источник адреса (ФАКТ) | Источник смысла (ФАКТ) |
|---|---|---|---|---|
| `0x0AE6B800` | INTF0 timing engine enable | +0x000 | `live.dts:31143`, `map-disp:33` | `sde_hw_intf.c:12` (`INTF_TIMING_ENGINE_EN 0x000`) |
| `0x0AE6B8A8` | INTF0 frame/line count enable | +0x0A8 | то же | `sde_hw_intf.c:39`; Linux пишет `0x3` при setup — `sde_hw_intf.c:315` |
| `0x0AE6B8AC` | INTF0 `INTF_FRAME_COUNT` | +0x0AC | то же | `sde_hw_intf.c:40`, читается в `:391`/`:407` |
| `0x0AE6B8B0` | INTF0 `INTF_LINE_COUNT` | +0x0B0 | то же | `sde_hw_intf.c:41`, читается в `:392`/`:408` |
| `0x0AE6BA6C` | INTF0 `INTF_STATUS` | +0x26C | то же | `sde_hw_intf.c:65`; бит0 в `:405` |
| `0x0AE6C000` | INTF1 timing engine enable | +0x000 | `live.dts:31187` | `sde_hw_intf.c:12` |
| `0x0AE6C0A8` | INTF1 count enable | +0x0A8 | то же | `sde_hw_intf.c:39` |
| `0x0AE6C0AC` | INTF1 `INTF_FRAME_COUNT` | +0x0AC | то же | `sde_hw_intf.c:40` |
| `0x0AE6C0B0` | INTF1 `INTF_LINE_COUNT` | +0x0B0 | то же | `sde_hw_intf.c:41` |
| `0x0AE6C26C` | INTF1 `INTF_STATUS` | +0x26C | то же | `sde_hw_intf.c:65` |

### 2.5 DSI PLL

| Адрес | Что | Источник адреса (ФАКТ) | Источник смысла (ФАКТ) |
|---|---|---|---|
| `0x0AE94AB0` | PLL0 `PLL_COMMON_STATUS_ONE` (+0x1B0), бит0 = lock | `live.dts:31280-31285` (`reg = <0xae94900 0x260 ...>`), `map-disp:38` | `dsi_pll_7nm.c:134` (`0x01B0`), `dsi_pll_7nm.c:1331-1333` (poll `status & BIT(0)`) |
| `0x0AE96AB0` | PLL1 `PLL_COMMON_STATUS_ONE`, бит0 = lock | `live.dts:31296-31301`, `map-disp:38` | то же |

### 2.6 Что не читается и почему

- **KTZ8866 (i2c11, 0x11)** — не читается; I2C не трогаем (требование задания). В
  импортах PE нет I2C-функций (`out\pe.txt`).
- **QoS/danger/safe SDE** — в `map-disp` нет адресов этих регистров: есть только
  упоминание, что ret-патч выключил QoS-запись (`map-disp:115`). Поэтому пункт
  «DDR-трафик через QoS» пропущен; косвенная оценка трафика — только по
  `INTF_FRAME_COUNT` (§5).
- **Питание панели (VDDIO/VCI/ENP/ENN)** — не читается: это регуляторы/GPIO, а не
  MMIO дисплейного домена; в задании их нет. Этап D не доказывает наличие питания
  панели, он доказывает состояние MDSS/DSI/PLL.

---

## 3. Логика этапа D и gate'ы

Порядок в `StageD()` (`src\elishgpu.c:1317`):

1. Если `StageD` не включён — выход **до** `Arm()` и до любого MMIO (строка 1337).
2. Если глобальный `Guard` уже «залип» (был сбой чтения/сброса Guard) — выход с
   `reason=guard_stuck`; MMIO не трогается.
3. `Arm()` — Guard=1 + `ZwFlushKey` (строка 1340).
4. Снимаются QPC (с частотой) и UTC (строки 1347–1350).
5. **D1:** читается только `mdss_core_gdsc` `0x0AF03000` (строка 1354).
   - чтение не удалось → `D_ReadFail=1`, `Guard` остаётся 1, `D_Ran=0`,
     `Snap_Partial=1`;
   - `0xFFFFFFFF` → `D=off`, `noresp=1`, `D_Ran=1`;
   - бит31 == 0 → `D=off`, `D_Ran=1`;
   - бит31 == 1 → продолжаем.
6. **D2:** 12 CBCR dispcc (`D_REG`, строка 1382).
7. **D3:** DSI0/1 `CTRL` (+0x04) и `STATUS` (+0x08).
8. **D4:** INTF0/1: timing enable, count enable, frame count, line count, status.
9. **D5:** PLL0/1 status.
10. `D_Ran=1`, `Disarm()`; если `Disarm` не удался — `GuardStuck=1` и Guard
    остаётся 1.

Любой `0xFFFFFFFF` в теле D останавливает дальнейшие чтения и даёт
`reason=no_response_0xffffffff`. Любой сбой map/read оставляет Guard=1 — как в
этапах B/C.

**Про снимки.** Драйвер делает ровно один снимок на `IRP_MN_START_DEVICE`. Таймера,
потока, DPC и опроса нет. Второй снимок — это `pnputil /restart-device` (Stop/Start)
или перезагрузка. Это соответствует «достаточно перезапуска устройства» из задания.
`PoRegisterPowerSettingCallback` (как в `elishnt`, `elishnt.c:2416`) намеренно не
добавлялся: он потребовал бы конкурентного снимка вне одного guarded-пути, а
перезапуска устройства достаточно для Δframe/Δt. IOCTL тоже не добавлялся.
Поэтому минимальный интервал между снимками — это интервал между двумя
Start/restart; двух снимков подряд без Stop/Start драйвер сделать не может.

---

## 4. Формат журнала

Один блок на Start дописывается в `C:\Windows\elishgpu.log` (append + write-through).
В блоке появляются:

```
cfg: OneShot=... SnapReq=... StageB=... StageC=... StageD=...
...
stageD: cfg=1 gate_ran=1 ran=1 off=0 noresp=0 reason=none
D gdsc=0x........ pwr_on=1 sw_collapse=0 dsi0_en=1 dsi1_en=1 frame_count=... line_count=... timing_en=1 count_en=3 frame_count1=... line_count1=... timing_en1=1 count_en1=3 qpc=0x................ qpc_freq=... utc=0x................
D raw: dsi0_ctrl=0x........ dsi0_status=0x........ dsi1_ctrl=0x........ dsi1_status=0x........ intf0_status=0x........ intf1_status=0x........
D pll: pll0=0x........ lock0=1 pll1=0x........ lock1=1
D clk(raw/en/clk_off): mdp=0x......../1/0 pclk0=... pclk1=... byte0=... byte1=... esc0=... esc1=... ahb=... vsync=... rot=... lut=... rscc_ahb=...
result: err=0x00000000 ...
```

Пример **включённого** домена (числа условные, это не измерение):

```
stageD: cfg=1 gate_ran=1 ran=1 off=0 noresp=0 reason=none
D gdsc=0x82000000 pwr_on=1 sw_collapse=0 dsi0_en=1 dsi1_en=1 frame_count=1000000 line_count=1200 timing_en=1 count_en=3 frame_count1=999940 line_count=600 timing_en1=1 count_en1=3 qpc=0x000000174876e800 qpc_freq=10000000 utc=0x01dd6e7d3929f000
```

Пример **выключенного/недоказанного** домена:

```
stageD: cfg=1 gate_ran=1 ran=1 off=1 noresp=0 reason=display_gdsc_off
D=off gdsc=0x00000000 pwr_on=0 sw_collapse=1 dsi0_en=n/a dsi1_en=n/a frame_count=n/a line_count=n/a timing_en=n/a count_en=n/a frame_count1=n/a line_count1=n/a timing_en1=n/a count_en1=n/a qpc=0x000000174876e800 qpc_freq=10000000 utc=0x01dd6e7d3929f000
D=off: mdss_core_gdsc not proven on; no MDSS/DSI/dispcc reads performed
```

`D clk(...)` — формат `raw/en/clk_off`: `en` = бит0, `clk_off` = бит31.
`n/a` означает, что чтение не выполнялось (например, `D=off` или сработал
no-response).

Значения также пишутся в `HKLM\SYSTEM\CurrentControlSet\Services\elishgpu\Snap`:
`Snap_StageD`, `Snap_StageD_Cfg`, `StageD_GateRan`, `StageD_Ran`,
`StageD_Reason`, `Snap_D_Reason`, `D_Gdsc_*`, `D_Clk_*`, `D_Dsi*_*`,
`D_Intf*_*`, `D_Pll*_Status`.

---

## 5. Формула Δframe/Δt и пример разбора

Два снимка дают:

```
Δt_qpc = qpc2 - qpc1                 (тики QPC, монотонные)
Δt_s   = Δt_qpc / qpc_freq           (qpc_freq — из поля qpc_freq)

Δframe = (uint32)(frame_count2 - frame_count1)   // счётчик 32-битный
fps    = Δframe / Δt_s
```

Проверки корректности:

1. В обоих снимках `pwr_on=1`, `timing_en=1`, `dsi0_en=1` (для второго линка —
   `dsi1_en=1`, `timing_en1=1`).
2. `qpc_freq != 0`, `Δt_qpc > 0`.
3. `count_en & 3 == 3` (счётчик разрешён). Если `count_en=0`, `frame_count` может
   стоять при работающем скане — это **ГИПОТЕЗА/ограничение**, а не доказательство
   остановки.
4. Если `frame_count2 < frame_count1` и Δframe выглядит как огромное число — это
   сброс счётчика/переинициализация домена, а не «переполнение»: при 120 к/с
   32-битный счётчик переполняется примерно за 414 суток. Для 10–15 минут сна
   переполнение исключено.
5. `utc2 - utc1` (FILETIME, 100 нс) должен совпадать с `Δt_s` с точностью до
   задержки между снятием QPC/UTC и чтением кадров. Для Δt использовать QPC, UTC —
   для привязки к стенным часам.

Пример (числа условные; QPC 10 МГц):

```
qpc1 = 0x000000174876e800   (100 000 000 000 тиков)
qpc2 = 0x0000002540be4000   (160 000 000 000 тиков)
qpc_freq = 10000000
Δt_qpc = 60 000 000 000;  Δt_s = 6000 с = 100 мин

frame1 = 1 000 000
frame2 = 1 720 000
Δframe = 720 000
fps = 720000 / 6000 = 120.0

utc1 = 0x01dd6e7d3929f000
utc2 = 0x01dd6e8b31714800
(utc2 - utc1) / 10^7 = 6000 с   // сходится с Δt_s
```

Интерпретация:

| Наблюдение | Вывод |
|---|---|
| `fps ≈ 120` (или 60/30 — режим панели) | скан шёл всё время между снимками |
| `Δframe = 0`, `pwr_on=1`, `timing_en=1`, `count_en=3` | скан стоял, хотя домен включён |
| `Δframe = 0`, `count_en=0` | счётчик не разрешён; вывод о скане неопределён (см. ГИПОТЕЗЫ) |
| `D=off`, `pwr_on=0` | дисплейный домен был выключен в момент снимка |
| `frame_count2 < frame_count1` / огромный Δ | счётчик сброшен или домен переинициализирован; Δframe/Δt не считать |
| `0xFFFFFFFF` / `read_or_map_failure` | чтение не доказано; Guard остался 1, снимок неполный |

Ожидаемая частота: DT панели K81 задаёт 120 fps в timing@0
(`live.dts:29952`, `framerate = <0x78>`), а 60/30 — командами
`dispparam-pen-60hz/30hz` (`live.dts:29974-29976`), поэтому «норма» для этого
режима — 120 к/с.

---

## 6. Как снимать (сценарий для оператора; здесь не выполнялось)

`OneShot`, `Snap`, `StageB`, `StageC` остаются в самом ключе службы
(`...\Services\elishgpu`), как раньше; в подразделе `Parameters` читается только
`StageD`. Это сделано, чтобы не менять поведение A/B.

1. Включить этап D (создать подраздел и значение; по умолчанию 0):
   ```
   reg add "HKLM\SYSTEM\CurrentControlSet\Services\elishgpu\Parameters" /f
   reg add "HKLM\SYSTEM\CurrentControlSet\Services\elishgpu\Parameters" /v StageD /t REG_DWORD /d 1 /f
   ```
2. Перезапустить устройство драйвера (или перезагрузиться), чтобы получить снимок №1:
   ```
   pnputil /restart-device "ROOT\ELISHGPU"
   ```
3. Прочитать последний блок `C:\Windows\elishgpu.log`; убедиться, что есть
   `stageD: cfg=1 ...` и строка `D ...` (или `D=off`). Для двух последних снимков
   удобно:
   ```
   powershell -c "Select-String '^(D gdsc=|D=off|stageD:)' C:\Windows\elishgpu.log | Select-Object -Last 8"
   ```
4. Уснуть на 10–15 минут (экран погашен, кабель вынут, BT выключен).
5. После пробуждения снова перезапустить устройство — снимок №2.
6. Сравнить два последних блока по формуле §5. Если между снимками были другие
   перезапуски/перезагрузки, брать именно те два блока, между которыми лежит сон.
7. Выключить этап D:
   ```
   reg add "HKLM\SYSTEM\CurrentControlSet\Services\elishgpu\Parameters" /v StageD /t REG_DWORD /d 0 /f
   ```

Про `Guard`: если снимок D упал на чтении, драйвер оставляет `Guard=1`; следующий
Start откажется читать MMIO. Это ожидаемое поведение (как в A/B). Не сбрасывать
`Guard=0` вслепую: сначала смотреть `Snap_GuardStuck`, `D=...`, WHEA/дамп.

---

## 7. Сборка

Команда (выполнена в рабочей папке):

```
powershell -NoProfile -File .\build-elishgpu.ps1
```

Фактически запускался `& .\build-elishgpu.ps1`; результат:

- `clang exit: 0`, `lld-link exit: 0`, 15 предупреждений — все из заголовков WDK
  (`arm64_neon.h`, `wdm.h`, `ntddk.h`), из `elishgpu.c` предупреждений 0.
- `out\elishgpu.unsigned.sys`: 109 568 байт, `IMAGE_FILE_MACHINE_ARM64`,
  `IMAGE_SUBSYSTEM_NATIVE`.
- Импорты: `ntoskrnl.exe` + `HAL.dll` (`KeQueryPerformanceCounter`), I2C-импортов
  нет (`out\pe.txt`).
- SHA1:
  - SYS `a7192d6bd7c24b47dc70189ccdcb3b99ca462a7e`
  - source `d92d8f2f9fd9f801028066889b579cf9841da02e`
  - build script `047f4ba66216460646ea543d6a3daea7e751f2d5`

Файлы `sha1`, `sha1.txt` в корне и `out\` обновлены сборочным скриптом.

---

## 8. Проверки безопасности (ФАКТ)

1. **Нет записи в MMIO.** В исходнике нет `WRITE_REGISTER_*`/`WRITE_PORT*`
   (grep по строкам кода — 0; в файле есть только слово в комментарии).
   Единственное отображение — `MmMapIoSpaceEx(..., PAGE_READONLY | PAGE_NOCACHE)`
   (`src\elishgpu.c:755`), `Va` только читается через `READ_REGISTER_ULONG`
   (`:760`), затем `MmUnmapIoSpace` (`:766`).
2. **Allowlist на каждый адрес.** 29 новых записей в `gAllow`
   (`src\elishgpu.c:258-286`). Проверка `out\stageD-allowcheck.txt`: все
   `PA_*`, используемые в `StageD()`, присутствуют в allowlist (`allow=True`).
3. **GDSC первым и один.** В `StageD()` до проверки `pwr_on` нет ни одного
   `MmioRead`, кроме `PA_MDSS_GDSC` (`:1354`); `D_REG`-тело начинается только
   после `if (!E->D_PwrOn) ...` (`:1376`, `:1382`).
4. **D=off не читает MDSS/DSI/dispcc.** При бит31=0 или `0xFFFFFFFF` — `goto
   disarm`; в журнале `D=off`, в `Snap_D_Reason` — `display_gdsc_off` /
   `display_gdsc_noresp`.
5. **Guard.** `Arm()` перед D (`:1340`), `Disarm()` после (`:1445`); сбой
   map/read оставляет `Guard=1` и `GuardStuck=1`; `Stop` в этом случае Guard не
   сбрасывает.
6. **Нет I2C.** KTZ8866 не читается; в импортах PE нет I2C (см. `out\pe.txt`).
7. **Нет таймеров/потоков/DPC/опроса.** Один снимок на Start, как в A/B; этап D
   не создаёт ни потока, ни таймера.
8. **По умолчанию выключен.** `ReadStageD()` (`:570`) возвращает 0, если нет
   `Parameters`/`StageD`; `StageD()` выходит до `Arm()` при `!D_Enabled` (`:1337`).
9. **No-response — стоп.** `0xFFFFFFFF` в теле D останавливает дальнейшие чтения и
   даёт `reason=no_response_0xffffffff`.
10. **Без записи в QoS/клоки/питание.** В коде нет ни одного store в MMIO,
    включая dispcc/DSI/PLL; читаются только статусы.
11. **Только документированные адреса.** Каждый адрес в §2 имеет `путь:строка`;
    ни один не «вычислен на глаз». Для dispcc смещения взяты из
    `dispcc-kona.c`, т.к. в `map-disp` их нет (см. §2.2).

---

## 9. ГИПОТЕЗЫ (отдельно от ФАКТ)

1. **ГИПОТЕЗА (сильная):** при «выключенном экране» Windows `mdss_core_gdsc`
   остаётся с бит31=1, DSI/PLL/dispcc включены, скан идёт. Этап D это проверяет;
   заранее это не ФАКТ.
2. **ГИПОТЕЗА:** `INTF_FRAME_COUNT` будет расти ~120 к/с. Если UEFI не запрограммировал
   `INTF_FRAME_LINE_COUNT_EN=0x3` (Linux пишет его в `sde_hw_intf.c:315`), счётчик
   может стоять при работающем скане. Поэтому читается `count_en`; при `count_en=0`
   вывод «скан стоял» делать нельзя. Записи в `0xA8` нет — это было бы нарушением
   read-only.
3. **ГИПОТЕЗА:** бит0 `PLL_COMMON_STATUS_ONE` = lock на этом firmware. В Linux это
   условие успеха (`dsi_pll_7nm.c:1331-1333`), но Windows/UEFI мог оставить PLL в
   другом состоянии; читаем сырое значение и бит0.
4. **ГИПОТЕЗА:** `mdss_core_gdsc` бит31=1 достаточно, чтобы безопасно читать
   dispcc/DSI/INTF/PLL. Это правило проекта (как gate в A/B); отдельно проверяется
   только бит31. Если бит0 `SW_COLLAPSE` = 1, домен может быть в процессе
   сворачивания — код всё равно читает (так задано), но это остаточный риск; в
   журнале `sw_collapse` виден.
5. **ГИПОТЕЗА:** `lut` CBCR (`BRANCH_VOTED`) трактуется как обычный CBCR; её бит31
   может не означать halt. Поэтому в отчёте/журнале это только сырое значение.
6. **ГИПОТЕЗА:** панель (VDDIO/VCI/ENP/ENN) и подсветка (KTZ8866) не входят в
   `mdss_core_gdsc`; этап D их не проверяет. Он отвечает на вопрос «работает ли
   MDSS/DSI/скан», а не «есть ли питание на панели».
7. **ГИПОТЕЗА:** если `frame_count` не растёт, а `count_en=3`, `timing_en=1`,
   `dsi_en=1` — скан, скорее всего, остановлен, но это ещё не абсолютное
   доказательство: счётчик мог быть сброшен/не подключён к данному INTF. Для
   усиления нужен второй признак (line_count/DSI status) в том же снимке.
8. **ГИПОТЕЗА:** 32-битный счётчик не переполнится за 10–15 минут (при 120 к/с —
   ~414 суток до переполнения), поэтому уменьшение счётчика трактуется как
   сброс/переинициализация, а не wrap.
9. **ГИПОТЕЗА:** `utc` и `qpc` снимаются практически одновременно; расхождение
   между `(utc2-utc1)/1e7` и `Δt_qpc/qpc_freq` — это задержка выполнения, а не
   ошибка формулы. Для Δt использовать QPC.

---

## 10. Ограничения и что не сделано

- Драйвер **не подписан** и **не установлен**; на железе не запускался.
- Нет `PoRegisterPowerSettingCallback` и IOCTL: снимок только на Start/restart
  (обоснование — §3). Это осознанное упрощение, а не пропущенная часть A/B.
- QoS/danger/safe SDE не читаются: адресов нет в `map-disp` (только упоминание
  `map-disp:115`).
- KTZ8866/I2C не читаются по требованию.
- Питание панели/регуляторы не измеряются.
- `D=off` означает «домен не доказан включённым», а не «панель обесточена»:
  это разные вещи.
- В `stageD.diff` 12 «удалённых» строк — это изменённые строки (например,
  `gAllow`-элемент с запятой, строка `cfg:`), а не удалённая функциональность.

---

## 11. Файлы результата

```
C:\elish-pc\work\dev\elishgpu-d\
  src\elishgpu.c                 — исходник с этапом D
  out\elishgpu.unsigned.sys      — сборка (109 568 байт, ARM64)
  out\build.log                  — clang/lld/PE, exit 0
  out\pe.txt                     — ARM64/native, импорты ntoskrnl+HAL
  out\stageD-allowcheck.txt      — все D-адреса в allowlist
  out\build-run.txt              — вывод последней сборки
  stageD.diff                    — полный diff к базовому elishgpu
  REPORT-elishgpu-base.md        — исходный REPORT.md (база)
  REPORT.md                      — этот отчёт
  sha1, sha1.txt, out\sha1*      — хеши
```

Контрольные SHA1 (совпадают с `sha1`):

```
a7192d6bd7c24b47dc70189ccdcb3b99ca462a7e  out\elishgpu.unsigned.sys
d92d8f2f9fd9f801028066889b579cf9841da02e  src\elishgpu.c
047f4ba66216460646ea543d6a3daea7e751f2d5  build-elishgpu.ps1
```
