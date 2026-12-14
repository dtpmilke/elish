# Клоки/PLL/частоты/BCM по исходникам SM8250 — данные для qcpep (генератор v2)

## 1. PLL: типы, регистры, значения

### 1.1 Типы PLL в kona (по *-kona.c) и их совместимость с live.dts

| PLL | Тип (kona) | Где описан | В qcpep |
|---|---|---|---|
| cam_cc_pll0/1/3/4 | **Lucid** | camcc-kona.c:178-210, 254-286, 379-411, 434-466 | есть |
| cam_cc_pll2 | **Zonda** (+конфиг v2) | camcc-kona.c:309-356, v2:324-334 | есть |
| disp_cc_pll0/1 | **Lucid** | dispcc-kona.c:209-269 | есть |
| gpu_cc_pll1 | **Lucid** | gpucc-kona.c:69-101 | есть |
| gpu_cc_pll0 | в kona нет (GMU-управляемый) | — | есть (15 конфигов) |
| video_pll0 | **Lucid** | videocc-kona.c:123-155 | есть |
| video_pll1 | **Lucid** (+v2) | videocc-kona.c:157-201 | нет в qcpep |
| gpll0, gpll9 | **Lucid fixed, БЕЗ .config** | gcc-kona.c:173-239 | есть |
| npu_cc_pll0/1 | **Lucid** | npucc-kona.c:137-198 | есть |

- FACT: elish использует **v2-варианты**: `compatible = "qcom,camcc-kona-v2"` (live.dts:3701), `"qcom,videocc-kona-v2"` (live.dts:3688) → применять `cam_cc_pll2_config_sm8250_v2` (l=0x4B) и `video_pll1_config_sm8250_v2` (l=0x2B, alpha=0xC000), а не базовые (camcc-kona.c:2792-2797, videocc-kona.c:648-650).
- FACT: gpll0/gpll9 в kona — fixed (нет alpha_pll_config), программируются загрузчиком — gcc-kona.c:173-239.

### 1.2 Регистры PLL (clk-alpha-pll.c:65-150, clk-alpha-pll.h:11-41)

- **LUCID**: L=0x04, CAL_L=0x08, USER_CTL=0x0c, USER_CTL_U=0x10, USER_CTL_U1=0x14, CONFIG_CTL=0x18, CONFIG_CTL_U=0x1c, CONFIG_CTL_U1=0x20, TEST_CTL=0x24, TEST_CTL_U=0x28, TEST_CTL_U1=0x2c, STATUS=0x30, OPMODE=0x38, ALPHA=0x40 (clk-alpha-pll.c:111-126)
- **ZONDA**: L=0x04, ALPHA=0x08, USER_CTL=0x0c, CONFIG_CTL=0x10/0x14/0x18, TEST_CTL=0x1c/0x20/0x24, OPMODE=0x28, STATUS=0x38 (:127-139)

### 1.3 Значения config из kona (alpha_pll_config)

| PLL | l | alpha | config_ctl | ctl_hi | ctl_hi1 | user_ctl | user_hi | user_hi1 | test_ctl |
|---|---|---|---|---|---|---|---|---|---|
| cam_cc_pll0 (camcc:178) | 0x3E | 0x8000 | 0x20485699 | 0x00002261 | 0x329A699C | 0x00003100 | 0x00000805 | 0 | 0 |
| cam_cc_pll1 (:254) | 0x1F | 0x4000 | 0x20485699 | 0x00002261 | 0x329A699C | 0x00000100 | 0x00000805 | 0 | 0 |
| cam_cc_pll2 (Zonda, v2 :324) | **0x4B** | 0 | 0x08200920 | **0x05002015** | 0 | 0x00000100 | 0 | 0 | — |
| cam_cc_pll3/4 (:379/:434) | 0x24 | 0x7555 | 0x20485699 | 0x00002261 | 0x329A699C | 0x00000100 | 0x00000805 | 0 | 0 |
| disp_cc_pll0 (dispcc:209) | 0x47 | 0xE000 | 0x20485699 | 0x00002261 | 0x329A699C | 0 | 0x00000805 | 0 | 0 |
| disp_cc_pll1 (:243) | 0x1F | 0x4000 | то же | | | 0 | 0x00000805 | 0 | 0 |
| gpu_cc_pll1 (gpucc:69) | 0x1A | 0xAAA | 0x20485699 | 0x00002261 | 0x329A699C | 0 | 0x00000805 | 0 | 0 |
| video_pll0 (videocc:123) | 0x25 | 0x8000 | 0x20485699 | 0x00002261 | 0x329A699C | 0 | 0x00000805 | 0 | 0 |
| video_pll1 (v2 :169) | 0x2B | 0xC000 | 0x20485699 | 0x00002261 | 0x329A699C | 0 | 0x00000805 | 0 | 0 |
| npu_cc_pll0 (npucc:122) | 0x1F | — | (см. файл) | | | | | | |
| npu_cc_pll1 (:181) | 0x4E | — | | | | | | | |

