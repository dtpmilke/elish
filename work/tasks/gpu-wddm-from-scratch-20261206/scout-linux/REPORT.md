# Upstream Linux master: A640/A650/A660/A690

Проверено: 2026-12-06. Источник — `torvalds/linux`, ветка `master`; номера строк ниже относятся к текущему raw-файлу на момент проверки.

## Короткий вывод для SM8250

В upstream DTS для SM8250 GPU объявлен как `qcom,adreno-650.2` (`sm8250.dtsi:2934-2936`). `adreno_device.c` разбирает `qcom,adreno-XYZ.W` в chip-id: для `650.2` получается `0x06050002` (`adreno_device.c:147-165`). `adreno_info()` затем сравнивает chip-id с элементами `ADRENO_CHIP_IDS()` точным равенством (`adreno_device.c:49-61`, `adreno_gpu.h:134`). Поэтому для SM8250 нужен именно профиль A650 с chip-id `0x06050002`, а не ближайший профиль A640/A660/A690.

Профиль SM8250/A650:

| Поле | Точное значение |
|---|---|
| chip-id / revn | `0x06050002` / `650` |
| register family | `ADRENO_6XX_GEN3` — в enum это `a650 family` |
| HWCG | `a650_hwcg` |
| CP protection | `a650_protect` |
| GBIF | `a640_gbif` |
| GMU CGC mode | `0x00020202` |
| quirks | `ADRENO_QUIRK_HAS_CACHED_COHERENT \\| ADRENO_QUIRK_HAS_HW_APRIV` |
| SQE | `a650_sqe.fw` |
| GMU | `a650_gmu.bin` |
| zap shader | `a650_zap.mdt` |

Источник полей: `a6xx_catalog.c:1052-1071`.

## Четыре точных профиля

| GPU | chip-id / family | HWCG | CP_PROTECT | GBIF | GMU CGC | firmware basenames |
|---|---|---|---|---|---|---|
| A640 | `0x06040001`, `ADRENO_6XX_GEN2` (`a640 family`) | `a640_hwcg` | `a630_protect` | нет отдельного `.gbif_cx` в записи | `0x00020202` | `a630_sqe.fw`, `a640_gmu.bin`, `a640_zap.mdt` |
| A650 | `0x06050002`, `ADRENO_6XX_GEN3` (`a650 family`) | `a650_hwcg` | `a650_protect` | `a640_gbif` | `0x00020202` | `a650_sqe.fw`, `a650_gmu.bin`, `a650_zap.mdt` |
| A660 | `0x06060001`, `ADRENO_6XX_GEN4` (`a660 family`) | `a660_hwcg` | `a660_protect` | `a640_gbif` | `0x00020000` | `a660_sqe.fw`, `a660_gmu.bin`, `a660_zap.mdt` |
| A690 | `0x06090000`, `ADRENO_6XX_GEN4` (`a660 family`; отдельного enum family для A690 нет) | `a690_hwcg` | `a690_protect` | `a640_gbif` | `0x00020200` | `a660_sqe.fw`, `a660_gmu.bin`, `a690_zap.mdt` |

Точные записи catalog: A640/A650 — `a6xx_catalog.c:1028-1071`; A660 — `:1079-1098`; A690 — `:1171-1188`. Семантика `a6xx_info`: `hwcg` — последовательность HW clock-gating registers, `protect` — настройки CP_PROTECT, `gbif_cx` — GBIF-регистры (`a6xx_gpu.h:53-72`). Названия семейств определены в `adreno_gpu.h:41-56`.

## HWCG: реальные различия регистров

`a6xx_set_hwcg()` пишет выбранный массив `info->a6xx->hwcg[]` и затем `REG_A6XX_RBBM_CLOCK_CNTL`; для A640/A650/A660/A690 ветка `clock_cntl_on` попадает в общий `0x8aa8aa82` (`a6xx_gpu.c:641-721`). Различия самих массивов:

- `a640_hwcg` (`a6xx_catalog.c:293-344`) и `a650_hwcg` (`:346-397`) почти одинаковы. В A640 `RBBM_CLOCK_CNTL_RAC = 0x05222022`, а в A650 `0x25222022`; `RBBM_CLOCK_HYST_TEX_FCHE` равен `0x00000000` у A640 против `0x00000777` у A650.
- `a660_hwcg` (`:399-450`) меняет `RBBM_CLOCK_CNTL_TP0` на `0x22222222` (у A640/A650 `0x02222222`) и возвращает `RBBM_CLOCK_HYST_TEX_FCHE` к `0x00000000`. RAC остаётся `0x25222022`.
- `a690_hwcg` (`:452-504`) в основном повторяет A660, но дополнительно содержит явную запись `RBBM_CLOCK_CNTL = 0x8AA8AA82` (`:490-497`).
- Для целевого A650 нельзя переносить HWCG-массив A660/A690: помимо разных `TP0`, у него отдельны `TEX_FCHE` и профильный `gmu_cgc_mode`.

## CP_PROTECT / protected-register differences

