# GPU Adreno 650 — что делать дальше (после SETUP-PLAN)

Источники (читать перед началом): `data/xe/elish-gpu/PLAN.md` (раздел «Состояние и следующие шаги» в конце),
`data/xe/elish-gpu/STEP0_REPORT.md` (артефакты, sha1, этапы qcpep a–d, варианты qcdxkm v2a/v2b/v2c, порядок проверки 8.5,
откат 8.6), `docs/memory/project-elish-mu-silicium.md` п.27–28.

## Где остановились (02.11, вечер)

- На планшете: образ **v8d-adsp-ipcc** + qcpep **этап c** (sha1 6e43e5fa), оригинал qcpep —
  `C:\elish\gpu\backup\...\qcpep8250.sys.orig` (96d1242c). Этапы a/b/c на v8d грузятся, звук и Wi-Fi работают.
- Шаг 3 (образ **v8g-gpuoff** + этап c) → **BSOD 0x14E ('qpe0', 0x1E)**: PEP разбирает пакет компонента `\_SB.GPU0.C0`
  из нового DSDT (хотя `_HID` спрятан в QCOX253A) и включает `disp_cc_mdss_mdp_clk`, опрос CBCR не проходит.
  Стек: qcpep +0x857a0 ← +0x107944 ← +0x107bbc ← +0x102ae4 ← +0x103454 ← +0x9378c ← … ← +0x568b8.

## Шаг 0. Бэкап раздела win (обязательно до любых шагов GPU)

Из Android (root через `echo "…" | su`): найти раздел (`ls -l /dev/block/by-name/ | grep -i win`, ожидается LU0 p36 = sda36),
снять образ на ПК (`adb -s ELISH_SERIAL exec-out` + dd, сжатие gzip на лету), проверить размер/sha1. Места на ПК должно хватить —
спросить пользователя, куда класть. Разделы ничего не записывать.

## Шаг 1. Разобрать 0x14E на `disp_cc_mdss_mdp_clk` (офлайн, планшет не нужен)

Проверить в модели (`tools/pepmodel.py`, `tools/pep_boot_check.py`, `pep/stages/sm8250_fix_gpu_c.json`) и сверить
с Linux `drivers/clk/qcom/dispcc-sm8250.c` и `elish-gpu/ANDROID_LIVE.md`:
- не обнулил ли генератор CBCR `disp_cc_mdss_mdp_clk`; его RCG; `disp_cc_pll0`;
- включается ли `MDSS_GDSC` раньше такта;
- адрес CBCR — от SM8150 или SM8250 (база dispcc 0x0AF00000);
- у PLL disp_cc на 8250 тип **Lucid**, а конфиг qcpep — Trion (8150): PEP не должен программировать PLL (MDP без P-состояний на disp_cc_pll).

## Шаг 2. Исправить двумя независимыми способами (отдельные файлы, одна правка на загрузку)

a. **qcpep**: такт/родители/GDSC для MDP → новый этап (например «c2»), сборка: `patch_qcpep.py` → `patch_qcpep_adsp.py --adsp-only`
   → osslsigncode (WSL2) → `pep_boot_check.py` = OK → подмена `deploy/ds-replace.ps1` (запуск через scriptblock).
b. **DSDT v8g-gpuoff**: чтобы PEP при загрузке вообще не трогал `GPU0.C0` (спрятать компонентный пакет/STNX для GPU0,
   помнить грабли: PEP переворачивает имена STNX, новое имя не должно совпасть с существующим).
   Генератор: `tools/patch_gpu_v8d.py` / `tools/patch_gpu_acpi.py`; пересобрать образ в WSL2 (фаза 2.7 SETUP-PLAN).

Проверка каждого варианта: загрузка под kd, нет 0x14E, звук/Wi-Fi/SSH работают.

## Шаги 3–7 (по STEP0_REPORT 8.5, по одной загрузке на шаг)

3. v8g-gpuoff + исправленный PEP — без BSOD.
4. **qcsmmu8250** (`out/qcsmmu8250.xblfix.signed.sys`) с PEP этапа d — **сначала перенести SMR аудио** (elishaud пишет
   SMR[8]→CB72) на последний свободный SMR, иначе qcsmmu его перетрёт. Проверить Wi-Fi (CB73, SID 0x1c00), UFS, USB, звук.
   Аварийный образ — v8g-nommu.
5. **qciommu8250** (`out/qciommu8250.chipinfo.signed.sys`).
6. Образ **v8g** (GPU0 открыт) + драйвер qcdx8250: `pnputil /add-driver` без /install, QCDX Start=3, в классе Display
   `DisableVideo`/`ForceSeamlessBootTransition=1`/`DisableDCVS=1`, zap под 3 именами (`fw/Subsystems/ZAP`).
   qcdxkm: **v2a** (`57c0afc2`), при отказе GMU по chipid — **v2c** (`9bfd5501`).
   Сторож `deploy/install-watchdog.ps1` / `gpu-watchdog.ps1` (если нет `C:\elish\gpu-ok` за 10 мин — отключить устройство и
   ребут) — **ставить только с согласия пользователя** (задача планировщика). Монитор и сон выключить (`powercfg`).
   Точки kd — `deploy/gpu_bp.kd`, сбор — `deploy/gpu-collect.ps1`.
7. Успех минимум: рабочий стол рисует qcdx в том же режиме + DX12-адаптер в dxdiag.

## Откат (любой шаг)

- Из kd: в `C:\kd\in.txt` одна строка `.reboot`; затем `fastboot boot` v8d-adsp-ipcc.
- qcpep: `ds-replace.ps1` с `.orig` (96d1242c) из `C:\elish\gpu\backup\...`.
- qcdx: Start=4 у QCDX → `pnputil /remove-device` → ребут (BasicDisplay). Старые образы с установленным qcdx небезопасны
  (у GPU0 там адреса 8150) — использовать `elish-v8d-gpuoff`.
- Цикл BSOD: офлайн из Android — `hivefind.py` / `hivepatch.sh` (Start=4 в кусте SYSTEM), без `ntfsfix`!
