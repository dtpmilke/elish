# PLAN.md — GPU-чистый старт Adreno 650 (SM8250 / kona)

Рабочий пакет: только чтение, без правок ACPI/драйверов/прошивки и без записи в регистры.
Задача пакета — снять исходное состояние железа и понять, где обрывается путь Windows → GPU,
не меняя ни один байт в системе.

## 0. Границы, источники, обозначения

**Разрешено в этом пакете:** `!dd /uc` / `!db` (физическая память) под kd, только по адресам из
`checks\*.txt`. `/uc` — чтение без кэша; если сборка kd не принимает этот синтаксис, пакет
не правится «на ходу»: запуск останавливается и результат сообщается. Всё остальное — чтение исходников.

**Запрещено:** запись в регистры/память, `ed`/`!ed`/`eb`, `wrmsr`, сбросы через kd,
перезагрузка через kd, любые правки ACPI/INF/UEFI/драйверов в этом пакете.

**Источники истины (в порядке приоритета):**

1. Сводка сверки: `C:\elish-pc\work\deepseek\20261106-215507-g-gpu-merge.answer.md`
   (далее `MERGE`). При расхождении адресов действует правило слов, см. §1.
2. Два исходных ответа:
   `...\20261106-201807-g-gpu-clean.answer.md` (далее `DS-A`),
   `...\20261106-201807-gpu-clean.answer.md` (далее `DS-B`).
3. DT: `C:\elish-pc\data\share\elish.dts` (далее `DT`).
4. Ядро Xiaomi: `C:\elish-pc\data\share\drv\linux-ref\xiaomi-elish-r-oss`
   (далее `K`), файлы `drivers\gpu\msm\adreno*`, `kgsl*`, `a6xx*`.
5. Для «кто в Windows» — фактически лежащие в проекте DSDT v7, INF и UEFI:
   `C:\elish-pc\data\xe\elish-windows\acpi\v7\elish-v6-DSDT.dsl` (далее `DSDT`),
   `C:\elish-pc\data\share\drv\kona\...` (далее `INF`),
   `C:\elish-pc\data\xe\elish-windows\uefi\...\MemoryMapLib.c` (далее `UEFI`).

**Обозначения:**

* **ФАКТ** — есть прямая ссылка `файл:строка` или однозначная арифметика из неё.
* **ГИПОТЕЗА** — вывод по контракту драйвера/архитектуре, прямого подтверждения нет.
* Статус в проекте: ✅ есть и корректно; ⚠️ есть частично/не тому устройству; ❌ нет/блокер;
  ❓runtime-состояние неизвестно, надо снять.

---

## 1. Адресная арифметика: почему нельзя путать слова и байты

### 1.1. Правило

**ФАКТ:** в vendor-KGSL смещения регистров GPU заданы в 32-битных словах, а не в байтах:

* `adreno_regread()`: `readl_relaxed(device->reg_virt + (offsetwords << 2))`
  — `K\drivers\gpu\msm\adreno.c:3245-3261`.
* `gmu_core_regread()`: `offsetwords -= gmu2gpu_offset; reg = reg_virt + (offsetwords << 2)`
  — `K\drivers\gpu\msm\kgsl_gmu_core.c:199-212`.
* `gmu2gpu_offset = (gmu->reg_phys - device->reg_phys) >> 2`
  — `K\drivers\gpu\msm\kgsl_gmu.c:1345-1346`;
  для DT это `(0x03D6A000 - 0x03D00000) >> 2 = 0x1A800`.
* `_regwrite()` в GMU-драйвере также делает `regbase + (offsetwords << 2)`
  — `K\drivers\gpu\msm\adreno_a6xx_gmu.c:61-67`.

Отсюда: **физ. адрес = база блока + (offsetwords << 2)**.
Для GPU-ядра база `0x03D00000` (`DT:38258`), для GMU — `0x03D6A000` (`DT:38860`),
для RSCC — `0x03DE0000` (`DT:38258`), для PDC CFG — `0x0B290000` (`DT:38860`).

Исключение: регистры GPUCC из clock-драйвера (`gpucc-kona.c`) и SMMU из `arm-smmu-regs.h`
заданы **байтовыми** смещениями; их не надо умножать на 4. Это отдельно помечено в таблице.

### 1.2. Проверенные абсолютные адреса