Драйвер включает protection и записывает выбранную таблицу `CP_PROTECT` через `a6xx_set_cp_protect()` (`a6xx_gpu.c:723-746`): пропускаются нулевые entries, последняя запись получает infinite span.

- **A640:** использует общий `a630_protect`, 32-entry table (`a6xx_catalog.c:506-541`). Последний infinite span начинается с `0x11c00`; это существенно более старая protected map.
- **A650:** использует отдельный `a650_protect`, 48-entry table (`:543-584`). По сравнению с A640 добавлены/изменены диапазоны `0x08e80/0x027f`, `0x09e60/0x0011`, `0x0b608/0x0007`, `0x18400/0x1fff`, `0x1a800/0x1fff`, `0x1f400/0x0443`, read-only `0x1f844/0x007b`, `0x1f887/0x001b`; infinite span начинается с `0x1f8c0` (`:564-582`).
- **A660:** использует `a660_protect`, 48-entry table (`:586-630`). В отличие от A650, `0x0ae50` сокращён до `0x012f`, `0x0be20` до `0x015f`, добавлен `0x0d000/0x05ff`, `0x0b608` имеет длину `0x0006`, верхний диапазон — `0x1a400/0x1fff`, и добавлен `0x1f860/0x0000` (`:614-628`).
- **A690:** использует самостоятельный `a690_protect`, тоже 48 entries (`:632-670`). В нём нет A650/A660-блоков `0x18400`, `0x1a400/0x1a800`, `0x1f400` и `0x1f8xx`; карта заканчивается обычными диапазонами до `0x0f000`, а infinite span начинается с `0x11c00` (`:650-668`). Также явно отличаются короткие начала диапазонов (`0x00501/0x00001`, `0x008e08/0x00007`) и длины `0x0ae50/0x0012f`, `0x0be20/0x0015f`.

То есть «A6xx protected registers» не являются одной общей таблицей: A640 = `a630_protect`, A650 = `a650_protect`, A660 = `a660_protect`, A690 = `a690_protect`.

## Реальные firmware names и путь загрузки

В `a6xx_catalog.c` имена выше указаны как basenames в `.fw[]` и `.zapfw`. `adreno_load_fw()` перебирает `.fw[]` и вызывает `adreno_request_fw()` (`adreno_gpu.c:618-643`). Для обычного upstream/linux-firmware сначала запрашивается `qcom/<basename>`, затем legacy `<basename>`, затем helper (`adreno_gpu.c:537-615`). Поэтому стандартный новый путь выглядит так:

| GPU | стандартные `linux-firmware` имена под `/lib/firmware/` |
|---|---|
| A640 | `qcom/a630_sqe.fw`, `qcom/a640_gmu.bin`, `qcom/a640_zap.mdt` |
| A650 / SM8250 | `qcom/a650_sqe.fw`, `qcom/a650_gmu.bin`, `qcom/a650_zap.mdt` |
| A660 | `qcom/a660_sqe.fw`, `qcom/a660_gmu.bin`, `qcom/a660_zap.mdt` |
| A690 | `qcom/a660_sqe.fw`, `qcom/a660_gmu.bin`, `qcom/a690_zap.mdt` |

`zapfw` — отдельный zap shader, не второй вариант GMU. Для A690 это особенно важно: его SQE/GMU остаются `a660_*`, но zap filename меняется на `a690_zap.mdt`.

## Точные upstream-ссылки

- [a6xx_catalog.c — profiles, HWCG arrays, CP_PROTECT tables](https://github.com/torvalds/linux/blob/master/drivers/gpu/drm/msm/adreno/a6xx_catalog.c#L293-L670)
- [a6xx_catalog.c — A640/A650/A660/A690 profile entries](https://github.com/torvalds/linux/blob/master/drivers/gpu/drm/msm/adreno/a6xx_catalog.c#L1028-L1188)
- [a6xx_gpu.c — HWCG and CP_PROTECT programming](https://github.com/torvalds/linux/blob/master/drivers/gpu/drm/msm/adreno/a6xx_gpu.c#L641-L746)
- [adreno_gpu.c — firmware lookup and loading](https://github.com/torvalds/linux/blob/master/drivers/gpu/drm/msm/adreno/adreno_gpu.c#L537-L643)
- [adreno_device.c — DT compatible to chip-id and exact catalog match](https://github.com/torvalds/linux/blob/master/drivers/gpu/drm/msm/adreno/adreno_device.c#L49-L61)
- [adreno_device.c — `qcom,adreno-XYZ.W` parser](https://github.com/torvalds/linux/blob/master/drivers/gpu/drm/msm/adreno/adreno_device.c#L142-L175)
- [adreno_gpu.h — register-family enum and chip-id helpers](https://github.com/torvalds/linux/blob/master/drivers/gpu/drm/msm/adreno/adreno_gpu.h#L41-L56)
- [sm8250.dtsi — `qcom,adreno-650.2`](https://github.com/torvalds/linux/blob/master/arch/arm64/boot/dts/qcom/sm8250.dtsi#L2934-L2937)

