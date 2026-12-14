# Отчёт «что не так с драйверами в целом» — elish (Xiaomi Pad 5 Pro), 2026-11-08

Источник: `work/scout/device-problems-20261108.txt` (живой дамп, OS build 26100, Windows 11 Pro ARM64).
Дополнительно: `START.md`, `work/tasks/NEXT.md`. **TODO.md и STATUS.md в проекте отсутствуют** (проверено) — статус брался из указанных файлов.

## Сводка
- Всего проблемных записей: **218** (153 phantom + 65 реальных).
- Распределение кодов: 153 CM_PROB_PHANTOM, 48 CM_PROB_FAILED_INSTALL (28), 9 CM_PROB_FAILED_ADD (31), 4 CM_PROB_DISABLED, 3 CM_PROB_FAILED_START (10), 1 CM_PROB_DISABLED_SERVICE (32).
- Реальных (не phantom) — **65**.

## (a) Таблица проблемных устройств

### Реальные (не phantom)

| Подсистема | Устройство | Код проблемы | Сервис | Версия drv |
|---|---|---|---|---|
| GPU | Qualcomm(R) Adreno(TM) 640 GPU (ACPI\VEN_QCOM&DEV_253A&SUBSYS_MTP08250&REV_011E\0) | 32 CM_PROB_DISABLED_SERVICE | QCDX | 27.20.2140.0 |
| Дисплей | elish display (KMDOD + KTZ8866 brightness) (ROOT\ELISHDOD\0000) | CM_PROB_DISABLED | elishdod | — |
| Дисплей | Microsoft Basic Display Adapter (ACPI\QCOQCOXA\0) | phantom | BasicDisplay | 10.0.26100.1 |
| Дисплей | Integrated Monitor x2 | phantom | monitor | 10.0.26100.4202 |
| Audio | Звук elish (CS35L41 x8) (ACPI\ELSH3541\0) | CM_PROB_DISABLED | elishwav | 1.0.26306.2108 |
| Audio | Динамики elish (CS35L41 x8) x2 (AudioEndpoint) | phantom | — | 10.0.26100.1 |
| Audio | «Спальня» | phantom | — | 10.0.26100.1 |
| BT | Bluetooth Radio (QCA_SHB\UART_H4_CHE\3&3953B287&0&4097) | phantom | BthMini | 10.0.26100.4202 |
| BT | Qualcomm(R) Bluetooth UART Transport Driver (ACPI\QCOM2571\2&DABA3FF&0) | phantom | QcBluetooth | 1.0.2100.0 |
| BT | Bluetooth Device (RFCOMM Protocol TDI) | phantom | RFCOMM | 10.0.26100.4061 |
| BT | Microsoft Bluetooth Enumerator | phantom | BthEnum | 10.0.26100.4202 |
| BT | Microsoft Bluetooth LE Enumerator | phantom | BthLEEnum | 10.0.26100.4202 |
| BT | Bluetooth Device (Personal Area Network) | phantom | BthPan | 10.0.26100.4061 |
| BT | Bluetooth (SWD\RADIO\BLUETOOTH_...) | phantom | — | 10.0.26100.1 |
| USB | Synopsys USB 3.0 Dual-Role Controller (ACPI\QCOM0597\0) | CM_PROB_DISABLED | UrsSynopsys | 10.0.26100.1882 |
| USB | Synopsys USB 3.0 Dual-Role Controller (ACPI\QCOM258B\0) | phantom | UrsSynopsys | 10.0.26100.1882 |
| USB | USB xHCI Compliant Host Controller x2 | phantom | USBXHCI | 10.0.26100.4202 |
| USB | USB Synopsys Controller x2 (function) | phantom | ufxsynopsys | 10.0.26100.1 |
| USB | USB Root Hub (USB 3.0) x2 | phantom | USBHUB3 | 10.0.26100.4202 |
| USB | Generic USB Function Class x2 | phantom | genericusbfn | 10.0.26100.4202 |
| NPU/ADSP | AMSS_Child00 (ADSP\VEN_QCOM&DEV_2510&SUBSYS_MTP08250\3&2DD506EB&0&0) | 28 CM_PROB_FAILED_INSTALL | — | — |
| NPU/ADSP | AMSS_Child01 (ADSP\VEN_QCOM&DEV_2510&SUBSYS_MTP08250\3&2DD506EB&0&1) | 28 CM_PROB_FAILED_INSTALL | — | — |
| NPU/ADSP | ACPI\QCOM2510\2,\4,\C,\10,\11 | phantom | — | — |
| Система/PEP | Qualcomm(R) System Manager Device x9 (QCOM254C\0, 254E\0, 2550\0, 255C\0/\1, 255D\0/\1, 255E\64, 259D\0) | 31 CM_PROB_FAILED_ADD | qcpep | 1.0.2140.0 |
| Система | elish AOSS/RPMh sleep stats (read-only) (ROOT\ELISHSLEEPST\0000) | 10 CM_PROB_FAILED_START | elishsleepst | — |
| Система | elish GPU MMIO observer (read-only, gated) (ROOT\ELISHGPU\0000) | 10 CM_PROB_FAILED_START | elishgpu | — |
| Система | elish TSENS temperature (read-only) (ROOT\ELISHTSENS\0000) | 10 CM_PROB_FAILED_START | elishtsens | — |
| Порт | Qualcomm(R) UART Bus Device (COM1) (ACPI\QCOM2518\12) | CM_PROB_DISABLED | qcuart | 1.0.2100.0 |
| Прочее | 46 неизвестных ACPI QCOM25xx/SSDE/FSA04480 (список ниже) | 28 CM_PROB_FAILED_INSTALL | — | — |
| Прочее | Generic volume shadow copy x3 | phantom | — | 10.0.26100.1 |
| Прочее | Microsoft Streaming Service Proxy / Tee x2 | phantom | MSKSSRV / MSTEE | 10.0.26100.1 |
| Прочее | Generic software component (QDCMLIBRARY) | phantom | — | 10.0.26100.1 |
| Прочее | Qualcomm(R) Power Management (QCOM05A2\0) | phantom | GenPass | 10.0.26100.1 |
| Прочее | Qualcomm(R) System Manager GPIO Device (QCOM050D\0) | phantom | GenPass | 10.0.26100.1 |