| Регистр | Offset (источник) | <<2 | Абсолютный адрес | Проверка |
|---|---:|---:|---|---|
| `A6XX_GMU_CM3_SYSRESET` | `0x1F800` (`a6xx_reg.h:1003`) | `0x7E000` | `0x03D7E000` | `0x3D00000 + 0x7E000` |
| `A6XX_GMU_CM3_FW_INIT_RESULT` | `0x1F81C` (`a6xx_reg.h:1008`) | `0x7E070` | `0x03D7E070` | `MERGE:45`, `DS-B:296` |
| `A6XX_GMU_HFI_CTRL_STATUS` | `0x1F980` (`a6xx_reg.h:1045`) | `0x7E600` | `0x03D7E600` | `MERGE:223` |
| `A6XX_GMU_CM3_DTCM_START` | `0x1C400` (`a6xx_reg.h:991`) | `0x71000` | `0x03D71000` | breadcrumb `+0x3FDC` → `0x03D74FDC` (`adreno_a6xx_gmu.c:400-402`) |
| `A6XX_GPU_RSCC_RSC_STATUS0_DRV0` | `0x4` (`a6xx_reg.h:1118`) | `0x10` | `0x03DE0010` | `MERGE:46` |
| `A6XX_RSCC_SEQ_BUSY_DRV0` | `0x101` (`a6xx_reg.h:1130`) | `0x404` | `0x03DE0404` | `MERGE:224` |
| `A6XX_GPU_CC_CX_GDSCR` | `0x2441B` (`a6xx_reg.h:1115`) | `0x9106C` | `0x03D9106C` | совпадает с `DT:3990` |
| `A6XX_GPU_CC_GX_GDSCR` | `0x24403` (`a6xx_reg.h:1113`) | `0x9100C` | `0x03D9100C` | совпадает с `DT:4016` |
| `A6XX_GPU_CC_GX_DOMAIN_MISC` | `0x24542` (`a6xx_reg.h:1114`) | `0x91508` | `0x03D91508` | совпадает с `DT:4004` |
| `A6XX_RBBM_STATUS` | `0x210` (`a6xx_reg.h:123`) | `0x840` | `0x03D00840` | **исправление MERGE:239** |
| `A6XX_RBBM_SECVID_TRUST_CNTL` | `0xF400` (`a6xx_reg.h:430`) | `0x3D000` | `0x03D3D000` | **исправление старого `0x3D0F400`** |
| `A6XX_CP_SQE_CNTL` | `0x808` (`a6xx_reg.h:52`) | `0x2020` | `0x03D02020` | **исправление `0x03D020C8`** |
| `A6XX_GBIF_HALT` | `0x3C45` (`a6xx_reg.h:885`) | `0xF114` | `0x03D0F114` | `MERGE:136` |
| `PDC_GPU_ENABLE_PDC` | `0x1140` (`a6xx_reg.h:1138`) | `0x4500` | `0x0B294500` | **исправление `0x0B290000`** |
| `PDC_GPU_SEQ_START_ADDR` | `0x1148` (`a6xx_reg.h:1139`) | `0x4520` | `0x0B294520` | **исправление `0x0B290000`** |
| `GPU_CC_CX_GMU_CLK` CBCR | `0x1098` байт (`gpucc-kona.c:172-177`) | — | `0x03D91098` | база GPUCC `0x03D90000` |
| `GPU_CC_AHB_CLK` CBCR | `0x1078` байт (`gpucc-kona.c:132-143`) | — | `0x03D91078` | база GPUCC |
| `GPU_CC_CXO_CLK` CBCR | `0x109C` байт (`gpucc-kona.c:267-277`) | — | `0x03D9109C` | база GPUCC |
| `GPU_CC_GX_GMU_CLK` CBCR | `0x1064` байт (`gpucc-kona.c:280-287`) | — | `0x03D91064` | база GPUCC |
| SMMU `sCR0` | `0x0` байт (`arm-smmu-regs.h:26`) | — | `0x03DA0000` | база SMMU `DT:11778` |
| SMMU `ID0..ID3` | `0x20..0x2C` байт (`arm-smmu-regs.h:48-51`) | — | `0x03DA0020..0x03DA002C` | база SMMU |
| SMMU TCU | `0x03DC2000`, `0x20` | — | `0x03DC2000` | `DT:11778` |
| TBU0 status | `0x03DC2200`, `0x8` | — | `0x03DC2200` | `DT:11799` |
| TBU1 status | `0x03DC2208`, `0x8` | — | `0x03DC2208` | `DT:11807` |

**Важно:** исправления `RBBM_STATUS`, `SECVID_TRUST_CNTL`, `CP_SQE_CNTL` и `PDC_*` — не
косметика. Старые значения получались, если offsetwords считать байтами. При таком чтении
`0x03D00210` попадёт в середину RBBM-блока, а `0x03D0F400` — в GBIF/окрестности, то есть
будет прочитан не тот регистр. Все проверки ниже используют только адреса из этой таблицы.

### 1.3. Что именно исправлено относительно `MERGE` / старых ответов

| Параметр | Было в `MERGE`/`DS-B` | Правильно | Почему |
|---|---|---|---|
| `A6XX_RBBM_STATUS` | `0x03D00210` (`MERGE:239`, `DS-B:424`) | `0x03D00840` | `0x210 << 2 = 0x840`; `adreno.c:3261` |
| `A6XX_RBBM_SECVID_TRUST_CNTL` | `0x03D0F400` (`DS-B:425`) | `0x03D3D000` | `0xF400 << 2 = 0x3D000`; `a6xx_reg.h:430` |
| `A6XX_CP_SQE_CNTL` | `0x03D020C8` (`MERGE:165`) | `0x03D02020` | `0x808 << 2 = 0x2020`; `a6xx_reg.h:52` |
| `PDC_GPU_ENABLE_PDC` | `0x0B290000` (`DS-A:270`) | `0x0B294500` | `0x1140 << 2 = 0x4500`; `adreno_a6xx_gmu.c:275-276` |
| `PDC_GPU_SEQ_START_ADDR` | `0x0B290000` | `0x0B294520` | `0x1148 << 2 = 0x4520` |
| SMMU `IDR0` | `0x03DA0000 L4` (`MERGE:236`) | `sCR0` в `0x03DA0000`, `ID0..ID3` в `0x03DA0020` | `arm-smmu-regs.h:26,48-51`; по `0x0` лежит `sCR0`, не `IDR0` |
| QFPROM speed-bin | `0x00784198` | `0x00784198` (байт `0x0078419B`) | `DT:8291-8307`; арифметика верна |

