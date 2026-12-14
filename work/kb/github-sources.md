# GitHub-источники для проекта elish (2026-11-07)

Метод: gh на ПК нет; использован публичный GitHub REST API (только чтение) и WebSearch. Даты pushed_at, звёзды, лицензии взяты из API 2026-11-07. Файлы в репозиториях просмотрены только списками каталогов и README, код не скачивался. Не проверено: содержимое глубоких каталогов (помечено «проверить»).
Пометка: [жив] = коммиты в последние 3 месяца; [не обновляется] = старше года.

## 1. Порты Windows on ARM и родственные (SM8250 / SM8350 / Pad 5)

| Репозиторий | Лицензия | Активность | Польза | Что смотреть |
|---|---|---|---|---|
| https://github.com/WOA-Project/windows_silicon_qcom_kona | Other (LICENSE.md, указывать уведомление) | pushed 2026-01-04, 14 зв., 9 коммитов | Официальный BSP Snapdragon 865/870 (Kona). Наш основной источник вместо SM8150 - нужно проверить, что именно из него мы берём | `Drivers/SOC/PowerManagement` (qcpep8250.sys, qcpep.wd8250.inf, qcpep.wp8250.inf, PPMSettings-8250Profiles.wd.ppkg), `Drivers/Graphics/DXKM` и `QDCM`, `Drivers/SOC/{SMMU,IOMMU,PMIC,GPIO,SPMI,ResetPower,VoltageCurrentMonitoring}`, `Drivers/Subsystems`, `Drivers/Sensors`, `Drivers/Camera`, `Drivers/Audio`. README пустой ("List to be done"). ВАЖНО: в нём уже есть qcpep8250 и профиль PPM для 8250 - сверить с нашим патченым qcpep |
| https://github.com/WOA-Project/windows_silicon_qcom_lahaina | Other | pushed 2026-10-26, 13 зв. [жив] | BSP Snapdragon 888 (SM8350, Surface Duo 2). Родственный SoC, сравнивать PEP/Graphics/PPM-профиль с Kona | `Drivers/SOC/PowerManagement`, `Drivers/Graphics` (проверить), INF |
| https://github.com/WOA-Project/windows_silicon_qcom_hana | Other | pushed 2026-11-04, 12 зв. [жив] | BSP SD855 (SM8150) - наш исходный пак, наиболее свежий; диффы Hana->Kona показывают, что менять | то же дерево каталогов |
| https://github.com/WOA-Kona/windows_silicon_qcom_kona | нет | pushed 2026-08-22, 0 зв. | Форк/зеркало Kona неизвестного автора; может содержать правки. Проверить различия с WOA-Project | git diff с официальным |
| https://github.com/Project-Silicium/Mu-Silicium | BSD-2-Clause (GPL для GPLDrivers/*) | pushed 2026-11-05, 603 зв. [жив] | Наша UEFI-база. Есть nabuPkg, aliothPkg (SM8250), venusPkg (SM8350), без elish | `Platforms/Xiaomi/nabuPkg` (nabu.dsc/fdf/dec, DeviceBuild.py, Library), `Status.md`, `Building.md`, `Silicon/Qualcomm` |
| https://github.com/Project-Silicium/Silicium-ACPI | не указана | pushed 2026-10-29, 22 зв. [жив], 181 коммит | Исходники ACPI для SoC и устройств. Есть `Silicon/Qualcomm/Kona` (DSDT_Minimal.asl, APIC, GTDT, IORT, PPTT, FACP, DBG2, MCFG, CSRT, `Decompiled`) и `Platforms/Xiaomi/nabu` (DSDT.aml, `Decompiled`), также alioth, venus | Декомпилированные DSDT nabu и Kona: сравнить с нашим v8d/GPU SSDT, посмотреть _LPI, GPU0, PEP-узлы. Очень полезно |
| https://github.com/Project-Silicium/Device-Binaries | нет | pushed 2026-10-29, 30 зв. | Бинарные EFI из bootloader устройств | `Xiaomi/nabu` и т.п. (проверить наличие elish) |
| https://github.com/Project-Silicium/Guides | нет | pushed 2025-06-14, 66 зв. [не обновляется ~ год] | Гайды по портированию UEFI | Snapdragon porting |
| https://github.com/edk2-porting/edk2-msm | BSD-2-Clause | pushed 2026-03-07, 2606 зв. | Старый основной edk2-порт Qualcomm (до Silicium), содержит ACPI-таблицы и драйверы для многих устройств, в т.ч. nabu | `Platforms/`, ACPI, PEP-связанные DSDT |
| https://github.com/edk2-porting/edk2-msm-binary | нет | pushed 2024-04-30 [не обновляется] | Бинарные файлы для edk2-msm | - |
| https://github.com/serdeliuk/edk2-nabu | MIT | pushed 2022-03-24, 1 зв. [заброшен] | Ранняя EDK2 для Pad 5 | история, DSDT, подход |
| https://github.com/0xSelenicDove/edk2-msm-munch | BSD-2-Clause | pushed 2026-08-21, 4 зв. | Edk2-msm для POCO F4 / Redmi K40S (SM8250-родственный SD870 munch) с dual-boot | дерево платформы для SD870, сравнить с elish |
| https://github.com/WOA-Project/mu_andromeda_platforms | BSD-2-Clause | pushed 2026-11-06, 186 зв. [жив] | Mu UEFI для Surface Duo 1/2 (SM8150/SM8350). Эталон Mu с ACPI/UefiDbgExt | `UefiDbgExt` (WinDbg-расширение для UEFI), `Platforms`, `Features` |
| https://github.com/WOA-Project/windows_andromeda_platforms | Other | pushed 2026-11-06, 8 зв. [жив] | Драйверы Windows для Duo | Графика Duo 2 (SM8350) |
| https://github.com/WOA-Project/SurfaceDuo-Guides | нет | pushed 2026-11-02, 378 зв. | Руководства и статьи по Duo | поиск по sleep/PEP/GPU |
| https://github.com/WOA-Project/windows_surface_dual_screen_kmdod_src | MS-PL | pushed 2026-11-01 | Исходник KMDOD (display-only) для Duo - образец минимального WDDM драйвера | исходники KMDOD, если GPU-драйвер не взлетит |
| https://github.com/WOA-Project/acpi_oem_surface_dual_screen_common | нет | pushed 2026-11-04, 4 зв. | ACPI Duo | AML/ASL, особенно _LPI/PEP |
| https://github.com/E7G/mipad5-woa-optimizations | MIT | pushed 2026-11-06, 0 зв., 23 коммита [жив] | ЛУЧШЕЕ ПО ТЕМЕ (сон на Mi Pad 5/nabu, SM860, родственный). Автор пишет, что DRIPS = 0 и не решён. Содержит touch-sleep патч NT36523, GRAPHICS ForceActive=0, заметки о PEP | `docs/diagnostics-20261022.md`, `docs/graphics.md`, `docs/touch.md`, `docs/validation.md`, `evidence/`, `patches/`, `tools/`; упомянуты: «PEP null-pointer protection build» (не опубликован), сравнение ACPI, RTC/HAL, Android kernel crosswalk |
| https://github.com/kevinshroff/oneplus-open-windows | «source-available», читать LICENSING.md | 6 зв., 45 коммитов, pushed 2026-11-03 [жив] | Windows на SD 8 Gen 2 (Adreno 740), GPU через GMU/HFI/SQE - самая близкая работа по GPU Windows. Сейчас GMU+HFI подтверждены, CP-команды ещё нет. Учтено: у них фреймбуфер, акселерации нет | `docs/` (status, handoff), `experiments/`, `drivers/`, `userspace/mesa-G739` (кредиты: Mesa/Topaz, UniXNU/NativeAdreno - отдельного репо не нашёл) |
| https://github.com/WOA-Project/Microsoft-Phones-ACPI | нет | pushed 2021 [не обновляется] | ACPI Lumia | исторический справочник |
| https://github.com/WOA-Project/Lumia950XLPkg | BSD-2-Clause | pushed 2025-12, 379 зв. | Эталон UEFI/ACPI Qualcomm для Windows | справочник |
| https://github.com/Project-Aloha/windows_silicon_qcom_yupik, moorea | Other | 2026 | Сторонние BSP других SoC (SM7325, SM7150) | сравнение структуры |
| https://github.com/WOA-Project/windows_silicon_qcom_{napali,waipio,kailua,lanai} | Other | 2024-2025 | BSP SD845, 8 Gen1/2/3. Для сравнения PEP/GPU эволюции | - |
| https://github.com/ymdzq/OFRP-device_xiaomi_elish, https://github.com/lujianhua/xiaomi-elish-firmware | нет | 2024-2026 | Прошивочные blobs и дерево Android-устройства elish | firmware (adsp, gpu zap, cs35l41) |