### 1.4 Формат PLLConfig-записи qcpep (разбор бинаря, шаг 0x40) — **новое**

Дамп всех 18 Source (корень 0x140189850, srcs 0x1401993d0) и их массивов (python-разбор `qcpep8250.orig.sys`):

```
+0x00 u64 freq (Гц)
+0x08 u64 parent* = /arc/client/rail_xo (0x1401979f0)
+0x10 u32 = 0        +0x14 u32 = 0
+0x18 u32 postdiv (1)
+0x1c u32 L          +0x20 u32 alpha (16-битная дробь)
+0x24 u32 alpha_mode (1)
+0x28 u32 prediv-bytes (0 или 2)
+0x2c u32 vlvl (0x30/0x80/0xC0/0x100 — растёт с частотой)
+0x30 u32 X (0xffff0002 | 0x00020001 | 0)
+0x34 u32 Y (0x56 при X≠0, иначе 0)
+0x38/+0x3c = 0
```
- FACT: L/alpha в записях семантически идентичны kona `l`/`alpha` — сходимость частот: cam_cc_pll0 1200 МГц (L=0x3E, α=0x8000) ≡ cam_cc_pll0_config; disp_cc_pll0 1380 МГц (L=0x47, α=0xE000) ≡ disp_cc_pll0_config; gpu_cc_pll1 500 МГц (L=0x1A, α=0xAAA) ≡ gpu_cc_pll1_config (дамп записи @0x140172e20 vs gpucc-kona.c:69-72).
- FACT: драйвер пишет **L→base+0x04, alpha→base+0x40, OPMODE→base+0x38** — дизассемблирование ops-таблицы 0x14019f960 (все PLL кроме cam_cc_pll2): ops[4]=FUN_1401004e0→FUN_140100228 @0x1401002e4/0x140100320/0x140100444; FUN_1401000d8 @0x140100100-0x140100140. Это **точно карта LUCID** (ALPHA=0x40, OPMODE=0x38).
- FACT: отдельный config-writer (ops+0x60 = FUN_140100770 @0x140100788-0x14010080c) пишет CONFIG_CTL→0x18/0x1c/0x20, TEST_CTL→0x24/0x28/0x2c, USER_CTL→0x0c/0x10/0x14 — **байт-в-байт карта LUCID**; для cam_cc_pll2 — ops-таблица 0x14019f9f0, writer FUN_1401011d0: CONFIG_CTL→0x10/0x14/0x18, TEST_CTL→0x1c/0x20/0x24 — **карта ZONDA**.
- **ВЫВОД: «Trion-алгоритма» программирования в qcpep НЕТ.** HAL уже Lucid/Zonda (совпадает с классификацией kona: cam_cc_pll2 = Zonda — единственный с ops 0x14019f9f0, halflags=0x8). «Trion-конфиги» из sm8250_fix_report.txt:653-662 — это **значения** 8150, не смещения регистров. Lucid/Zonda-значения из kona **записываемы** в эту структуру (L/α — уже совместимы и совпадают).
- HYPOTHESIS: поля +0x2c/+0x30/+0x34 записей (vlvl + «0xffff0002/0x20001» + «0x56») — это lvl напряжения + per-VCO test/cal значения 8150 (те самые «конфиги»). Кто передаёт их в config-writer (9-dword struct: config_ctl×3, test_ctl×3, user_ctl×3) — в ходе разбора не найдено (вызов через ops[12], косвенный). **Проверка обязательна**: kd read-back base+0x18..0x2c после init PLL.

