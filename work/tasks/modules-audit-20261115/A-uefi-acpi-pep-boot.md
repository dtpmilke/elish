# Аудит группы A: UEFI / ACPI / PEP / сон / CPU / GPIO / загрузка (elish-research, 2026-11-15)
[ф] факт, [г] гипотеза. Агент запускал WSL только для чтения ~/Mu-Silicium (git --no-optional-locks). Один ранний git status в data/xe/elish-windows мог обновить .git/index (коммиты не менялись).

## Главное
1. Живое дерево UEFI — WSL `~/Mu-Silicium`, не C:. Срезы на C: (02–03.11) расходятся (elish.dsc C 64fb371a vs WSL e5e785a2; elish.fdf C e4818fa6 vs WSL f2f9ee6b). Нужна выгрузка.
2. Последний собранный образ `data/xe/elish-gpu/next/img/Mu-elish-dcvs1-pep12c-soid3.img` e3a1ea06999b7d56e35f63cf3601c49d9c717968 = ~/Mu-Silicium/Mu-elish.img (11-12 19:57). «Обычная» база COMMANDS — lpiS3-u1 e95616d9. Разные сборки.
3. data/xe/elish-windows/.git (665 файлов, коммит 014ce65) содержит 315 вендорских uefi/Binaries/** и e-mail автора — не переиспользовать, новый release/.
4. Сон не работает; запуск без kd на GPU-образах не подтверждён (11-12: 0 из 2).
5. Наших правок в Mu_Basecore нет: 9 файлов = Resources/MuPatches/*.patch (применяет build_uefi.py).

## UEFI
Образы:
| образ | sha1 | роль |
|---|---|---|
| next/img/Mu-elish-dcvs1-pep12c-soid3.img | e3a1ea06 | последний; boot-pep12c.sh; COMMANDS:332; DSDT-h0on dd20bc30 + SSDT_pep12c |
| next/img/Mu-elish-dcvs1-resi14.img | 7016174d | **умолчание debug-cycle.sh** (boot-resi14.sh), SOID=0 |
| next/img/Mu-elish-dcvs1-resi14-soid3.img | 18e58857 | откат, boot-soid3.sh |
| next/img/Mu-elish-v8g-zf0-resi14-mem0-ur20-lpiS3-u1.img | e95616d9 | обычная база COMMANDS:26/94, boot-plain-3a.sh |
| next/img/Mu-elish-Mu-elish-v8g-…-gpio20.img | fceabc8d | 3c130a93 + GPIO20 |
| work/dev/wifi-uefi/backup/Mu-elish-3c130a93.img | 3c130a93 | = work/dev/towin/assets/uefi.img |
[г] E1cq/E1cs шли через boot-pep12c.sh (в RESULT не записано).

База: origin github.com/Project-Silicium/Mu-Silicium, HEAD 4bd8ae83bf37de41777f19e0777db70f59383a6d (2026-10-30). Субмодули Binaries 9f4dbfd7, Silicium-ACPI f50bc115, Mu_Basecore 42d6d889, Common/Mu 566cf5c8. Изменён только Silicon/Qualcomm/KonaPkg/Library/AcpiTableUpdateLib/AcpiTableUpdate.c; untracked Platforms/Xiaomi/elishPkg/, Resources/Configs/elish.toml, Resources/DTBs/elish.dtb, Binaries/elish, Silicium-ACPI/Platforms/Xiaomi/elish. LICENSE — BSD 2-Clause (список копирайтов); DeviceBuild.py SPDX BSD-2-Clause-Patent; у Silicium-ACPI/ и Binaries/ LICENSE нет; в наших PcieInitDxe.c, EpssPerfDxe.c, MemoryMapLib.c заголовков нет. Сборка: WSL `source ~/venv/bin/activate; python3 build_uefi.py -d elish`; подмена ACPI — data/xe/elish-gpu/next/build_pepoff.sh <имя> <DSDT.aml> [SSDT] (жёсткие /mnt/c/elish-pc).

| модуль | что | статус | доказательство | исходник | публ. | до релиза |
|---|---|---|---|---|---|---|
| elishPkg | наш (шаблон pipaPkg) | работает | WSL Platforms/Xiaomi/elishPkg | WSL; срезы data/xe/elish-src, elish-windows/uefi | да (BSD-2-Clause-Patent + NOTICE) | выгрузить; убрать *.bak-pcie, __pycache__; заголовки |
| AcpiTableUpdate.c (SOID) | наш патч upstream (4-байт запись в UINT16 SDFE/SIDM затирала SOID) | работает (11-12, история) | soid-fix-20261112/RESULT.md | soid-real.diff 60d1c08b | да / PR upstream | перегенерировать (в заголовке /home/localuser); RESULT.md содержит серийник SoC |
| PcieInitDxe | наш DXE | работает (Wi-Fi 11-12) | WSL b83b2ff3 = «копия A» без U1 и без GPIO20; варианты data/share/src, elish-windows/uefi/dxe 07e18063, wifi-gpio20 f81a0993, wifi-wlaon 41572562 (не собран), wifi-u1/u1.diff | WSL + diff | да | выбрать каноническую; [г сильная] в e3a1ea06 U1 нет |
| EpssPerfDxe | наш DXE, EPSS 16/13/12 | работает по записи | 26375e87 (WSL = elish-windows); Codex подтвердил в e3a1ea06 | WSL Drivers/EpssPerfDxe | да | замеры CPU |
| TouchProbe | тест UEFI | неизвестно | WSL Application/TouchProbe | — | необяз. | решить |
| MemoryMapLib mem0 | наш патч (XBL AOP, Disp RDump, GPU PRR) | **регресс-риск: в дереве mem0 НЕТ** (MemoryMapLib.c = .orig 2e6583f2); в soid2 только «GPU PRR» ⇒ в e3a1ea06 mem0 нет [г] | work/tasks/soid-fix-20261112/unpack/fd.bin; принят 11-05 (CHECKPOINT:166–168) | work/dev/d1-mem0/mem0.patch | да | вернуть mem0 или зафиксировать отказ |
| elish.toml / elish.dtb | конфиг / DTB устройства | работает | data/xe/elish-src/Resources | — | toml да; dtb НЕТ (серийник) | описать получение |
| Binaries/elish | вендорские XBL | работают | data/xe/elish-src/Binaries | — | НЕТ | скрипт извлечения |
| Mu-elish-*.img | сборки | — | data/xe/elish-boot, next/img, data/share | — | НЕТ | скрипты + хеши |

## ACPI
AcpiTables.inf (WSL): DSDT, Common/SSDT.aml, SSDT_BT, SSDT_CPC, SSDT_HALL, SSDT_ELSHI2C, SSDT_ELSHIPCC, SSDT_ELSHGPU (через build_pepoff.sh), Kona/{APIC,CSRT,DBG2,FACP,GTDT,PPTT}. MCFG строит PcieInitDxe. Common/Kona — upstream.
| таблица | что | статус | доказательство | исходник | публ. | до релиза |
|---|---|---|---|---|---|---|
| DSDT | база MTP8250 (Aloha) + бинарные AML-патчеры: v8d 0315ea03 → v8g-h1only 27a6b0c6 → d2-zf0-ur20 f2422b93 → lpi-S3 24e12712 → DSDT-dcvs1 ab391e42 → DSDT-h0on dd20bc30 | работает | work/dev/d2-acpi, dsdt-lpi/out, gpu-ring-probe-20261111/dcvs/DSDT-dcvs1.aml, pep-h0-20261112/DSDT-h0on.aml; **dcvs1/h0on собраны из живого дампа live-DSDT.aml (серийник SoC по смещению 216)** | .asl финальной нет; .dsl дизассемблы; patch_v7*.py, d2-acpi, lpi_tool.py; **скрипта S3→dcvs1→h0on нет** | патчеры да; dcvs1/h0on/live-DSDT НЕТ | патчер от f2422b93 (заглушки) sha1→sha1 |
| SSDT_ELSHI2C | I2C усилителей | работает | d598f24d = elish-audio/i2c | elish-SSDT_I2C.asl | да | iasl-сверка |
| SSDT_ELSHIPCC | мост IPCC | работает | 33e0f96f | SSDT_ELSHIPCC-noirq.asl | да | то же |
| SSDT_HALL | Холл | работает | 4668d16d = v8b/SSDT_ELSHHALL_26a.aml | .dsl; .asl elish-buttons-SSDT.asl [г] | да | сверить |
| SSDT_BT | BT | работает по записи | fb47c094 = data/share/SSDT_BT.v4.aml | elish-SSDT_BT-v4.asl | да | сверить |
| SSDT_CPC | _CPC CPU0–7 | частично (частоту не меняет) | 228ef9eb | elish-SSDT_CPC-fix.asl | да | CPU-этап |
| SSDT_ELSHGPU pep12c | 12 комп. GPU0 в PEP0 | частично | work/dev/pep-gpu0-12comp/SSDT_pep12c.aml; WSL ec406392 старая | SSDT_pep12b.asl, gen.py, merge_device.py | да [г вендорские дескрипторы] | iasl |

## PEP/сон
| модуль | что | статус | доказательство | исходник | публ. | до релиза |
|---|---|---|---|---|---|---|
| qcpep8250 merged | патч вендорского: 1216D3CA + ICB v2a + LPI 319e01e9 | частично: PEP OK; EnableProcessorManagement=0 (1→BSOD 0x7E) | unsigned 10aecd0d; signed e5048729; установка — CHECKPOINT:368 (история) | qcpep-icb/patch_qcpep.py, qcpep-lpi/patch_qcpep_lpi.py, qcpep-merged/merge.py+verify.py, d3-pep/gen_sm8250_v2*.py, elish-pep/{gen_sm8250_fix.py,patch_qcpep.py} | патчеры да | sha1 входа, один скрипт stage1→1216D3CA→v2a→merged |
| elishpep-lab | второй PEP | тупик | REPORT.md | src | исследование | не включать |
| Сон/DRIPS | — | **нет** (1,4–1,5 Вт, PpmDripsStateIndex=-1, DisengageReasonMask 0x41) | CHECKPOINT, memory | dsdt-lpi, sleep-measure, sleep-ready, pack1 | после чистки | README: «сон не работает» |
| elishsleepst | наш (AOSS счётчики) | работает по записи | signed db87b1d1 | work/dev/aoss-stats | да | — |
| elishnt r6–r10, elishobs | наблюдатели | r8 WHEA 0x124, r10 ок | SIGNED.md | — | r8 исключить | решить |

## CPU/термо/GPIO
| модуль | что | статус | доказательство | исходник | публ. | до релиза |
|---|---|---|---|---|---|---|
| elishepss | наш WDM EPSS | неизвестно (Start=4 в 11-08) | CPU-HANDOFF; work/runs/boot2-20261108/out2/SYSTEM.boot2 | data/xe/elish-epss/elishepss.c, build.sh; .sys bdfed7f5 | исходник да | убрать ~/nvtbb-cert2 из build.sh |
| elishtsens tc3 | TSENS + ThermCtl | частично (Guard=1 → StartDevice отклоняется; FAILED_START 11-08) | signed elishtsens-tc3.sys 7b4fd8ec | work/dev/thermal-ctl3/src/elishtsens.c | да | снять состояние |
| cpuidle | fix-idle.ps1 | работает | — | data/xe/elish-cpuidle | скрипт да; re/ (декомпил MS) НЕТ | — |
| qcgpio | патч вендорского (вход 4570e6fb) | работает | baseline-audit-20261112 | data/xe/elish-gpio/patch_qcgpio.py (--pdc) | патчер да | таблица правок (RVA 0x7158) |

## Загрузка
| модуль | что | статус | доказательство | исходник | публ. | до релиза |
|---|---|---|---|---|---|---|
| tools/boot | наш | работает под kd | README, debug-cycle.sh | — | после чистки | параметризовать serial/adb/образы |
| Запуск Windows | fastboot boot из Android; boot_b не закреплять | под kd да; без kd не подтверждён | COMMANDS §3a–3c | — | — | README: нужен kd |
| ESP/BCD | {default} и {69680f4d} (kd); bootsequence одноразовый | работает | soid-fix-20261112/RESULT.md | fix-bootseq.py (hivex) | да | — |
| towin APK | загрузка Windows из Android | неизвестно; внутри старый 3c130a93 | work/dev/towin/REPORT.md | MainActivity.java, build.ps1 | исходник после чистки; uefi.img/.jks/.apk НЕТ | пересобрать |

## Блокеры публикации
[redacted]
- Серийник: tools/boot (12), work/dev/towin/src/.../MainActivity.java, work/dev/d3-pep/live.dts.
- Серийник SoC: DSDT-h0on.aml, DSDT-dcvs1.aml, live-DSDT.aml, soid-fix-20261112/RESULT.md.
- MAC: docs/{COMMANDS,SETUP-LOG,CHECKPOINT,AUDIT-2026-11-03}.md, docs/memory/project-elish-mu-silicium.md, tools/wifi-mac.
- IP: work/dev/pack1/pack-push.ps1, pack2/pack2-push.sh, data/xe/elish-windows/tools/ssh/ip.sh.
- Счёт PII: NEXT 19 строк, COMMANDS 14, SETUP-LOG 13, CHECKPOINT 12, SETUP-PLAN 10, memory 9 → docs только переписанными.
- Имя/e-mail: коммит 014ce65; Mac-пути в elish-windows/acpi/v7/v7bo.dsl, acpi/adsp/patch_adsp.py, patches/qcpep-adsp/patch_qcpep_adsp.py, patches/audit/tools/drivers.txt, tools/hive/mkrepo.py.
- localuser: tools/boot, work/dev/sleep-measure/test/*/start.json, towin/build.ps1, wifi-uefi/build*.log, soid-real.diff.
- Чужое: data/xe/elish-cpuidle/re/*.c, tools/ghidra, data/share/drv/linux-ref, data/xe/elish-src/Binaries/elish/RawFiles.

## Не проверено
Живое состояние планшета; содержимое e3a1ea06 (mem0/U1 — по дереву и mtime); скрипт E1cq/E1cs; .asl↔AML через iasl; лицензия DSDT-базы и dtb; PII в заголовках .dsl.