Не нашлось: порты Windows именно на Mi 10 (umi), Mi 10 Pro (cmi), K30 Pro (lmi), Mi 10T (apollo) и на elish. Renegade-Project в 2023 заявил, что SM8250 поддерживать не будет (issue в erdilS/Port-Windows-11-Xiaomi-Pad-5, закрыт). Репозитория elish для Mu-Silicium нет (есть nabuPkg, aliothPkg, venusPkg). Репозиторий imbushuo/strongtz/gus33000 по отдельности не проверялся (gus33000 ведёт WOA-Project; их работа - в WOA-Project). Статьи про DRIPS на Snapdragon 8-й серии для Windows на GitHub не найдены; единственное содержательное - E7G/mipad5-woa-optimizations.

## 2. Ядро Linux для SM8250

| Репозиторий | Лицензия | Активность | Польза | Что смотреть |
|---|---|---|---|---|
| https://github.com/torvalds/linux | GPL-2.0 | живой | Mainline: `arch/arm64/boot/dts/qcom/sm8250*.dtsi`, `sm8250-xiaomi-elish-{boe,csot}.dts` и общий elish dtsi (патчи Jianhua Lu 2023, lore.kernel.org), `drivers/gpu/drm/msm/adreno/a6xx_{gmu,gpu,hfi,catalog}.c` (отдельного a650-файла нет, a650 в a6xx_catalog.c), `drivers/soc/qcom/{rpmh.c,rpmh-rsc.c,rpmh-internal.h,qcom_aoss.c,cmd-db.c,smem.c,llcc-qcom.c}` | Для GPU: последовательность GMU/HFI, GPU_CC (`drivers/clk/qcom/gpucc-sm8250.c`, dispcc-sm8250.c - проверить наличие), RPMh sleep/wake набор в rpmh.c (rpmh_flush, rpmh_write_sleep_and_wake), `qcom_stats` (статистика спящих режимов RPM/AOP) |
| https://github.com/torvalds/linux/tree/master/arch/arm64/boot/dts/qcom | - | - | В каталоге листинг обрезан, точные имена elish-файлов в mainline не подтвердил - проверить | - |
| https://gitlab.postmarketos.org/jianhua/sm8250-mainline | GPL-2.0 | не GitHub; коммиты с cs35l41 (4 усилителя на i2c1) | Лучший источник DT для звука elish (CS35L41, sound card "Xiaomi Mi Pad 5 Pro") | коммит fa1f348 |
| https://github.com/ymdzq/device_xiaomi_elish-TWRP, https://github.com/web1n/android_device_xiaomi_elish | нет | 2025-2026 | Android-деревья elish | - |
| https://github.com/1582130940/android_kernel_xiaomi_sm8250 | Other | pushed 2026-11-02, 17 зв. [жив] | Ядро 4.19 elish/enuma | DT elish, драйверы GMU/KGSL, PM8008, cs35l41 downstream |
| https://github.com/UtsavBalar1231/kernel_xiaomi_sm8250 | Other | 2024-06, архив [заброшен] | Rebased ядро SM8250 | kgsl |
| https://github.com/amazingfate/armbian-xiaomi-elish | нет | 2026-01, 41 зв. | Armbian на elish: рабочий mainline-образ | конфиги, патчи |
| https://github.com/yuweiyuan8/linux-xiaomi-thyme-mainline | Other | 2026-10-22 | Mainline Mi 10S SM8250 / Adreno 650 | DT, a650 |
| https://github.com/Clap404/pmos-xiaomi-apollo | Other | 2026-11-01 | pmOS Mi 10T (SM8250) | DT, звук |
| https://github.com/ilylty/marble-q706f-mmc | нет | 2026-10-30 | Lenovo TB-Q706F SM8250-AC mainline (то же SoC!) | DT |
| https://github.com/WinNative-Emu/Drivers | - | - | Turnip Vulkan для Android; не Windows | только как справочник по A6xx |