### 46 неизвестных ACPI (CM_PROB_FAILED_INSTALL, 28, Problem Status 0xC0000490, драйвер не привязан)
- QCOM250A\1,\5,\6,\7,\D,\E,\F,\10 — 8 шт.
- QCOM2512\0,\1,\2 — 3 шт.
- QCOM2593\0,\1,\2 — 3 шт.
- QCOX2518\D,\E — 2 шт.
- QCOM255F\1,\2&DABA3FF&0 — 2 шт.
- По одному (все `&DABA3FF&0`, где указано): QCOM2561\2, QCOM2560\2, QCOM2572\0, QCOM2527\0, QCOM25AE\0, QCOM256D\0, QCOM2581\0, QCOM2583\0, QCOM25D2\0, QCOM25A1\2, QCOM2508\2, QCOM2535\1B, QCOM2577\2, QCOM2514\2, QCOM257F\2, QCOM25CE\2, QCOM2507\2, QCOM25A8\2, QCOM2590\2, QCOM25CF\2, QCOM255A\0, QCOM2513\2, QCOM25AA\2, QCOM25A7\2, QCOM2532\2, SSDE\2, VEN_QCOM&DEV_258C&SUBSYS_MTP08250&REV_0002\2, FSA04480\2.

## (b) Root cause по каждому

### GPU
- [ФАКТ из дампа] Adreno GPU: код 32 (DISABLED_SERVICE), служба QCDX, версия 27.20.2140.0, inf oem23.inf.
- [ФАКТ из контекста] Служба QCDX Start=4 (Disabled); CP виснет на ME_INIT.
- [ГИПОТЕЗА] Драйвер установлен и, вероятно, рабочий, но служба намеренно отключена: её запуск приводит к зависанию CP (инициализация микрокода/прошивки). Корень — в GPU-прошивке/ME, а не в самом драйвере.
- Блокирует: elishdod (дисплей), elishgpu (MMIO-наблюдатель), аппаратное ускорение.

