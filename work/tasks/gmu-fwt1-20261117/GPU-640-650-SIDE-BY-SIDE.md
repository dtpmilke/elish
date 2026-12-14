# A640 и наш A650v3: Android / mainline Linux / Windows

Дата18.11.2026. Это сравнение реализации и имеющихся трасс; шести новых аппаратных прогонов нет. Android использует downstream Linux KGSL; отдельная колонка mainline означает другой GPU-драйвер DRM/MSM. Общие названия GPU и файлов не подменяют revision/firmware/конкретные ветки.

## Наша ревизия зафиксирована

Свежий read-only Android capture: **Adreno650v3** в двух sysfs, SoC revision2.1/id356. Архивный DT06050002 согласуется с ним. KGSL model=`patch+1`, значитGPUpatch2; SoC2.1 — другое число. Fresh raw DT/chipid не прочитан: DTpermissiondenied, отдельногоchipid sysfs нет. Это не выдаётся за новое чтение silicon register.

В KGSL first-match table patch0 идёт до ANY_ID. Нашаpatch2 выбирает **структуру с именем a650v2**, которая покрывает и modelv3. В ней поддерживаются PREEMPTION/ACD/LM/APRIV. Подставленные Windows65a001/model5002b2/family71 не являются идентичностью кремния. Гипотеза «наш A650 — patch0 без аппаратного preemption» не согласуется с установленным Android profile; корректность Windows preemption/save records этим ещё не доказана.

Дополнительный свежий Android read-only capture18.11 17:21: `android-power-profile-20261118.json`: gpu_model650v3 и max_gpuclk670000000Hz прочитаны. Это экспортированный верхний предел политики, не измерение фактической частоты и не полная OPP/voltage table. gpu_available_frequencies/freq_table_mhz/num_pwrlevels и другие private KGSL поля получили Permission denied; adb exec-out при этом вернул0 с текстом ошибки, поэтому returncode0 не считается успешным числовым чтением. Никакого root/power-control/MMIO доступа этот capture не делал.

## Матрица источников

| Реализация | A640 | Наш A650v3 / chip06050002 |
|---|---|---|
| Android KGSL Linux4.19.113 | Профиль6,4,0,ANY_ID, A640 hardware tables и a630_sqe/a640_gmu/a640_zap | a650v2 ANY profile, a650_sqe/a650_gmu/a650_zap, APRIV/ACD/LM/preemption, отдельные power/memory параметры |
| Mainline DRM/MSM Linuxv6.6 | Exact entry06040001, nonlegacy HFI, DTCM40000, A640 cache allocation policy | Exact entry06050002, nonlegacy HFI, DTCM10004000, другой cachelayout, AOP PDC ownership/RSCC/APRIV |
| Windows | Статический donor inventory hana8150, пользователь сообщает рабочий640; свежей A640 runtime-трассы в этой сессии нет | p1x — переделанный бинарный donor, короткий D3D11 уже работал; HFI/renderSMMU/recovery остаются. Это не независимый исходный A650 KMD |

Android source pinned commit52a2f180865f8368828985d6384130acd093fa93 из MiCode/Xiaomi_Kernel_OpenSource, mainlinev6.6 commitffc253263a1375a65fa6c9f62a893e9767fbebfa. Точные строки/хеши — ANDROID-640-VS-650.md/json и LINUX-640-VS-650.md. Поздний mainline snapshot без доказанного commit не смешан с v6.6.

Windows inventory воспроизводится `python compare_windows_refs.py`. **ref/qcdxkm8250.sys побайтно равен hana8150/qcdxkm8150.sys**, обаSHA256ff4846e4533708e4efd3a18971eefcd2ea438b10d31f266d569c65d9eae70ed5, FileVersion27.20.2140.0000, InternalNameqcdxkm8180.sys. Имя8250 не доказывает отдельной A650 реализации. Это факт конкретной поставки, а не утверждение обо всех Windows A650 драйверах.

## Сопоставление по одному и тому же контракту