Не нашлось: отдельного форка "elish mainline" на GitHub (работа идёт через lore.kernel.org и gitlab.postmarketos.org). Конкретные файлы gpucc-sm8250.c и dispcc-sm8250.c в листинге drivers/clk/qcom не проверял (не запрашивал каталог).

## 3. Windows-драйверы, документация, структуры

| Репозиторий | Лицензия | Активность | Польза | Что смотреть |
|---|---|---|---|---|
| https://github.com/microsoft/Windows-driver-samples | MS-PL | pushed 2026-11-05, 7907 зв. [жив] | Образцы WDM/KMDF, сборка ARM64 | `general/` (ioctl, event, registry, toaster), `wdm/`-образцы, `filesys`, `power` (если есть), `pofx`/`prm`-образцы (проверить имена), `serial`, `usb` |
| https://github.com/microsoft/Windows-Driver-Frameworks | MIT | pushed 2024-09, 1329 зв. | Исходники KMDF/UMDF | базовые проверки, power callbacks |
| https://github.com/microsoft/windows-drivers-rs | Apache-2.0 | pushed 2026-11-05, 1938 зв. [жив] | Rust-драйверы, cargo-wdk; ARM64 | примеры в `examples/` (проверить) |
| https://github.com/MicrosoftDocs/windows-driver-docs | CC-BY-4.0 | pushed 2026-11-05, 1069 зв. | Исходники документации WDK | `windows-driver-docs-pr/kernel/` (PoFx, PEP) |
| https://github.com/MicrosoftDocs/windows-driver-docs-ddi | CC-BY-4.0 | живой | Справочник DDI: `wdk-ddi-src/content/pep_x/` (PEP_PPM_QUERY_IDLE_STATES_V2, PEP_PPM_TEST_IDLE_STATE, PEP_PPM_IDLE_COMPLETE и т.д.) | pep_x.h структуры, `wdm/` |
| https://github.com/microsoft/Windows-Driver-Developer-Supplemental-Tools | Other | pushed 2026-10-29, 84 зв. | CodeQL-запросы для драйверов | `src/drivers`, Driver Verifier-подобные проверки |
| https://github.com/winsiderss/phnt | MIT | pushed 2026-03-26, 1498 зв. | Native API заголовки | `ntpoapi.h` (power info), `ntexapi.h` (SystemProcessorIdleInformation и т.п.) |
| https://github.com/reactos/reactos | GPL-2.0 | pushed 2026-11-07, 18457 зв. [жив] | Реализация ядра, ntoskrnl/po, hal | `ntoskrnl/po`, `ntoskrnl/include/internal/po.h`; PPM/PEP в ReactOS нет |
| Vergilius Project (vergiliusproject.com) | сайт, не GitHub | - | Структуры ядра Windows ARM64 (_PO_*, _KPRCB idle) | искать PPM/PEP структуры |