## 2. ftbl: таблицы частот kona для проблемных RCG

- FACT: на kona многие «проблемные» RCG **вообще не имеют частотных таблиц** — частота считается от PHY-родителя:
  - `disp_cc_mdss_byte0/1_clk_src` (dispcc-kona.c:377-422): ftbl = только `F(19200000, P_BI_TCXO, 1, 0, 0)`; parent_map_2 = {XO:0, DSI0_PHY_PLL_OUT_BYTECLK:1, DSI1:2, TEST:7}; ops `clk_byte2_ops`, mnd_width=0, hid_width=5. «Нет 12800000/19200000» в отчёте — 8150-наследие.
  - `disp_cc_mdss_pclk0/1` (:738-778): **freq_tbl отсутствует**, parent_map_6 = {XO:0, DSI0_PHY_PLL_OUT_DSICLK:1, DSI1:2, TEST:7}, ops `clk_pixel_ops`, mnd_width=8.
  - `disp_cc_mdss_esc0/1`, dp_aux*, edp_aux, vsync: ftbl = та же «только XO» (parent_map_2 / map_1).
  - `gcc_usb30_prim/sec_mock_utmi` (gcc-kona.c): ftbl = `ftbl_gcc_ufs_card_phy_aux_clk_src` = только `F(19200000, P_BI_TCXO, 1, 0, 0)`, parent_map_0 = {XO:0, GPLL0:1, GPLL0_EVEN:6, TEST:7}; postdiv 0xf050/0x10050 width 2. «Нет 20/40/60 МГц» — 8150-наследие.
- FACT: таблицы с реальным содержимым:
  - `gpu_cc_gmu_clk_src` (gpucc-kona.c:103-108): `F(19200000, P_BI_TCXO,1,0,0), F(200000000, P_GPLL0_OUT_MAIN_DIV,1.5,0,0), F(500000000, P_GPU_CC_PLL1_OUT_MAIN,1,0,0)`; parent_map_0 = {XO:0, GPU_CC_PLL0_OUT_MAIN:1, GPU_CC_PLL1_OUT_MAIN:3, GPLL0_OUT_MAIN:5, GPLL0_OUT_MAIN_DIV:6, TEST:7}. 400 МГц в kona нет; GMU_FREQUENCY = **200 МГц** (kgsl_gmu.h:12).
  - `disp_cc_mdss_mdp_clk_src` (dispcc: ftbl_disp_cc_mdss_mdp_clk_src): 19.2M(XO), 85.7/100/150/200/300M (disp_cc_pll1, div 7/6/4/3/2), 345/460M (disp_cc_pll0, div 4/3). 171428571 Гц нет (8150).
  - `disp_cc_mdss_rot_clk_src`: 19.2M, 200/300M (PLL1/3,2), 345/460M (PLL0/4,3); 200M — «только в 8250».
  - `video_cc_mvs0_clk_src` (videocc:317-325): только `F(720M/1014M/1098M/1332M, P_VIDEO_PLL0_OUT_MAIN, 1, 0, 0)` (4 точки vs 10 в qcpep).
  - `gcc_cpuss_ahb_clk_src`: `F(19200000, XO,1), F(50000000, P_GPLL0_OUT_MAIN, 12), F(100000000, P_GPLL0_OUT_MAIN, 6)` — 50/100 МГц **есть в kona, нет в qcpep** → добавить.
  - `video_cc_mvs1`: 806/1040/1098/1332M (v1) или 840/1098/1332M (v2, videocc:317).
