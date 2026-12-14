# D2 «acpi-qup» — правки DSDT (слой 1 фундамента)

Задача: `C:\elish-pc\work\dev\d2-acpi\` — три патча DSDT (p1, p1+p2, p1+p2+p3), ставятся по одному.
База: `data\xe\elish-gpu\next\elish-v8g-h1only-DSDT.aml` (sha1 `27a6b0c680cb04bd7ea7ee061ef52773ad2f6856`),
дизассемблирована в `work\mimo\acpi-cur\elish-v8g-h1only-DSDT.dsl` (далее CUR, копия `base-DSDT.dsl` в песочнице).

**Итог коротко:**

| Патч | Содержание | Статус |
|---|---|---|
| **p1** | `Name (_STA, Zero)` в **UR20** (0x00C94000) и **I2C8** (0x0089C000) | сделан → `d2-p1-DSDT.aml` |
| **p2** | + `Name (_STA, Zero)` в **I2C5** (0x00890000) и **SPI4** (0x0088C000) | сделан → `d2-p1p2-DSDT.aml` |
| **p3** | GLNK `_DEP = \_SB.IPCB` | **НЕ НУЖЕН** — см. раздел 3 (IPCB объявлен в SSDT_ELSHIPCC) |

> **⚠ ГЛАВНОЕ ОГРАНИЧЕНИЕ (см. раздел 5):** p1/p2 (кроме UR20) конфликтуют по имени `_STA` с уже
> загруженным `SSDT_ELSHI2C`, который сегодня сам прячет I2C5/I2C8/IC10/SPI4. **Деплой p1/p2 требует
> сопутствующей правки SSDT_ELSHI2C (удалить3 Scope-блока `_STA`)**, иначе возможен отказ загрузки
> SSDT и потеря усилителей (звука). Безопасный минимальный шаг — только UR20 (команда в разделе 6).

---

## 1. Что сделано (p1)

Метод: бинарный патч AML в стиле `data\xe\elish-acpi\patch_v7f.py` (PkgLength-арифметика + длина
таблицы + checksum), минимальный и обратимый. В начало TermList каждого Device вставлен объект
`Name (_STA, Zero)` (AML `08 5F 53 54 41 00`), PkgLength Device и вмещающего `Scope (\_SB)`
увеличены на 6 (кодировка не меняется), длина таблицы (offset 4) и checksum (offset 9) пересчитаны.
Скрипт: `patch_d2.py` (в песочнице), цепочка вложений проверена ассертом: ровно `\_SB_@0x24 → Device`,
поиск включающих пакетов с валидацией NameString и границ пакета.

**p1 = UR20 + I2C8** (см. ASL-дифф ниже, полный — `diff-p1.txt`):

* **UR20** — `Device (UR20)` CUR:64159-64180, `_CRS` MEM **0x00C94000**/IRQ 0x26B.
  **ФАКТ** — узла `qup_uart@/serial@0xc94000` в живом DT нет (перечень узлов live.dts:32988-34633);
  совпадает с ЖУРН:15 «UR20=0xC94000 тоже (не существует)» и аудитом found-acpi.report.md:18
  («наследие 8150 wrap2_s4»). HID уже замаскирован `QCOX2518` (patch_v7u) — qcuart не цепляется,
  но узел в PnP остаётся. `_STA=0` убирает его из перечисления.
* **I2C8** — `Device (I2C8)` CUR:64203-64224, `_CRS` MEM **0x0089C000**/IRQ 0x280.
  **ФАКТ** — ghost-base: узла `i2c@89c000` в DT нет (found-acpi.report.md:21); IRQ 0x280 = GSIV
  чужого SE 0x99C000 (live.dts:33388).

## 2. Что сделано (p2) и проверка «не нужны работающим устройствам»

**p1+p2 = p1 + I2C5 + SPI4** (полный дифф — `diff-p1p2.txt`):

* **I2C5** — `Device (I2C5)` CUR:64181-64203, `_CRS` MEM **0x00890000**/IRQ **0x27D**.
  **ФАКТ** — смешанная пара: 0x27D = GSIV SE 0x990000 (live.dts:33334), в DT у `i2c@890000`
  interrupts `<0x24a>` (GSIV 0x26A); CUR==REF — наследие эталона MTP8250 (found-acpi.report.md:19).
  **ФАКТ** — ЖУРН:19: «чистый v8b НЕ грузить, пока qci2c включён (SError в I2C5)».
* **SPI4** — `Device (SPI4)` CUR:64247-64266, `_CRS` MEM **0x0088C000**/IRQ **0x27C**.
  **ФАКТ** — 0x27C = GSIV SE 0x98C000 (live.dts:33227) — **тот же GSIV, что у I2C4 (шина усилителей)
  в SSDT_ELSHI2C** → живой SPI4 конфликтовал бы с прерыванием шины CS35L41.

Проверки зависимостей (все — **ФАКТ**, если не указано иное):

1. **Тач** — bit-bang, опросом: «INT GPIO39 мёртв → опрос» (found-acpi.report.md:20), SPI4 тачу не нужен.
2. **Усилители CS35L41** — свой SSDT ELSHI2C: `Device (I2C2)` MEM 0x00984000/GSIV 0x27A и
   `Device (I2C4)` MEM 0x0098C000/GSIV 0x27C (`ssdt-elshi2c-dis.dsl`, ЖУРН:19) — на I2C5/SPI4 не сидят.
3. **Ссылки в DSDT** (поиск по всему CUR):
   * I2C5 — только PEP-строка `"DEVICE", "\\_SB.I2C5"` (CUR:65960);
   * SPI4 — PEP-строка `"\\_SB.SPI4"` (CUR:66148) + GSB-дескриптор `\_SB.SPI4` в `_CRS` **AUDD**
     (CUR:66902, буфер `8E 23 00…` = GenericSerialBus ResourceSource);
   * UR20 — PEP-строка (CUR:65549); I2C8 — PEP-строка (CUR:66397).
   PEP-строки для выключенных устройств — прецедент уже есть в базе: URS1/SDC2 выключены
   (`_STA: Return(Zero)` CUR:94226-94245 по аудиту found-acpi.report.md:12; SDC2 Zero found-acpi:34),
   их PEP-записи на месте (CUR:39816, 42995, 46771) и системе не мешают. **ГИПОТЕЗА** — qcpep
   просто не находит отсутствующее устройство и пропускает конфиг.
4. **AUDD** живёт под `ADSP.SLM1.ADCM`, а у **SLM1 `Name (_STA, Zero)`** (CUR:66860) → поддерево
   не перечисляется, GSB-ссылка на `\_SB.SPI4` инертна. Звук идёт через свой стек:
   elishaud сидит на `ACPI\ELSH3541\0` (AMPT из SSDT_ELSHI2C) — ЖУРН:111,122,124.
5. **SSDT проекта**: байтовый поиск имён `UR20/I2C5/I2C8/SPI4` по всем SSDT оверлея
   (`SSDT_ELSHGPU/BT/HALL/PCIE/CPC/ELSHIPCC`) — не упоминают. **SSDT_ELSHI2C** упоминает все
   четыре (кроме UR20) — но именно чтобы их **выключить**, см. раздел 5.

## 3. p3: GLNK `_DEP = \_SB.IPCB` — НЕ НУЖЕН (ссылка не битая)

Задача: если IPCB объявлен в SSDT — p3 не нужен. Так и есть.

* **ФАКТ** — `data\xe\elish-audio\ipcc\SSDT_ELSHIPCC.asl:19-40`: `Scope (\_SB) { Device (IPCB)
  { Name (_HID, "ELSH0408") … Method (_STA) { Return (0x0F) } … } }`.
* **ФАКТ** — тот же SSDT входит в оверлей сборки UEFI: `mu-elish-overlay.tgz →
  Silicium-ACPI/Platforms/Xiaomi/elish/SSDT_ELSHIPCC.aml` (sha1 `33e0f96faaf5977858665fa3ac5ab17d363e220d`);
  извлечён и дизассемблирован — `ssdt-ipcc-dis.dsl`: `Device (IPCB)`, `_HID "ELSH0408"`, `_STA=0x0F`.
* **ФАКТ** — в DSDT `IPCB` только `External (_SB_.IPCB, UnknownObj)` (base-DSDT.dsl:23);
  у GLNK (CUR:90494-90498) `_DEP = Package (One) { \_SB.IPCB }`. Замена `RPEN→IPCB` сделана
  **намеренно** скриптом `data\xe\elish-audio\ipcc\patch_dsdt_ipcc.py --glnk-dep`
  (PLAN-IPCC.md:88,109,161: «с `--glnk-dep` GLNK стартует только после elishipcc»,
  «порядок RPEN -> IPCB -> GLNK сохраняется»).

Вывод: при загруженном SSDT_ELSHIPCC путь `\_SB.IPCB` резолвится, дёргать GLNK не надо.
**p1+p2+p3 = p1+p2 байт-в-байт** — третий файл не выпускается, чтобы не плодить идентичные копии.

## 4. Diff в ASL и валидация

Патчи — бинарные; ASL-дифф получен дизассемблированием выходов iasl и сверкой с базой
(`git diff --no-index`, файлы `diff-p1.txt` / `diff-p1p2.txt`). Суть диффа p1+p2 (по одному
`+`-блоку на устройство; в p1 только UR20 и I2C8):

```diff
         Device (UR20)
         {
+            Name (_STA, Zero)  // _STA: Status
             Name (_HID, "QCOX2518")  // _HID: Hardware ID
…
         Device (I2C5)
         {
+            Name (_STA, Zero)  // _STA: Status
             Name (_HID, "QCOM2511")  // _HID: Hardware ID
…
         Device (I2C8)
         {
+            Name (_STA, Zero)  // _STA: Status
             Name (_HID, "QCOM2511")  // _HID: Hardware ID
…
         Device (SPI4)
         {
+            Name (_STA, Zero)  // _STA: Status
             Name (_HID, "QCOM250F")  // _HID: Hardware ID
```

Всё остальное в диффе — только шапка комментария (`Length`/`Checksum`/имя файла). Иных отличий нет.

**Валидация iasl (20260408, `C:\elish-pc\tools\dl\iaslzip\iasl.exe`):**

1. `iasl -d` обоих выходов — «Parsing completed», ошибок нет; дизассемблирование сходится
   ровно до4 добавленных строк (см. диффы).
2. Контрольная компиляция дизассемблированного ASL: **9 ошибок — но они же и на БАЗОВОМ DSL**,
   т.е. предсуществующие для round-trip квалькомовского DSDT (список идентичен base = p1 = p1p2,
   `Compare-Object` пустой; файлы `rt-*-errors.txt`):
   `_DEP: found String`, `_CLS: found Integer, Package required`, 6× `\_SB.QPPX.PMON/PMDR/MPON`
   не существует, `Device object requires a _HID or _ADR`.
   **ФАКТ** — «компиляция iasl без ошибок» на этом базисе недостижима без посторонних правок
   (правки вне ТЗ не делались). **ФАКТ** — патчи не добавляют ни одной новой ошибки/предупреждения.
3. Форс-компиляция (`iasl -f`) как доп. сверка счётчиков: base → 428840 байт / 1901 named objects;
   p1 → 428852 (+12 = 2×6 байт) / 1903 (+2 = два `_STA`); p1p2 → 428864 (+24) / 1905 (+4).
   Совпадает с ожиданием точно.
4. Длина в заголовке == размеру файла, checksum таблицы = 0 (проверено скриптом).

## 5. Риски

1. **⚠ Коллизия `_STA` с SSDT_ELSHI2C — блокирующий риск деплоя.**
   * **ФАКТ** — `SSDT_ELSHI2C` (олверлей сборки, sha1 `d598f24dc485642d5d76c0e899158668369a6191`;
     `ssdt-elshi2c-dis.dsl`) содержит `Scope (\_SB.I2C5|I2C8|IC10|SPI4) { Method (_STA) { Return (Zero) } }`
     — т.е. **уже сегодня прячет** I2C5/I2C8/IC10/SPI4 (ЖУРН:19: «спрятаны I2C5/I2C8/IC10/SPI4»).
   * **ФАКТ** — в базовом DSDT у этих устройств `_STA` **нет** (только `_HID/_SUB/_UID/_DEP/_CCA/_CRS`),
     поэтому SSDT-метод занимает свободное имя и конфликта нет.
   * **ГИПОТЕЗА (высокая уверенность)** — после p1/p2 в DSDT появится `Name (_STA, Zero)` в
     `\_SB.I2C5/I2C8/SPI4`, и загрузка SSDT_ELSHI2C наткнётся на существующее имя
     (`AE_ALREADY_EXISTS`). В зависимости от реализации Windows это либо пропуск одного объекта
     с ошибкой в ACPI-логе, либо отказ всего SSDT → пропадут `I2C2/I2C4/AMPT` → **пропадёт звук**
     (elishaud привязан к `ACPI\ELSH3541\0`, ЖУРН:111).
   * **Требование:** деплоить p1/p2 **только вместе** с SSDT_ELSHI2C без трёх Scope-блоков
     `_STA` (I2C5, I2C8, SPI4). Блок `IC10._STA` из SSDT можно оставить (в DSDT у IC10 `_STA`
     не появляется, конфликта нет) — он и дальше будет прятать IC10 (0x00A84000, вне ТЗ).
2. PEP-конфиги `"\\_SB.I2C5/SPI4/UR20/I2C8"` остаются в DSDT — прецедент URS1/SDC2 (выключены,
   PEP-строки живы) говорит, что это безопасно; **ГИПОТЕЗА** — qcpep их пропускает.
3. AUDD `_CRS` ссылается на `\_SB.SPI4` (GSB) — при выключенном SPI4 ресурс не резолвится.
   Сейчас неважно (SLM1=`_STA 0`, AUDD не перечисляется), но при будущем оживлении SLM1 `_CRS`
   надо переписать под реальную шину.
4. Устройства исчезают из PnP безвозвратно для этого образа — при необходимости вернуть
   (например, qcuart на UR20) драйверистам понадобится откат/правка `_STA`.
5. База явно назначена задачей (v8g-h1only, sha1 `27a6b0c6…`). **ФАКТ** — в оверлее
   `mu-elish-overlay.tgz` лежит `Silicium-ACPI/Platforms/Xiaomi/elish/DSDT.aml` с другим sha1
   `0315ea038da78edb4afcb69951868a7c038cc515` (тот же размер 436197, та же шапка — другая
   ревизия бинарных патчей, вероятно v7x-эпоха). **ГИПОТЕЗА** — актуальная база сборки v8g
   берётся из `data\xe\elish-gpu\next\`. Перед сборкой образа координатор кладёт `d2-*.aml`
   как `DSDT.aml` в рабочее дерево Silicium-ACPI.

## 6. Выходные файлы и sha1

| Файл | Назначение | sha1 |
|---|---|---|
| `base-DSDT.aml` | копия базы (вход) | `27a6b0c680cb04bd7ea7ee061ef52773ad2f6856` (== оригинал) |
| **`d2-p1-DSDT.aml`** | **патч p1 (UR20+I2C8)** | `ce107d2b7f27a2e3b39590a010df1abe36b51b3d` |
| **`d2-p1p2-DSDT.aml`** | **патч p1+p2 (+I2C5+SPI4)** | `7c405c288385ed247f1c276630eaef1807ca9bff` |
| `patch_d2.py` | скрипт патча (воспроизводимость) | `7cece258c450c772bcea27308a444688938adaa6` |
| `diff-p1.txt` | полный ASL-дифф p1 vs база | `fd32b4fcf6aa5a7ac2462bb2e0d6a13a96f22ac3` |
| `diff-p1p2.txt` | полный ASL-дифф p1+p2 vs база | `79278098040f97318c2308bc3d70662bc0b2aa95` |
| `base-DSDT.dsl`, `d2-p1-dis.dsl`, `d2-p1p2-dis.dsl` | дизассемблирования | — |
| `rt-base-errors.txt`, `rt-p1-errors.txt`, `rt-p1p2-errors.txt` | списки 9 предсуществующих ошибок iasl | — |
| `fc-base/p1/p1p2.aml` | выходы форс-компиляции (только сверка счётчиков, не для деплоя) | — |
| `ssdt-ipcc-dis.dsl` | док-во p3 (IPCB в SSDT из оверлея) | — |
| `ssdt-elshi2c-dis.dsl` | док-во риска 1 (Scope-_STA в ELSHI2C) | — |

Размеры: base 436197 → p1 436209 (+12) → p1+p2 436221 (+24). PkgLength-кодировки не менялись.

**Вариант «только UR20» (нулевой риск коллизии)** — та же база, одна команда:

```
python patch_d2.py base-DSDT.aml d2-p0-ur20-DSDT.aml UR20
```

## 7. Как проверить на планшете

Деплой (только координатор): подставить `d2-p1-DSDT.aml` (или `d2-p1p2-DSDT.aml`) вместо
`Silicium-ACPI/Platforms/Xiaomi/elish/DSDT.aml` в дерево сборки, собрать образ, `fastboot boot`
(не прошивать!), **первый запуск — под kd**. Для p1/p2 — одновременно выпустить SSDT_ELSHI2C
без трёх Scope-блоков `_STA` (риск 1), иначе ждать потери звука.

В Windows (PowerShell):

```powershell
Get-PnpDevice | Where-Object InstanceId -match 'QCOX2518|QCOM2511|QCOM250F' |
  Format-Table InstanceId, Status, FriendlyName -AutoSize
```

Ожидания:

| Узел | HID / _UID | До (база) | После p1 | После p1+p2 |
|---|---|---|---|---|
| UR20 | QCOX2518 / 0x14 | есть (Status OK/Unknown) | **нет** | нет |
| I2C8 | QCOM2511 / 8 | есть* | **нет** | нет |
| I2C5 | QCOM2511 / 5 | есть* | есть* | **нет** |
| SPI4 | QCOM250F / 4 | есть* | есть* | **нет** |

\* **ФАКТ/ГИПОТЕЗА** — при загруженном текущем SSDT_ELSHI2C эти трое **уже могут отсутствовать**
(он их прячет) — тогда видимое изменение даст только UR20, а «нет» в колонках p1/p2 ожидается
в любом случае. Сверить до/после обязательно.

Дополнительно: «всё остальное — без изменений» — сравнить полные списки
`Get-PnpDevice | Sort-Object InstanceId` до/после (расхождения только по4 строками выше);
в журнале событий нет ACPI-ошибок загрузки таблиц (`Get-WinEvent -LogName System`); звук работает
(AMPT/ELSH3541 на месте, elishaud стартует); SError/hang по qci2c/qcuart отсутствуют
(контроль по kd/отсутствию ребутов).

## 8. Как откатить

1. Загрузить прежний образ (`Mu-elish-v8g-h1only-zf0-resi14.img`, как и любая «одна правка — одна
   загрузка»); ничего не прошивается, откат мгновенный.
2. Или вернуть базовый DSDT: `base-DSDT.aml` (sha1 `27a6b0c6…`) / оригинал
   `data\xe\elish-gpu\next\elish-v8g-h1only-DSDT.aml` — байт-в-байт.
3. Если p1/p2 уже в новом образе, а SSDT_ELSHI2C ещё не обновлён и звук пропал — немедленно
   откатить образ (риск 1) и не повторять деплой без компаньона.

## 9. Что не сделано

* **p3** — не нужен (раздел 3); третий .aml не выпускал (p1+p2+p3 идентичен p1+p2).
* **SSDT_ELSHI2C** не правил — это отдельная задача сборки/деплоя (координатор); в разделе 5
  описано, какие именно3 Scope-блока надо удалить. Исходники в `data\` не менялись.
* **IC10** (0x00A84000, тоже ghost, скрыт SSDT) — вне ТЗ (задача назвала только UR20/I2C8/I2C5/SPI4).
* **UARD/UR14** (та же маска HID QCOX2518) — вне ТЗ.
* **GLNK IRQ 421↔380 remap** — вне ТЗ D2 (блок PEP/GLNK).
* Сборка образа UEFI (`build_uefi.py`, Mu-Silicium), деплой, подпись, kd — только координатор.
* Предсуществующие 9 ошибок iasl-компиляции round-trip DSL не трогал (вне ТЗ).

## 10. Справочник фактов (пути)

* CUR = `work\mimo\acpi-cur\elish-v8g-h1only-DSDT.dsl` (копия `base-DSDT.dsl`):
  UR20:64159, I2C5:64181, I2C8:64203, SPI4:64247; PEP-строки UR20:65549, I2C5:65960, SPI4:66148,
  I2C8:66397; AUDD._CRS GSB `\_SB.SPI4`:66902; SLM1 `Name(_STA,Zero)`:66860;
  External IPCB:23; GLNK:90494 (`_DEP \_SB.IPCB`:90498).
* Аудит: `work\mimo\found-acpi.report.md` (таблица, строки 18-21, 33-34, 43-44).
* Журнал: `docs\memory\project-elish-mu-silicium.md` (:15 UR20-ghost, :19 спрятаны I2C5/I2C8/IC10/SPI4
  + SError qci2c + ELSHI2C-базы, :111/:122/:124 elishaud/AMPT/звук).
* IPCC: `data\xe\elish-audio\ipcc\PLAN-IPCC.md:88,109,161`, `SSDT_ELSHIPCC.asl:19-40`.
* Эталон: `data\xe\elish-gpu\ref\acpi_oem_qcom_common\8250\src\DSDT_8250_MTP.dsl` (сверка аудита;
  сам патч — на CUR, CUR==REF по этим устройствам, found-acpi.report.md:18-21).
* Стиль патчей: `data\xe\elish-acpi\patch_v7f.py` (PkgLength-walk), `patch_v7u.py` (поиск Device).