| Контракт | Проверенный640↔650 результат | Что проверить в Windows |
|---|---|---|
| SQE/GMU/ZAP | У A640 и A650 отдельные наборы; SQE640 имеет имяa630_sqe, у650a650_sqe | Выбор по реальной ревизии, формат контейнера, отсутствие лишних wrapper words, точный loaded payload |
| GMU VA / memory | Разные DTCM/cache layouts. Linux large unified backing и Windows metadata-driven scattered mappings могут быть разными законными политиками | Полнота отображений по metadata/потребителям, lifetime/права/cache visibility; не требовать16MiB только потому, что так делает Linux |
| HFI version | В pinnedmainline оба640/650 **nonlegacy**. В KGSL ver.hfi читается из запущенной прошивки; gmu_major2 не равноHFIv2 по названиюGPU | Реальная firmware/version и согласованные header/type/seq/table/ACK. Не искать фиктивную разницу640v1/650v2 |
| IRQ directions | Firmware NVIC24 принимает host doorbell; mainline host fault IRQ и ACK polling — другой путь | Разделять HOST→GMU notification, FW IRQ callback, Q0 read, GMU→HOST ACK. Нельзя лечить первый путь размаскированием чужого host IRQ |
| RSC/PDC/AOP | A650 uses pdc_in_aop=true; A640 программирует sequence/TCS CPU-side; RSC mapping/sequence различны | Ресурсы ACPI, ownership, реальные start/stop/reset ветки. Факт выбораfamily71/model5002b2 подтверждён RAM |
| GENERAL_7 retention | Общая политика640/650 KGSL coldboot:1. Наш donor-selected branch использует другой Windows offset и пишет0 приS/R | Реальный A650 offset1e730 и сохранность поS/R. Подготовленный3wordcandidate проверен отдельно, не установлен, причинаHFI не доказана |
| Preemption | KGSL A640 и наша A650v3 поддерживаютfeature; ранний A650patch0 иной. Mainlinev6.6 one-ring path не означает отсутствия аппаратной возможности | IOMMU/save records, TTBR/contextID, fences и реальное completion. Одинаковоеfeature имя не даёт одинаковый приватный layout |
| APRIV / protection | Наш650 profileAPRIV, A640 инойMMU/protection handling; protected table32vs34 | CP_APRIV_CNTL, secure/MMU switch, protected windows, context restore и объявленные caps |
| UCHE / GMEM | A650-family пропускает присваивание uche_gmem_base и conditional range programming, A640 его делает; GMEM1MiBvs1152KiB | Повторно проверить действующие записи p1x и согласованность GMEM/range/cache attributes; старый audit не заменяет проверку текущего binary |
| HWCG |49 одинаковых адресов, только2 значения различаются в выбранном KGSL | Сверить точечные значенияRAC/TEX_FCHE, а не переписывать все49 как неизвестные |
| GBIF tables | Именаa640_vbif_regs/a650_gbif_regs различны, но фактические5GBIFзаписей совпадают | Не превращать название C-массива в аппаратную разницу |
| Reset / panel | Сохранённые Windows HFI и renderSMMU имеют отдельные сигнатуры; позднее DWM→adapter→qcdxmutex ожидание | Раздельно start/render/context-switch/HFI/reset/panel; изображение илиDriverEntry не доказывают все контракты |

## Что уже даёт runtime

FWT4B marker проверен на59отдельных парах IRQ marker→Q0RX, INFO1. Postresetpending136..138 не имеют сопоставленных новых markers в retained-окне. Без независимого признака CM3, полного head/epoch и наблюдения доreset это условно сужает вопрос к notification/wake/исполнению, а не доказывает потерю IRQ. A иB не являются чистым сравнением времени отказа: разные первые STOPtypes и диагностические паузы.

## Как использовать для собственного драйвера

Первая исходная цель — A650v3 hardware backend: platform ownership→GMU/HFI→allocation/mapping→GPU submit/реальный fence. Затем render-only WDDM и официальный24H2 kernel-mode-testing COPY/FILL безUMD. Далее доказать совместимость privateA640UMDABI либо делать свойUMD. Документация WDDM описывает контрактОС; vendor-private allocation/context data остаются отдельной задачей. Рабочий640 нужен как эталон, а не как источник всех650констант.

Сейчас ничего из этой матрицы не установлено на планшет: Android, p1x restored, GPU-autostartoff. Retention candidate остаётся unsigned/offline.

## Подробные отчёты

- native-wddm-review/ANDROID-640-VS-650.md /json — downstream18блоков, точныепрофили/хеши.
- buffer-review/LINUX-640-VS-650.md — pinnedmainline v6.6, exactchipids иsource ссылки.
- windows-reference-inventory.json — PE/fileidentity.
- android-revision-20261118.json — freshreadonlysysfs.
- native-wddm-review/REPORT.md — путь собственногоKMD иUMDconstraints.
- retention-review/REPORT.md и ARTIFACT-REVIEW.md — конкретныйразобранный3wordcandidate.
- logger-review/PROJECT-PANELID.md — отдельнаяполезнаяProjectSiliciumветкаPanelId; неHFIисправление.