- HYPOTHESIS: политика v2 для ftbl — не урезать точки, которые запрашивает Windows (например GMU 400 МГц, mvs0 200-533 МГц), а пересчитать для них M/N/D и mux по kona parent_map + L/α PLL (возможны: диапазон Lucid 249.6М–2Г). Для byte/pclk — частотные точки бессмысленны: mux на DSI PHY, M/N/D считает драйвер дисплея; в qcpep-доменах оставить только XO-точку и корректный pmap.

## 3. BCM/шины

- FACT: пул BCM-имён qcpep (RVA 0x17eb60): `ACV ALC MC0 SH0 MM0 CO0 CE0 CN0 MM1 QUP0 SH2 MM2 SH3 SN0 SN1 SN2 CO2 IP0 SN3 SN4 SN8 SN9 SN11 SN14 SN15` (дамп .rdata; icb3 REPORT:53-67).
- FACT: BCM-имена живого DT (live.dts:8353-8613, `qcom,bcm-name`): ACV, ALC, MC0, SH0, MM0, CE0, IP0, MM1, SH2, MM2, QUP0, SH3, MM3, SH4, SN0, CO0, CN0, SN1, SN2, CO2, SN3, SN4, SN5, SN6, SN7, SN8, SN9, SN11, SN12 (+повторы). **SN14/SN15 нет** — единственные имена, ломающие init арбитра (живой kd, found-pep:23).
- FACT: связи master→slave (ad-hoc-bus live.dts; ID сверены с include\dt-bindings\msm\msm-bus-ids.h):
  - **GFX3D→EBI1**: `mas-qnm-gpu` cell-id **0x1a** (=MSM_BUS_MASTER_GRAPHICS_3D, msm-bus-ids.h:139) → `slv-qns-llcc` (cell-id 0x302, **BCM SH0** phandle 0x145, live.dts:10342-10350) → `mas-llcc-mc` (0x81) → `slv-ebi` (cell-id **0x200** =SLAVE_EBI_CH0, **BCM MC0+ACV** phandles 0x148/0x149, live.dts:10399-10407); ветка `slv-qns-gem-noc-snoc` (0xfa). То же в legacy-векторах: `grp3d = <0x1a 0x200…>` (live.dts:38291-38295).
  - **MDP→EBI1**: `mas-qxm-mdp0/1` cell-id **0x16/0x17** (=MASTER_MDP_PORT0/1, msm-bus-ids.h:135-136) на fab-mmss_noc, **BCM MM1** (phandle 0x10e, live.dts:9490-9520) → … → slv-ebi (MC0/ACV); legacy `mdss_sde = <0x16 0x200, 0x17 0x200…>` (live.dts:22274).
  - **ROTATOR**: `mas-qxm-rot` cell-id 0x19 (=MASTER_ROTATOR, msm-bus-ids.h:138), legacy `mdss_rotator` (live.dts:31102).
  - **APPSS→EBI1**: `mas-chm-apps` → **BCM SH4** (phandle 0x102, live.dts:9243-9250), далее llcc(SH0)/ebi(MC0+ACV).
- FACT: icb3-ремап (icb3 REPORT:53-61): SH2→SH5, SH3→SH4, SN3→CO3, SN4→SN3, SN8→SN6, SN9→SN7, SN11→SN8, SN14→SN12, SN15→SN11.
- HYPOTHESIS: из 9 ремапов обязательны только SN14→SN12/SN15→SN11 (их нет в cmd-db). Остальные 7 — позиционные (слот i списка = порт i арбитра; имена SH2/SH3/SN3… в live.dts есть, но это другие физические порты, чем в 8150). Косвенное подтверждение: SH3→SH4 попадает точно в APPS-BCM 8250 (SH4, live.dts:9248). Полная семантическая сверка — по port-map в aop_a.img (cmd-db), её в этом разборе нет.

## 4. Спецификация «генератор v2»