---

## 2. Чек-лист ресурсов Adreno 650

Легенда статуса: ✅ есть; ⚠️ есть, но не тому устройству/частично; ❌ нет/блокер; ❓ неизвестно.
В колонке «Снять» — номер проверки из `checks\`, которая закрывает runtime-неизвестность.
Адреса/окна и привязки в 2.1–2.2 — **ФАКТ** по `DT`/`DSDT`/`INF`; в 2.3–2.4 колонка
«Кто даёт в Windows» — **ГИПОТЕЗА**, если рядом не стоит `DSDT`/`INF`/`UEFI`-ссылка.

### 2.1. MMIO

| Ресурс | Адрес / размер | DT:строка | Кто даёт в Windows | Статус в проекте | Снять |
|---|---|---|---|---|---|
| GPU core (`kgsl_3d0_reg_memory`) | `0x03D00000` / `0x40000` | `DT:38258` | ACPI `_CRS`, имя `GFX_REGS` → QCDX | ⚠️ окно `0x03D00000/0x3F010` есть (`DSDT:14874-14876`), но узел `QCOM2536` (`DSDT:14832`), а QCDX ждёт `QCOM253A` (`qcdx8250.inf:158`) | 5 |
| CX DBGC | `0x03D61000` / `0x800` | `DT:38258` | `_CRS`, `GFX_REG_CONT` | ⚠️ покрыто окном `0x03D60000/0x3F000` (`DSDT:14878-14880`), узел `QCOM2536` | — |
| GMU CSR | `0x03D6A000` / `0x30000` | `DT:38860` | `_CRS`, `GFX_REG_CONT` → QCDX | ⚠️ то же окно `0x03D60000/0x3F000`; узел `QCOM2536` | 4 |
| PDC CFG | `0x0B290000` / `0x10000` | `DT:38860` | `_CRS`, `GPU_PDC_REGS` | ⚠️ окно есть (`DSDT:14886-14888`), узел `QCOM2536` | — |
| PDC SEQ | `0x0B490000` / `0x10000` | `DT:38860` | `_CRS`, `GPU_PDC_SEQ_MEM` | ⚠️ окно есть (`DSDT:14890-14892`); у A650 `pdc_in_aop=true` (`adreno-gpulist.h:1224`), хост SEQ не пишет | — |
| GPUCC | `0x03D90000` / `0x9000` | `DT:3727` | `_CRS`, `GPU_CC` → QCDX/PEP | ⚠️ окно есть (`DSDT:14894-14896`); в UEFI `GPU_CC = 0x02C90000` — адрес SM8150 (`MemoryMapLib.c:36`) | 2a/2 |
| RSCC | `0x03DE0000` / `0x10000` | `DT:38258` | `_CRS`, `GPU_RSCC` → QCDX | ⚠️ окно есть (`DSDT:14898-14900`), узел `QCOM2536` | 4 |
| ISENSE | `0x03D8B000` / `0x2000` | `DT:38258` | `_CRS` / QCDX | ⚠️ попадает в окно `0x03D60000/0x3F000` | — |
| QDSS GFX | `0x06900000` / `0x80000` | `DT:38258` | QDSS / отдельный драйвер | ❓ в `GPU0._CRS` не видно; для GPU-старта не нужно | — |
| GPU SMMU base | `0x03DA0000` / `0x10000` | `DT:11778` | `_CRS` → `qcsmmu8250.sys` | ❌ `MMU1` (`QCOM2509`, `_UID 1`) есть, но `_STA = 0` (`DSDT:14753-14766`); окно `0x3DA0000/0x20000` (`DSDT:14773-14774`) | 3 |
| SMMU TCU | `0x03DC2000` / `0x20` | `DT:11778` | `qcsmmu` | ❌ не входит в окно `MMU1` (окно кончается на `0x03DC0000`) | 3 |
| TBU0 | `0x03DC5000` / `0x1000`, status `0x03DC2200`/`0x8` | `DT:11799` | `qcsmmu` | ❌ вне окна `MMU1` | 3 |
| TBU1 | `0x03DC9000` / `0x1000`, status `0x03DC2208`/`0x8` | `DT:11807` | `qcsmmu` | ❌ вне окна `MMU1` | 3 |

### 2.2. Прерывания (DT SPI → Windows GSIV = SPI + 32)

| Ресурс | SPI / GSIV | DT:строка | Кто даёт | Статус в проекте | Снять |
|---|---|---|---|---|---|
| GPU 3D | 300 / 332 (`0x12C`/`0x14C`) | `DT:38260` | ACPI `_CRS` | ⚠️ GSIV `0x14C` есть (`DSDT:14881-14884`), узел `QCOM2536` | — |
| GMU HFI | 304 / 336 (`0x130`/`0x150`) | `DT:38862` | ACPI `_CRS` | ❌ в `GPU0._CRS` нет | — |
| GMU general | 305 / 337 (`0x131`/`0x151`) | `DT:38862` | ACPI `_CRS` | ❌ в `GPU0._CRS` нет | — |
| SMMU global 0/1 | 672,673 / 704,705 | `DT:11792` | ACPI `_CRS` | ❌ в `MMU1._CRS` нет (`DSDT:14776-14807` только `0x2C6..0x2CD`) | — |
| SMMU context 0..7 | 678..685 / 710..717 | `DT:11792` | ACPI `_CRS` | ⚠️ `0x2C6..0x2CD` есть, но `MMU1._STA=0` | — |

### 2.3. Питание, клоки, RPMh, шина

| Ресурс | Адрес/уровень | DT:строка | Кто даёт в Windows | Статус в проекте | Снять |
|---|---|---|---|---|---|
| GPU CX GDSC | `0x03D9106C`; hw-ctrl `0x03D91540` | `DT:3982-3999` | PEP (`qcpep8250.sys`) + RPMh `cx.lvl` | ❌ `PEP0._HID = QCOM2517` (`DSDT:1152`), а `qcpep` ставится на `QCOM2519` (`qcpep.wd8250.inf:33`) | 2a |
| GPU GX GDSC | `0x03D9100C`; domain `0x03D91508`; sw-reset `0x03D91008` | `DT:4002-4025` | По ядру GX поднимает GMU (OOB), не AP | ⚠️ AP напрямую не включает; блокируется нерабочим GMU | 2/5 |
| `gfx.lvl` | `pm8150a_s1_level` | `DT:6337-6348` | RPMh ARC / PEP | ⚠️ CMD-DB регион зарезервирован, привязка PEP не подтверждена | — |
| `cx.lvl` | `pm8150_s3_level` | `DT:5927-5942` | RPMh ARC / PEP | ⚠️ то же | — |
| `mx.lvl` | `pm8150a_s3_level` | `DT:5894-5905` | RPMh ARC / PEP | ⚠️ то же | — |
| `xo.lvl`, `vrm.soc` | CMD-DB | `K\...\adreno_a6xx_gmu.c:122-125` | RPMh | ⚠️ | — |
| GMU clock | `GPU_CC_CX_GMU_CLK`, 200 МГц | `DT:38871-38872`; `kgsl_gmu.h:12` | PEP/GPUCC | ⚠️ зависит от PEP | 2a/2/4 |
| AHB/CXO/AXI/MEMNOC | `gpucc 0/9`, `gcc 22/38` | `DT:38274-38275`, `DT:38871-38872` | PEP/GCC | ⚠️ | — |
| SMMU clocks | `gcc 38/39`, `gpucc 0` | `DT:11790-11791` | PEP/GCC | ⚠️ | 3 |
| Interconnect `grp3d`/`cnoc` | 12 уровней DDR, 2 уровня CNOC | `DT:38289-38303`, `DT:38864-38867` | PEP/RPMh/ICB | ⚠️ таблицы в ACPI не описаны | — |
| CMD-DB | `0x80860000` / `0x20000` | `DT:39945-39950` | UEFI reserved → RPMh | ✅ зарезервирован (`MemoryMapLib.c:10`) | — |

### 2.4. SMMU, прошивки, память

| Ресурс | Значение | Источник | Кто в Windows | Статус | Снять |
|---|---|---|---|---|---|
| SMMU CB0/2/4/5 | SID `0x401`/`0x400`/`0x400`/`0x400` | `DT:38839-38854`, `DT:38877-38889` | `qcsmmu` / QCDX | ⚠️ SMMU выключен | 3 |
| `a650_gmu.bin` | GMU FW | `adreno-gpulist.h:1217`, `:1246` | QCDX | ⚠️ в Windows-пакете только `qcdxkmsuc8250.mbn` (`qcdx8250.inf:68,481`); `.bin` есть в Android-дампе | — |
| `a650_sqe.fw` | CP SQE FW | `adreno-gpulist.h:1216`, `:1245` | QCDX | ⚠️ то же | — |
| `a650_zap` | ZAP, PAS ID `0x0D` | `DT:38212-38217`; `adreno-gpulist.h:1218`, `:1247` | TrustZone/PIL + `qcdxkmsuc8250.mbn` | ⚠️ | — |
| GMU TCM/HFI/log | ITCM/DTCM 16K+16K, HFI ~16K, log 4K | `kgsl_gmu.c:52-60`; `kgsl_hfi.h:8-22`; `kgsl_gmu.h:77` | QCDX + GPU SMMU | ❌ требует рабочего SMMU | — |
| `pil_gpu_region` | `0x8681A000` / `0x2000` | `DT:39999-40004` | UEFI reserved → PIL/TZ | ✅ покрыт `PIL Reserved` (`MemoryMapLib.c:15`) | — |
| Speed-bin fuse | QFPROM `0x419B`, биты 5..7 | `DT:8305-8307`; `adreno.c:1334-1363` | QCDX/QFPROM (ГИПОТЕЗА) | ❓ значение неизвестно | 1 |
| UBWC/GMEM | UBWC 4.0, bank 16, min-access-length 32, GMEM 1152K | `DT:38266-38268`; `adreno-gpulist.h:1238` | QCDX registry | ⚠️ по INF/registry, не проверялось | — |
| chipid | `0x6050002` | `DT:38263` | QCDX | ✅ | — |

### 2.5. Привязки Windows и блокеры (статически)

| Что | Факт | Последствие |
|---|---|---|
| GPU0 HID | `GPU0._HID = "QCOM2536"` (`DSDT:14832`); QCDX ставится на `ACPI\VEN_QCOM&DEV_253A` (`qcdx8250.inf:158`); `QCOM2536` забирает камера JPEG (`qccamjpege8250.inf:48`) | ❌ QCDX не привяжется к GPU0 |
| PEP HID | `PEP0._HID = "QCOM2517"` (`DSDT:1152`); `qcpep` ставится на `ACPI\QCOM2519` (`qcpep.wd8250.inf:33`) | ❌ PEP-путь питания/клоков не стартует |
| SMMU | `MMU1._STA = 0` (`DSDT:14763-14766`), окно не покрывает TCU | ❌ SMMU выключен |
| SMMU IRQ | global 672/673 отсутствуют; context 678..685 есть, но `_STA=0` | ❌ нет полного IRQ-набора |
| SMMU props | `SMMUID`/`SMMUINTERFACEID`/`SMMUCount`/`SHAREDSMMU` в DSDT отсутствуют | ❌ QCDX не свяжет SMMU (ГИПОТЕЗА по контракту QCDX) |
| `_DSD` имена | `GFX_REGS`, `GFX_REG_CONT`, `GPU_PDC_*`, `GPU_CC`, `GPU_RSCC`, `GPU_RPMH_CPRF` есть (`DSDT:14953-15004`), но на `QCOM2536` | ⚠️ имена есть, владелец не тот |
| UEFI GPU map | `GPU_GMU_CX_BLK = 0x02C7D000`, `GPU_CC = 0x02C90000` (`MemoryMapLib.c:35-36`) — адреса SM8150 | ❌ прошивка не помечает kona-окна как device memory |

### 2.6. Что остаётся неизвестным и снимается только чтением

1. Какой speed-bin у конкретного экземпляра (0/1/2/3/4) — check 1.
2. Включён ли CX GDSC и в каком состоянии GX GDSC на «чистом» старте — check 2.
3. Живы ли SMMU gfx (sCR0/ID/TCU/TBU) при `_STA=0` и нерабочем PEP — check 3.
4. В каком состоянии GMU: reset, FW init, HFI, RSCC — check 4.
5. Доступно ли GPU-ядро (GX) и в каком оно режиме (secure/GBIF/SQE) — check 5.

---

## 3. Безопасность чтения MMIO: что можно читать при выключенном домене

Чтение MMIO обесточенного домена — не безобидная операция: транзакция может не получить
ответ, привести к SError, зависанию NoC или сбросу. Поэтому у каждой проверки есть **gate**:
сначала читаем always-on/малорисковый блок, проверяем бит питания, и только потом идём глубже.

| Адреса | Блок | Питание/тактирование | Безопасно при выключенном домене? | Gate |
|---|---|---|---|---|
| `0x00784198` | QFPROM | всегда-включённый TCSR/QFPROM; в DT нет supply (`DT:8291-8296`) | **Да** (ФАКТ по DT: вне GPU-доменов; ГИПОТЕЗА по always-on) | нет |
| `0x03D9106C`, `0x03D91540`, `0x03D9100C`, `0x03D91508`, `0x03D91098` | GPUCC/GDSC | GPUCC питается от CX-рейла `vdd_cx` (`DT:3729`), а не от выхода CX GDSC; GDSC-статусы читаются драйвером при поллинге. **ГИПОТЕЗА:** GPUCC читается без включённых `gcc_gpu_cfg_ahb_clk` при выключенном CX — в Linux этот клок `CLK_IS_CRITICAL` (`gcc-kona.c:1984-1994`), но что с ним делает Windows, неизвестно | **Да** (ГИПОТЕЗА; это всегда-включённая часть GPUCC) | нет, но это первый шаг: 02a читает только `0x03D9106C` |
| `0x03DA0000`, `0x03DA0020..2C`, `0x03DC2000`, `0x03DC2200`, `0x03DC2208` | GPU SMMU | `vdd-supply = gpu_cx_gdsc` (`DT:11789`) + GCC-клоки (`DT:11790-11791`) | **Нет** | CX GDSCR bit31 = 1 |
| `0x03D7E000`, `0x03D7E070`, `0x03D7E600`, `0x03D74FDC` | GMU CSR/TCM | `vddcx = gpu_cx_gdsc` (`DT:38869`) + GMU-клоки (`DT:38871-38872`) | **Нет** | CX bit31 = 1 **и** GMU-клок включён: `0x03D91098` bit0 (ENABLE) = 1 **и** bit31 (CLK_OFF) = 0 |
| `0x03DE0010`, `0x03DE0404` | RSCC | RSC/LPS в CX-домене; драйвер трогает после включения CX | **Нет** (консервативно; возможно always-on — ГИПОТЕЗА) | CX bit31 = 1 |
| `0x03D00840`, `0x03D3D000`, `0x03D0F114`, `0x03D02020`, `0x03D020C0` | GPU core (GX) | `vdd = gpu_gx_gdsc` (`DT:38281`), GX-клоки | **Нет** | GX GDSCR bit31 = 1 **и** `GX_DOMAIN_MISC` bit0 = 0 |
| `0x0B294500`, `0x0B294520` | PDC | AOSS/PDC, вне GX | Вероятно да, но в пять проверок не входит | — |

**Правила:**

1. Если gate не выполнен — **не читать** блок. Зафиксировать «gate failed» и закончить.
2. `0xFFFFFFFF` для GPU-регистров — это «нет ответа», а не значение. Для QFPROM
   `0xFFFFFFFF` может быть стёртым/непрошитым состоянием — трактовать отдельно.
3. Не читать «наугад» соседние адреса: только из `checks\*.txt`.
4. Если kd завис/оторвался на конкретном адресе — записать последний выведенный адрес,
   перезагрузиться обычным способом и больше этот адрес не трогать до разбора.

**Про check 2 и автоматизацию gate.** `0x03D9106C` читается первым и **отдельным** файлом
`checks\02a-gdsc-first.txt`; остальные регистры GPUCC (`0x03D91540`, `0x03D9100C`,
`0x03D91508`, `0x03D91098`) — только в `checks\02-gpucc-gdsc.txt` после зелёного gate.
Автоматический `.if` по выводу `!dd` невозможен: `!dd` — расширение kd, его результат не
попадает в псевдорегистр, а `r $t0 = dwo(...)`/`dd` читают виртуальную память, не физическую.
Поэтому gate реализован как отдельный первый запуск, STOP-заголовок в файлах 02/03/04/05 и
пошаговая инструкция оператору.

---

## 4. Порядок включения GMU по ядру (Xiaomi KGSL, A650)

Ниже — последовательность `gmu_start()` → `a6xx_gmu_fw_start()` → `a6xx_start()`, как она
реализована в ядре. Колонка «Тип по K» — статус шага в коде ядра; колонка «Кто в Windows» —
отдельная гипотеза о том, кто выполняет шаг в Windows-стеке.

| # | Шаг | Тип по K | Доказательство | Кто в Windows |
|---:|---|---|---|---|
| 1 | Probe: map `kgsl_gmu_reg`/PDC, взять `vddcx`/`vdd`, клоки, IRQ HFI/GMU, TCM/HFI/log, построить RPMh-таблицы, ACD | **ФАКТ** | `kgsl_gmu.c:1291-1364`, `:878-907`, `:52-60` | QCDX (ГИПОТЕЗА) |
| 2 | AOP-сообщение о состоянии ACD | **ФАКТ** | `kgsl_gmu.c:1604`, `:1099-1117` | QCDX + AOP (ГИПОТЕЗА) |
| 3 | Включить CX GDSC | **ФАКТ** | `kgsl_gmu.c:1465-1478`, `:1609` | PEP (`qcpep8250.sys`) (ГИПОТЕЗА) |
| 4 | Выставить GMU-клок 200 МГц и включить все GMU-клоки (gmu, cxo, axi, memnoc, ahb, apb) | **ФАКТ** | `kgsl_gmu.c:1417-1445`; `kgsl_gmu.h:12` | PEP/GPUCC (ГИПОТЕЗА) |
| 5 | Разрешить IRQ HFI/GMU | **ФАКТ** | `kgsl_gmu.c:1609-1611` | ACPI/QCDX (ГИПОТЕЗА) |
| 6 | Минимальный DDR BW для старта GMU | **ФАКТ** | `kgsl_gmu.c:1613-1618` | PEP/ICB (ГИПОТЕЗА) |
| 7 | FAL10 veto: `A6XX_GPU_GMU_CX_GMU_CX_FAL_INTF = 1` | **ФАКТ** | `adreno_a6xx_gmu.c:1055-1057`; `adreno-gpulist.h:1223` | QCDX (ГИПОТЕЗА) |
| 8 | TCM retention: `A6XX_GMU_GENERAL_7 = 1` | **ФАКТ** | `adreno_a6xx_gmu.c:1060-1062` | QCDX (ГИПОТЕЗА) |
| 9 | RSC ucode: `RSC_STATUS0` bit24, PDC slave, seq start `0x4520`, 5 слов | **ФАКТ** | `adreno_a6xx_gmu.c:70-112` | QCDX (ГИПОТЕЗА) |
| 10 | PDC: для A650 `pdc_in_aop=true` — SEQ не пишется; в CFG только `SEQ_START=0`, `ENABLE=0x80000001` | **ФАКТ** | `adreno_a6xx_gmu.c:186-188`, `:273-276`; `adreno-gpulist.h:1224` | AOP + QCDX (ГИПОТЕЗА) |
| 11 | Загрузить `a650_gmu.bin` в ITCM/DTCM/GMU-cache | **ФАКТ** | `adreno_a6xx_gmu.c:540-591`; адреса TCM `a6xx_reg.h:990-991` | QCDX (ГИПОТЕЗА) |
| 12 | Перед стартом: `FW_INIT_RESULT=0`, `BOOT_CONFIG=TCM_BOOT`, HFI QTBL, AHB fence, `CM3_CFG=0x4052`, chipid, log | **ФАКТ** | `adreno_a6xx_gmu.c:1092-1129` | QCDX (ГИПОТЕЗА) |
| 13 | Power config: SYS_BUS/ICACHE/DCACHE=1, PWR_COL, RPMH enable | **ФАКТ** | `adreno_a6xx_gmu.c:311-357` | QCDX (ГИПОТЕЗА) |
| 14 | Снять CM3 с reset (`CM3_SYSRESET=0`) и ждать `FW_INIT_RESULT & 0x1FF == 0x100` (100 мс) | **ФАКТ** | `adreno_a6xx_gmu.c:363-405` | GMU FW (ФАКТ для Linux; ГИПОТЕЗА для Windows) |
| 15 | SPTPRAC on: `GX_SPTPRAC_POWER_CONTROL=0x00778000`, ждать bit3 | **ФАКТ** | `adreno_a6xx_gmu.c:766-788` | GMU FW (ФАКТ для Linux; ГИПОТЕЗА для Windows) |
| 16 | HFI init: `HFI_CTRL_INIT=1`, ждать `HFI_CTRL_STATUS` bit0 | **ФАКТ** | `adreno_a6xx_gmu.c:414-430` | QCDX/GMU FW (ГИПОТЕЗА) |
| 17 | HFI-таблицы: PERF_TBL, BW_VOTE_TBL, feature ctrl, CORE_FW_START | **ФАКТ** | `kgsl_hfi.c:483-515`, `:695-775` | QCDX (ГИПОТЕЗА) |
| 18 | OOB-запрос на GX (`HOST2GMU_INTR_SET` bit30), ACK `GMU2HOST_INTR_INFO` bit31 | **ФАКТ** | `adreno.c:2069-2076`; `adreno_a6xx_gmu.c:598-635`; `:872-887` | QCDX → GMU FW (ГИПОТЕЗА для Windows) |
| 19 | AP только просит OOB; GX GDSC/рейл, по комментарию ядра, поднимает **GMU** | **ГИПОТЕЗА** (в ядре названо assumption) | `adreno_a6xx_gmu.c:1256-1259`; `:872-887` | GMU FW (ГИПОТЕЗА; ФАКТ только то, что AP в boot-пути GX не включает) |
| 20 | SMMU start (до OOB) | **ФАКТ** | `adreno.c:2063-2070` | QCDX/qcsmmu (ГИПОТЕЗА) |
| 21 | Ядро GPU: VBIF/UCHE/ROQ/UBWC, CP ring, SQE base, `CP_SQE_CNTL=1`, CP init, ZAP, unsecure | **ФАКТ** | `adreno_a6xx.c:413-628`, `:860-911`; `adreno.c:1950-1972` | QCDX + TrustZone (ГИПОТЕЗА) |

**Ключевой вывод:** AP в Linux не включает GX GDSC и не пишет `GX_DOMAIN_MISC` (ФАКТ по
boot-пути); по комментарию ядра GX поднимает GMU после OOB (ГИПОТЕЗА). Значит, на «чистом»
старте без рабочего GMU домен GX, скорее всего, выключен, и check 5 (GPU core) будет
**пропущен по gate** — это нормальный результат, а не ошибка.

---

## 5. Пять проверок: цель, адреса, ожидание, критерий

Порядок — от минимального риска к максимальному. Подробные команды — в `checks\01..05*.txt`,
порядок запуска и трактовка — в `README.md`. Check 2 разделён на два отдельных запуска:
`checks\02a-gdsc-first.txt` (только `0x03D9106C`) и `checks\02-gpucc-gdsc.txt` (остальные
регистры GPUCC).

### Check 1 — QFPROM speed-bin (риск: минимальный)

* **Цель:** определить вариант кристалла (SM8250 vs SM8250-AC/870) по fuse.
* **Адрес:** `0x00784198` (выровненное 32-бит слово, покрывает байт `0x0078419B`).
* **Ожидание:** `bin = ((value >> 24) >> 5) & 7`. `0` → SM8250, max 587 МГц
  (`DT:38366`, `DT:38372`); `1` → SM8250-AC/870, max 670 МГц (`DT:38454`, `DT:38460`).
* **Критерий:** значение стабильно, bin ∈ {0,1,2,3,4}; для 0/1 сверить с таблицей DT.
  `0xFFFFFFFF` для QFPROM — стёртый/непрошитый fuse, а не «шина умерла».

### Check 2 — GPUCC / CX-GX GDSC (риск: низкий), файлы 02a + 02

* **Цель:** понять, включён ли CX, поднят ли GX и снят ли GMEM clamp; это gate для 3–5.
* **02a (первый и отдельный запуск):** только `0x03D9106C` (CX GDSCR). Если значение
  `0xFFFFFFFF` или bit31 ≠ 1 — STOP, 02/03/04/05 не запускать.
* **02 (после зелёного 02a):** `0x03D91540` (CX hw-ctrl status), `0x03D9100C` (GX GDSCR),
  `0x03D91508` (GX domain misc), `0x03D91098` (CX GMU CBCR). `0x03D9106C` здесь уже не читается.
* **Ожидание:** CX: bit31=1 (PWR_ON), bit0=0 (нет SW_COLLAPSE); GX: bit31=1 если поднят,
  иначе 0; `GX_DOMAIN_MISC` bit0=1 = GMEM clamp (GX выключен), 0 = released;
  CBCR: bit0 = ENABLE (1 = клок включён), bit31 = CLK_OFF (1 = клок выключен); правильный
  зелёный gate — bit0 == 1 **и** bit31 == 0 (`gpucc-kona.c:173,177`; `clk-branch.c:47,58-67`).
* **Критерий:** если CX bit31 ≠ 1 — **STOP**, checks 3–5 не запускать. Если GX bit31=0
  или clamp bit0=1 — check 5 не запускать. Для check 4 дополнительно CBCR bit0=1 и bit31=0.
  `0xFFFFFFFF` = нет ответа GPUCC.

### Check 3 — GPU SMMU gfx: sCR0/ID/TCU/TBU (риск: средний)

* **Цель:** проверить, что SMMU gfx запитан/тактируется и отдаёт валидную сигнатуру, даже
  если `MMU1._STA=0`.
* **Адреса:** `0x03DA0000` (sCR0), `0x03DA0020 L4` (ID0..ID3), `0x03DC2000` (TCU probe),
  `0x03DC2200 L2` (TBU0 status), `0x03DC2208 L2` (TBU1 status).
* **Ожидание:** sCR0 bit0 (`CLIENTPD`) 1 = трансляции выключены, 0 = включены; ID0 ≠ 0 и
  ≠ `0xFFFFFFFF`, биты 29 (`S2TS`) и 27 (`SMS`) для stage-2 (ГИПОТЕЗА).
  Точная семантика TBU status не доказана (**ГИПОТЕЗА**): `arm-smmu.c:6014-6016` поллит
  `val == 0x1` перед ECATS-lock и пишет «ECATS hw busy!» только по таймауту; это не
  доказывает, что 1 = idle/ready — 1 может означать «ECATS busy»/иное состояние.
* **Критерий:** gate CX=1. Если все чтения `0xFFFFFFFF` — SMMU без питания/клока, STOP.
  Если ID стабильны — SMMU-блок отвечает; TBU=1 не считать доказательством «SMMU жив».

### Check 4 — GMU / RSCC (риск: выше среднего)

* **Цель:** зафиксировать, трогал ли кто-то GMU до Windows, и в каком состоянии RSC.
* **Адреса:** `0x03DE0010` (RSC_STATUS0_DRV0), `0x03DE0404` (RSCC_SEQ_BUSY_DRV0),
  `0x03D7E000` (CM3_SYSRESET), `0x03D7E070` (CM3_FW_INIT_RESULT),
  `0x03D7E600` (HFI_CTRL_STATUS); опционально breadcrumb `0x03D74FDC`.
* **Ожидание:** SYSRESET 1 = в reset, 0 = отпущен; FW_INIT_RESULT 0 до старта,
  `(val & 0x1FF) == 0x100` после успешного boot; HFI bit0=1 = HFI готов;
  RSC_STATUS0 bit24=1 после RSC ucode (SDE clock gating off), bit16=1 после power-off;
  SEQ_BUSY=0 = idle.
* **Критерий:** gate CX=1 и GMU-клок включён (`0x03D91098` bit0=1 **и** bit31=0).
  `SYSRESET=1 & FW_INIT=0` — холодный baseline;
  `SYSRESET=0 & FW_INIT=0` — завис, читать breadcrumb; `FW_INIT&0x1FF=0x100` — FW уже
  загружен, проверить HFI bit0. `0xFFFFFFFF` — нет доступа, STOP.

### Check 5 — GPU core / GX (риск: максимальный)

* **Цель:** снять состояние GPU-ядра: RBBM, secure mode, GBIF halt, CP SQE.
* **Адреса:** `0x03D00840` (RBBM_STATUS), `0x03D3D000` (RBBM_SECVID_TRUST_CNTL),
  `0x03D0F114` (GBIF_HALT), `0x03D02020` (CP_SQE_CNTL), `0x03D020C0 L2`
  (CP_SQE_INSTR_BASE_LO/HI).
* **Ожидание:** RBBM_STATUS ≠ `0xFFFFFFFF`; SECVID_TRUST_CNTL ненулевой/1 = secure
  (драйвер пишет 0 для unsecure, `adreno.c:1965-1970`); GBIF_HALT 0 = released;
  CP_SQE_CNTL 0 = SQE halt, 1 = запущен (`adreno_a6xx.c:894-895`); SQE base 0 до KMD.
* **Критерий:** gate GX bit31=1 **и** clamp bit0=0. Если gate не выполнен — **не читать**.
  Любое `0xFFFFFFFF` — нет доступа, STOP. Иначе — baseline для сравнения с состоянием
  после попытки запуска QCDX.

---

## 6. Порядок выполнения и stop-rules

1. Одна проверка на загрузку. Начать с 01, затем 02a, 02, 03, 04, 05. 02a и 02 — два
   отдельных запуска (02a читает только `0x03D9106C`; 02 — остальные регистры GPUCC).
2. Перед каждой — экран включён, сон выключен, нет 3D-приложений/видео.
3. После 02a прочитать gate вручную: если CX off или `0xFFFFFFFF` — остановиться, 02 и 03–5
   не запускать. После 02 проверить GX/clamp (для 5) и CBCR (для 4).
4. Если check 3/4/5 упёрся в gate — это результат, а не повод «поднять питание» из kd.
5. Любой зависший `!dd /uc` — последний адрес в лог, обычная перезагрузка, разбор.
6. Никаких записей. Пакет не лечит GPU; он только снимает исходное состояние.
7. Если kd не принимает `!dd /uc` — не править скрипт на ходу: остановиться, записать
   ошибку и сообщить.