### Дисплей
- [ФАКТ] elishdod: CM_PROB_DISABLED, версия не показана.
- [ГИПОТЕЗА] KMDOD отключён намеренно до починки GPU (нужен рабочий display pipeline) либо из-за конфликта с BasicDisplay.
- [ФАКТ] BasicDisplay и Integrated Monitor — phantom, т.е. активный минипорт дисплея в дереве отсутствует. [ГИПОТЕЗА] картинку сейчас держит UEFI GOP/framebuffer, а Windows-минипорт не загружен — проверить.

### Audio
- [ФАКТ] elishwav: CM_PROB_DISABLED, 1.0.26306.2108, oem20.inf.
- [ГИПОТЕЗА] Отключён на этапе bringup (конфликт / не финализирована топология CS35L41). Из-за этого AudioEndpoint'ы phantom.
- [ФАКТ] «Спальня» — phantom-устройство с русским именем; [ГИПОТЕЗА] остаточный профиль сопряжённого BT-устройства.

### BT
- [ФАКТ] Все BT-узлы phantom: радио (QCA_SHB\UART_H4_CHE), UART-транспорт QCOM2571/QcBluetooth, перечислители.
- [ГИПОТЕЗА] BT не энумерируется: UART-транспорт QCOM2571 не присутствует/не включён, либо радио выключено/прошивка не загружена. В контексте работа BT не подтверждена.

### USB
- [ФАКТ] QCOM0597 (Synopsys DRD) CM_PROB_DISABLED, UrsSynopsys 10.0.26100.1882, расширение qcursext.inf; QCOM258B — phantom.
- [ФАКТ] Контекст: USB-C работает. [ГИПОТЕЗА] Рабочий путь идёт через вторую реализацию контроллера (или тот же контроллер в другом экземпляре); отключённый экземпляр — дубль.

### NPU/ADSP
- [ФАКТ] AMSS_Child00/01: код 28, драйвер не привязан.
- [ГИПОТЕЗА] ADSP-дочерние узлы (DSP/вычислительный ускоритель) требуют отдельного драйвера (AMSS/RPC), которого нет в системе. Блокирует NPU/DSP-функции.

### PEP (qcpep)
- [ФАКТ] 9 устройств System Manager: код 31 (FAILED_ADD), Problem Status 0xC0000034 (STATUS_OBJECT_NAME_NOT_FOUND), qcpep 1.0.2140.0, oem6.inf.
- [ГИПОТЕЗА] PEP-драйвер не смог добавить устройства: не найден объект (ресурс/ключ/платформенные данные). Блокирует управление питанием (RPMh), сон, термометрию.

### Собственные elish-драйверы
- [ФАКТ] elishsleepst и elishtsens: код 10 (FAILED_START), Problem Status 0xC0000182 (STATUS_KEY_DELETED); elishgpu: 0xC0000059, в описании помечен «gated».
- [ГИПОТЕЗА] 0xC0000182 = удалённый ключ реестра: служебные ключи служб удалены/повреждены (возможно, побочный эффект правок SYSTEM/hive или чистки StartOverride). elishgpu «gated» — намеренно блокируется до подъёма GPU.
- Блокирует: диагностику сна/термометрии; elishgpu нужен для отладки GPU.

### 46 неизвестных ACPI
- [ФАКТ] Драйвер не привязан (pnputil не показывает Driver Name), код 28, 0xC0000490.
- [ГИПОТЕЗА] Платформенные узлы SoC (датчики, тактовые генераторы, регуляторы, шины), для которых нет INF. Большинство безвредны. Кластеры QCOM250A (x8), QCOM2512 (x3), QCOM2593 (x3) — проверить по ACPI-таблицам, не критичные ли это подсистемы.

