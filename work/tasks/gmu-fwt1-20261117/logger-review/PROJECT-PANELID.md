# Project-Silicium PanelId и наша K81: отдельный UEFI→Windows путь

**Находка применима к handoff UEFI/Windows и заслуживает отдельного узкого A/B, но не является установленным исправлением HFI.** У нашей конкретной DisplayDxe значение K81 CSOT привязано к enum **0x2e**, а не nabu0x25. XML в ACPI PCFG и XML UEFI разбирают разные парсеры; изменение только PCFG не равнозначно исправлению handoff.

Устройство, XML, UEFI и пакеты не менялись. Проверены локальные отчёты и точные бинарники; первичный GitHub PR прочитан через GitHub connector.

## Что говорит первоисточник

[Device-Binaries PR136 — nabu: Add PanelId in panel xmls](https://github.com/Project-Silicium/Device-Binaries/pull/136), merged3февраля2025, merge commit `d4df8a0c04f68bda373115a5a0fe442cac4d7b94`. Он добавляет ровно два XML-тега: K82_42_02_0a→0x25, K82_36_02_0b→0x26. Причина по автору — совместимость DisplayDxe с Windows GPU drivers; в checklist отмечен тест. PR не относится к K81, не описывает HFI и не доказывает пригодность этих чисел для другого бинарника DisplayDxe.

Текущее [Mu-Silicium .gitmodules](https://github.com/Project-Silicium/Mu-Silicium/blob/main/.gitmodules) подключает Device-Binaries как Binaries. Но upstream Device-Binaries root не содержит elish; наличие исправления nabu не означает, что наша локальная K81 XML уже обновлена автоматически.

## Это уже было частично обнаружено 14 ноября

- `display-scout-20261114/acpi/xmlcmp-K81-K82.txt`: K81 PanelId absent, K82 tags25/26.
- `uefi/01-hal-select-and-cphy-flag.txt`: PanelId есть только среди UEFI-тегов, отсутствует среди qcdx PCFG-тегов.
- `uefi/tags-uefi.txt`: descriptor@40586, numeric type2, destination4a18c, size4.
- `uefi/05-exitboot-and-uefidisplayinfo.txt`: связывает panel+5ec с UEFIDisplayInfo, но использование Windows и точные offsets оставались не разобраны.

Следовательно, отсутствие тега уже видели, но цепь не была доведена до конкретного K81 enum и фактического consumer в p1x. Настоящая проверка дополняет эту цепь; она не доказывает уже выполненного исправления.

## Парсер1: DisplayDxe и экспорт переменной

Проверен **DisplayDxe.efi SHA1 177db11876ad333ba70a59ac5e7893f82bda14d4** из `data/xe/elish-src/Binaries/elish/QcomPkg/Drivers/DisplayDxe/`. Указанные адреса — RVA, совпадающие здесь с file offsets для рассматриваемых секций.

Descriptor `PanelId`@40586: inline name `PanelId\0`, type2, dest4a18c, size4. База структуры панели49ba0, поэтому destination=panel+5ec. `PanelName` — другой тег/строка, не замена PanelId.

Builder UEFIDisplayInfo@1be64 сначала вызывает PlatformConfig9d50 с operation6 и outputsp+90. Его switch-case query6@a108 копирует0x90 байт из global44770+78. Поэтому fallback `[sp+b0]` в builder — field20 скопированной структуры, т.е. global44770+98.

Для primary:

```text
1bfac ldr  w8,[panel,#5ec]
1bfb0 cmp  w8,#0
1bfb4 csel w4,w2,w8,eq       ; w2=[sp+b0], fallback если XML PanelId=0
1bfbc stp  w4,w3,[sp,#38]    ; block base=sp+10
```

**Точный primary PanelId offset в 0x78-байтовом блоке —0x28**, flags рядом0x2c. Для secondary store@1bfe8 вsp+60 даёт PanelId offset0x50, flags0x54. Записи@1bfec на block+30/+58 относятся к другому полю. Это уточняет неточную формулировку прежнего отчёта «PanelId в блоке+30/+58».

SetVariable@1bb50 использует имяUEFIDisplayInfo, GOP GUID9042A9DE-23DC-4A38-96FB-7ADED080516A, attrs6 и size78. Отсутствующий XML PanelId **не гарантирует экспорт нуля**: работает fallback. Его фактическое значение в текущей загрузке не снималось.

Fallback field+98 также не следует автоматически отождествлять с selected panel enum+120. Например кодaebc–aedc собирает packed значение из байтов другой структуры и пишет его в+98; branchK81@a70c отдельно пишет enum в+120. Эти две сущности нужно измерять раздельно.

## Реальное число K81 из нашего shipped-артефакта

Это не догадка по имени панели и не перенос nabu25:

| enum | Строка XML по таблице нашей DisplayDxe |
|---|---|
| 0x2e | Panel_K81_42_02_0a_dualdsi_cphy_lcd_vid.xml |
| 0x2f | Panel_K81_35_02_0b_dualdsi_cphy_lcd_vid.xml |
| 0x25 /0x26 | отдельные K82 entries этой же таблицы |

Таблица начинается3e580, stride48. Row46@3f270 содержит `{enum2e, guidptr3e510, xmlptr3093e, ...}`; по3093e находится полное имя K81_42_02_0a. Row47@3f2b8 содержит enum2f и xmlptr3096a для K81_35_02_0b.

Ветвь выбора CSOT@a6fc делает `mov w0,#2e`, store@a70c вselected+120 и логирует `DisplayDxe: MDPPLATFORM_PANEL_K81_CSOT_NT36523_LCD_VIDEO`. Соседняя K81-ветвь@ac9c хранит2f. Таким образом, **0x2e обоснован как enum-кандидат именно для нашей K81_42_02_0a и этого DisplayDxe**. Это не аппаратный DCS ID42/02/0a и не GPIO LCD selector1; смешивать эти идентификаторы нельзя.

Полной опубликованной C-enum декларации для K81 в просмотренном upstream Mu-Silicium не найдено; основание здесь — проверенные shipped bytes и таблица, а не восстановленное исходное имя C-type. Не переносить числа на другой DisplayDxe без проверки его таблицы.

## Парсер2: qcdx PCFG и отдельное чтение handoff

`data/xe/elish-gpu/panel/elish_k81_42_02_0a.xml` используется как PCFG-представление панели; старый scout подтвердил равенство его копиям в DSDT. Это отдельный канал от UEFI RawFiles.

270 записей qcdx tag table в `qcdx-panel-tags.txt` не включают PanelId. Свежий поиск по всему **p1x unsigned SHA2569a261773186e662603fb1478be184de0dee5418571c00edf02a55b2f9a6020ce** также не нашёл ASCII/UTF16 literal `PanelId`; UEFI descriptor есть. Нельзя объявлять, что добавление PanelId в PCFG заполняет то же поле Windows parser.

Однако Windows действительно читает **UEFIDisplayInfo** другим кодом. Точные ссылки p1x: строкаRVA148780→d3dd0 и строкаRVA3433f8→29ec58. После успешного firmware-variable query вd3e00 проверяется размер78. Query output buffer=sp+28; `d3e1c ldr w8,[sp,#50]` читает **buffer+28**, тот самый primary PanelId. `d3e30 stp w8,w8,[x11]` сохраняет значение в два global-поля. Это прямое потребление handoff-значения, а не вывод только из наличия строки.

Таким образом, PR136 и наш бинарный путь согласуются: тег нужен в том XML, который читает DisplayDxe, после чего экспортированную identity видит Windows. Это не доказательство влияния конкретного значения на текущий HFI/TDR.

## Что практически делать следующим

1. На разрешённой служебной загрузке сохранить сырые0x78 байт UEFIDisplayInfo и сопоставить primary PanelId@28 с выбранной K81. Это read-only измерение; его в данной задаче не выполняли. Одновременно доказать, что в загруженном UEFI действительно тот DisplayDxe и тот K81 RawFile, которые разобраны здесь.
2. Если экспорт не равен ожидаемому enum2e, подготовить **отдельный UEFI-only identity кандидат** с `<PanelId>0x2e</PanelId>` в K81_42_02_0a UEFI RawFile, без изменения PCFG/таймингов/DSI-последовательности одновременно. Для другой физической K81_35_02_0b число другое. Нужны перепаковка/сверка состава и независимая проверка до запуска.
3. Метрики A/B: UEFIDisplayInfo old/new, путь первичного дисплея/цели Windows, реальный вывод, смена режима, поведение после reset. Если baseline уже экспортирует2e, добавление XMLтега может не менять handoff, и называть это исправлением нельзя.
4. Не ожидать от identity-тега появления отсутствующего C-PHY HAL в донорском Windows qcdx. Scout показал отдельную проблему: UEFI программирует C-PHY, а Windows HAL после reset умеет лишь D-PHY для этого набора. Identity и сохранение/восстановление PHY — разные ветви.

Это конкретная потенциальная польза для display handoff при работе над полным функционалом устройства, но не замена native Adreno650 driver и не основание отклонять уже наблюдаемый HFI-блокер.

Воспроизводимые сырые доказательства: `logger-review/audit_panelid.py`, `panelid-raw.txt`. Скрипт pin-ит оба входных hash и проверяет descriptorPanelId и K81табличные строки; он только читает бинарники и пишет отчёт в logger-review.