Не нашлось: отдельных WinDbg-расширений на GitHub, дампящих PPM idle-состояния (поиск дал только документацию learn.microsoft.com); образцов PEP в Windows-driver-samples не подтверждал (в публичных образцах PEP не ожидается, PEP сам Qualcomm-пак); ntdoc (ntdoc.m417z.com) - сайт со структурами PEP_PPM_*.

## 4. Инструменты

| Репозиторий | Лицензия | Активность | Польза | Что смотреть |
|---|---|---|---|---|
| https://github.com/Jaylor-Wang/dsh-tool-antigravity | MIT | pushed 2026-11-05, 20 зв. [жив] | Плагин DeepSeek Harness: ротация квот, маршрутизация моделей google-antigravity, генерация изображений. Неофициальный | README; для нас полезен только как маршрутизатор моделей |
| https://github.com/Jaylor-Wang/dsh-tool-result-trimmer | не проверена | pushed 2026-11-04 | Обрезка результатов инструментов с вынесением на диск - полезно для больших логов kd | README |
| https://github.com/Jaylor-Wang/dsh-plugin-agent-optimizer | не проверена | 2026-11-06 | Политики, пакетные инструменты, телеметрия | README |
| https://github.com/Jaylor-Wang/dsh-awesome-agent-preset | не проверена | 2026-11-06 | Пресет ежедневного кодинг-агента | README |
| https://github.com/Jaylor-Wang/dsh-agent-loop-experiment | не проверена | 2026-11-05 | Политика сходимости цикла агента | README |
| https://github.com/Jaylor-Wang/awesome-dsh-plugin | форк | 2026-10-27 | Каталог плагинов DSH | список |
| https://github.com/Jaylor-Wang/dsh-tool-ast-grep, agent-lsp, dsh-tool-lsp | не проверены | 2026-09/10 | AST-поиск и LSP для агента | README |
| https://github.com/suntianc/dsh-antigravity-auth, https://github.com/PipeDream941/dsh-subagent-antigravity | не проверены | - | Родственные плагины Antigravity | только упомянуты в поиске |