### Прочее
- [ФАКТ] qcuart (COM1) CM_PROB_DISABLED; [ГИПОТЕЗА] отключён намеренно (отладочный UART не нужен) либо порт занят другой подсистемой.
- [ФАКТ] VolumeSnapshot x3, Microsoft Streaming x3, QDCMLIBRARY — phantom; [ГИПОТЕЗА] штатные гости (теневые копии, медиа-фильтры), вмешательства не требуют.

## (c) Зависимости-блокеры (кто кого блокирует)

```
qcpep (PEP) FAILED_ADD
   └─> управление питанием / RPMh не работает
        ├─> elishsleepst FAILED_START (статистика сна)
        └─> сон недоступен

QCDX (служба) Disabled
   └─> Adreno GPU DISABLED_SERVICE
        ├─> elishdod (KMDOD) DISABLED
        ├─> elishgpu (MMIO observer) FAILED_START / gated
        └─> нет аппаратного ускорения; дисплей без минипорта

elishwav DISABLED
   └─> AudioEndpoint'ы phantom (звука нет)

ADSP_Child00/01 FAILED_INSTALL
   └─> NPU/DSP недоступен
```

Ключевые цепочки: **qcpep → питание/сон** и **QCDX → GPU → дисплей**. Обе — фундамент для остального.

## (d) Топ-3 приоритета починки

1. **GPU: QCDX + elishdod.** Обоснование: без поднятия QCDX нет графики, отключён KMDOD, заблокирован elishgpu (ключевой инструмент отладки самого GPU). Наибольшее влияние на пользователя и на остальной bringup. Сначала чинить зависание CP на ME_INIT, затем Start=Manual.
2. **qcpep (PEP, 9 устройств).** Обоснование: FAILED_ADD 0xC0000034 — фундамент управления питанием; от него зависят сон, RPMh, термометрия. Без этого «сон» не поднять. Единая причина на 9 устройств, один драйвер oem6.inf.
3. **Собственные elish-драйверы (elishsleepst / elishtsens / elishgpu).** Обоснование: FAILED_START с 0xC0000182 (удалённый ключ) — вероятно, побочный эффект правок реестра, чинится дешево (восстановить служебные ключи/INF); elishgpu напрямую нужен для приоритета 1.

> Audio (elishwav) — следующий по важности: отключён, но драйвер на месте; включение простое.

## (e) Аномалии / что проверить

1. В дампе GPU назван **«Adreno 640»**, тогда как SM8250-AC (Snapdragon 870) оснащён Adreno 650. [ФАКТ] Проверить соответствие ACPI DEV_253A / описания INF — возможна путаница в идентификации или универсальный INF.
2. **«Спальня»** — phantom с русским именем; [ГИПОТЕЗА] остаток сопряжённого BT-устройства. Проверить список сопряжений.
3. **Дисплей без минипорта**: elishdod DISABLED, BasicDisplay/Integrated Monitor — phantom. Проверить, что реально держит картинку (UEFI GOP?). [ФАКТ] + [ГИПОТЕЗА]
4. **0xC0000182 (STATUS_KEY_DELETED)** у elishsleepst/elishtsens — признак повреждения/удаления служебных ключей. Сравнить с бэкапом SYSTEM.
5. **qcpep 0xC0000034** — проверить oem6.inf и платформенные данные PEP (возможно, не хватает ACPI _DEP/ресурсов).
6. **Два Synopsys USB-контроллера** (QCOM0597 disabled, QCOM258B phantom) — проверить, какой реально активен; не отключён ли рабочий.
7. **Семейство QCOM2518**: QCOX2518\D/E FAILED_INSTALL + QCOM2518\12 DISABLED + phantom — несогласованное состояние.
8. **153 phantom** раздувают число проблем; реальных — 65. Phantom в основном безвредны (USB/BT не подключены, теневые копии, медиа-фильтры).
9. **Камера** в проблемном списке отсутствует полностью — проверить, энумерируется ли она вообще.
10. **BT-радио полностью phantom** — проверить состояние QCOM2571/QcBluetooth (включён ли UART-транспорт).
11. TODO.md и STATUS.md отсутствуют; статус брался из START.md и `work/tasks/NEXT.md`.