**Что перегенерировать ЦЕЛИКОМ из kona** (не точечно):

| Таблица qcpep | Источник v2 | Формат входа | Что делаем |
|---|---|---|---|
| PLLConfig-массивы 18 Source (шаг 0x40) | kona alpha_pll_config + частотные планы | *-kona.c | L/α = из freq/19.2МГц (уже ок); vlvl — по vdd-классам kona; **заменить** config_ctl/test_ctl/user_ctl-связанные поля (+0x2c..0x34) значениями kona (таблица §1.3, с учётом v2); признак «не перепрограммировать» (Source flags бит29) — для gpll0/gpll9 |
| Config-blob (9 dword: ctl×3/test×3/user×3) | §1.3 | *-kona.c | Lucid-тройки 0x20485699/0x00002261/0x329A699C (user 0x00000805…); Zonda для cam_cc_pll2 (0x08200920/0x05002015) |
| FreqEntry-таблицы RCG (домены) | kona ftbl + parent_map | *-kona.c | сохранить частотные точки Windows, mux перенумеровать по kona pmap, M/N/D пересчитать; добавить gcc_cpuss_ahb 50/100 МГц; byte/pclk/esc/mock_utmi — только XO + корректный pmap |
| Пул BCM-имён (RVA 0x17eb60) | icb3-список | icb3 REPORT §3 | перенести в генератор (9 правок), опционально — переснять позиционный ремап по port-map cmd-db |

**Порядок работ:**
1. Доп. RE (mimo -Pro, 1 шт.): кто вызывает ops[12] (FUN_140100770) и с каким указателем — зафиксировать маппинг полей записей +0x2c..+0x34 → регистры. До этого — kd-снятие: после init под kd прочитать base+0x04/0x0c/0x10/0x18/0x24/0x40 у cam_cc_pll0 и сверить с ожидаемыми kona-значениями.
2. Написать `gen_sm8250_v2.py` (песочница work\dev\qcpep-v2\): парсер kona-* (как parse_linux в gen_sm8250_fix.py:105-153, но источники *-kona.c + флаг v2 из live.dts) → JSON {pll_configs, ftbl, pmap, bcm_pool} → патчер qcpep8250.orig.sys (формат RVA→dword как sm8250_fix.json).
3. Сборка файлового qcpep (как icb3: снятие подписи, CheckSum), подпись координатором.
4. Проверка на планшете: загрузка под kd, на break — `db qcpep8250+0x17eb60 L0x78` (пул BCM), `dq` PLL-записей; после загрузки — PLL lock (чтение STATUS base+0x30 bit?/MODE bit31), частоты UART/дисплея/видео, `[qcpep+1d4ea4]=2` (арбитр), Wi-Fi/SSH живы. Одна правка на загрузку, откат `.reboot` из kd.

**Риски:**
- **Высокий** — PLL config-значения (CONFIG_CTL/TEST_CTL): неверные → нет lock / мигание и отказ дисплея/cam/video при modeset (found-pep:42). Смягчение: сначала только cam/disp PLL, под kd, с готовым v8g-откатом.
- **Средний** — ftbl: неверный mux/M/N/D → неверная частота (UART/QUP — «мгновенный сброс», журнал п.16). Смягчение: не трогать уже починенные gen v1 узлы (vote gpll0/qupv3).
- **Средний** — поля +0x2c..+0x34 записей (неполный разбор): ошибка → тихая деградация PLL. Смягчение: п.1 (kd read-back) до генерации.
- **Низкий** — BCM-имена: icb3 уже живьём проверен (регрессия elishbat Code 10 — known).
- **Низкий** — gpll0/gpll9: не перепрограммировать (fixed в kona), только vote-регистры (уже починены v1).

**Не проверено в этом разборе:** позиционная семантика 7 из 9 icb3-ремапов (нужен port-map из aop_a.img); кто вызывает config-writer ops[12]; npu_cc_pll — вне задачи, но типы Lucid подтверждены (npucc-kona.c:141,197).