Не нашлось: GitHub-репозиториев с парсером sleepstudy/powercfg отчёта и kd-скриптами для PPM. Для этого только документация Microsoft (powercfg /sleepstudy, WPA: Modern Standby, "debugging problems with standby" на learn.microsoft.com; цель SW DRIPS >= 80%).

## Топ-10 для нас прямо сейчас (порядок просмотра)

1. E7G/mipad5-woa-optimizations - та же проблема (DRIPS=0 на nabu, SM860), есть диагностика PEP/GPU, ForceActive=0 для GRAPHICS, ACPI-сравнение. Смотреть первым: `docs/diagnostics-20261022.md`, `docs/graphics.md`, `patches/`.
2. WOA-Project/windows_silicon_qcom_kona - `Drivers/SOC/PowerManagement` (qcpep8250.sys, qcpep.*8250.inf, PPMSettings-8250Profiles.wd.ppkg): сравнить с нашим патченым qcpep, он уже штатный для 8250; также `Drivers/Graphics/DXKM`.
3. Project-Silicium/Silicium-ACPI - `Silicon/Qualcomm/Kona` и `Platforms/Xiaomi/nabu/Decompiled` (DSDT): сверить _LPI, PEP-узлы, GPU0 с нашим DSDT.
4. kevinshroff/oneplus-open-windows - единственный живой проект с GMU/HFI-подъёмом Adreno под Windows; перенять порядок инициализации и ошибки (docs/status, experiments/).
5. torvalds/linux - `a6xx_gmu.c`, `a6xx_hfi.c`, `a6xx_catalog.c` (a650), `rpmh.c`, `rpmh-rsc.c`, `qcom_aoss.c`, `cmd-db.c`; плюс gpucc-sm8250 и DT sm8250.dtsi/elish: источник правды по регистрам и последовательности.
6. Project-Silicium/Mu-Silicium - `Platforms/Xiaomi/nabuPkg` (самый близкий к elish) и `Status.md`.
7. WOA-Project/windows_silicon_qcom_lahaina (SM8350) - сравнение Graphics/PowerManagement с Kona: что меняется между поколениями.
8. MicrosoftDocs/windows-driver-docs-ddi (pep_x) - структуры PEP_PPM_* для патчей/наблюдателей qcpep; microsoft/Windows-driver-samples (general/ioctl, event, registry) - каркас WDM-наблюдателей для ARM64.
9. WOA-Project/mu_andromeda_platforms - `UefiDbgExt` (расширение WinDbg для UEFI) и платформа Duo 2 (SM8350).
10. 1582130940/android_kernel_xiaomi_sm8250 и gitlab.postmarketos.org/jianhua/sm8250-mainline - DT elish (cs35l41, PM8008, GPU) и downstream-драйверы.
