# chg-probe2 — ChgDump-проба зарядника на исходнике установленной сборки elishbat

Задача: (1) установить, какой исходник соответствует установленному `elishbat.sys` sha1 `438E1532...`;
(2) наложить ТОЛЬКО изменения пробы ChgDump (без pwr-изменений) на этот исходник и собрать
`out\elishbat-chgprobe2.unsigned.sys`; (3) отчёт с diff, доказательством read-only SPMI, sha1 и логом.

Песочница: `C:\elish-pc\work\dev\chg-probe2\`. Оригиналы не изменялись (см. «Нетронутые оригиналы»).

---

## 1. Какой исходник = установленная сборка 438E1532

### Кандидаты (SHA1)

| Файл | SHA1 | Размер |
|---|---|---|
| `data\share\src\elishbat\elishbat.c.pre-pwr` | `24FFFE5F719684BF54D8B689218AEA293C9575EC` | 20355 |
| `data\xe\elish-release\elish-drivers-1.1\src\elishbat\elishbat.c` | `24FFFE5F...` (идентичен) | 20355 |
| `data\xe\elish-wifi\elishbat\elishbat.c` | `24FFFE5F...` (идентичен) | 20355 |
| `data\xe\elish-windows\drivers\elishbat\elishbat.c` | `24FFFE5F...` (идентичен) | 20355 |
| git `data\xe\elish-windows` commit `014ce65:drivers/elishbat/elishbat.c` | `24FFFE5F...` (идентичен) | 20355 |
| `data\share\src\elishbat\elishbat.c` (версия «pwr») | `761916E6ED8F01EE583959ED2ECC82662CBACB51` | 22669 |

Установленный бинарь (все 4 копии идентичны): `data\share\elishbat.sys`,
`data\xe\elish-windows\blobs\built\elishbat.sys`, `data\xe\elish-release\elish-drivers-1.1\battery\elishbat.sys`,
`data\xe\elish-wifi\elishbat.sys` — sha1 **`438E1532A8852D8D0A7D329F161870C2F7840BFE`**, 13568 байт (подписанный).

В git-истории `data\xe\elish-windows` один коммит (`014ce65`), и в нём тот же исходник `24FFFE5F...`.
Других исходников elishbat в `C:\elish-pc\data` нет (поиск `elishbat*` рекурсивно; см. также
`data\xe\elish-power\out\elishbat-pwr.sys` sha1 `40C08746...` — это бинарь pwr-версии, не исходник).

### Метод

Собрать `elishbat.c.pre-pwr` тем же рецептом (`src/build.sh`: clang-cl `--target=aarch64-pc-windows-msvc`
`/c /kernel /GS- /O2 /Zl /W3 /Gy` + `lld-link /DRIVER /SUBSYSTEM:NATIVE,10.0 /TSAWARE:NO /ENTRY:DriverEntry
/MACHINE:ARM64 /NODEFAULTLIB /RELEASE /OPT:REF`, WDK/SDK 10.0.28000) — без подписи (подпись запрещена
агенту; сравнение секций подпись не учитывает). Сравнить с `438E1532` по секциям .text/.rdata/.data
(а также .pdata/.reloc) через pefile: полное побайтовое равенство raw-данных секций;
TimeDateStamp/CheckSum/каталог безопасности (подпись)/debug-dir игнорируются.

Артефакт: `out\elishbat-prepwr.unsigned.sys` (11264 байт; меньше исходного 13568 из-за отсутствия
таблицы сертификатов ~2.3 КБ).

### Результат: **ФАКТ — `elishbat.c.pre-pwr` (sha1 `24FFFE5F...`) и есть исходник установленной сборки 438E1532**

```
A = out\elishbat-prepwr.unsigned.sys   (сборка elishbat.c.pre-pwr)
B = data\share\elishbat.sys            (установленный, sha1 438E1532)
A TimeDateStamp=0x6aeca0fa CheckSum=0x7a2b   (свежая сборка — как и ожидалось отличаются)
B TimeDateStamp=0x6ae6eae5 CheckSum=0x6ab4
[.data]  len A=0    B=0    MATCH  sha1=da39a3ee5e6b (обе пустые)
[.pdata] len A=512  B=512  MATCH  sha1=61e341eb0cd5
[.rdata] len A=2048 B=2048 MATCH  sha1=835ccd1157e5
[.reloc] len A=512  B=512  MATCH  sha1=883e324b888a
[.text]  len A=7168 B=7168 MATCH  sha1=7cb1a8570daa
SECTIONS ALL MATCH
```

Все секции идентичны байт-в-байт. Степень совпадения — полная (100% raw-байт секций);
отличия файла — только TimeDateStamp, CheckSum и хвост подписи (osslsigncode).

**Контроль метода** (ГИПОТЕЗА «pwr-версия не совпадёт» подтверждена — это ФАКТ):
`data\xe\elish-power\out\elishbat-pwr.sys` (сборка pwr-исходника, sha1 `40C08746...`) против 438E1532:
`.text` 7680≠7168, `.rdata` 1215 отличающихся байт, `.pdata` 58 — `SECTIONS DIFFER`.
Значит, секционное сравнение различает версии, а совпадение pre-pwr — не ложное.

Поскольку все 4 копии исходника и git-версия байт-в-байт равны `elishbat.c.pre-pwr`, любая из них —
тот же исходник; канонически берём `data\share\src\elishbat\elishbat.c.pre-pwr` (копия в песочнице:
`src\elishbat.c`, sha1 до правок `24FFFE5F...`).

---

## 2. Наложение ТОЛЬКО ChgDump (без pwr-изменений)

pwr-изменения (НЕ накладывались; их можно увидеть в diff `elishbat.c.pre-pwr` → `elishbat.c` pwr-версии):
поле `BUS.Err`, лимит BbSclHigh 200 мс, отказ от KeRaiseIrql в ReadWord, поля `DispOff`/`PwrCb`,
`PoRegisterPowerSettingCallback` (GUID_CONSOLE_DISPLAY_STATE), пропуск опроса при выключенном дисплее.

Наложены только части пробы ChgDump из `chg-probe\diffs\elishbat.c.diff` (7 мест):

1. `src\elishbat.c:16-17` — `#define CHG_DUMP_MAX 12`, `#define CHG_DUMP_GAP 5`.
2. `src\elishbat.c:55-57` — поля EXT `ChgDump`, `ChgDumpN`, `ChgDumpLast` (после `Started`; DispOff/PwrCb не тронуты — их в этой версии нет).
3. `src\elishbat.c:91-117` — `RegGet()` / `RegSetVal()` (чтение/запись диагностики в тот же ключ реестра, что Guard).
4. `src\elishbat.c:187-205` — `SpmiReadSt()` (как SpmiRead + опциональный вывод статуса `StOut`) + `SpmiRead()` обёртка.
5. `src\elishbat.c:363-409` — `ChgName()`, `ChgDumpPass()` (27 регистров SMB5/PM8150B), `ChgDumpPoll()` (лимит 12 проходов, пауза 5 с, имена ChgR_XXXX, ChgDumpN, ChgDumpT).
6. `src\elishbat.c:418` — вызов `ChgDumpPoll(E)` в `PollWork` после `Refresh`.
7. `src\elishbat.c:477-479` — инициализация `E->ChgDump = RegGet(L"ChgDump", 0)` и счётчиков в `Start`.

Unified diff исходник→проба: **`diffs\elishbat.c.diff`** (94 добавленных строки, 1 замена SpmiRead→SpmiReadSt+обёртка).
Состав diff — только перечисленные 7 ChgDump-частей; pwr-маркеров в diff нет (проверка grep:
`DispOff|PwrCb|kDispGuid|PoRegister|PoUnregister|B->Err|KeRaiseIrql|KeLowerIrql` — в diff 0 совпадений;
`KeRaiseIrql/KeLowerIrql` в самом исходнике остались на месте — т.е. pwr-правка ReadWord НЕ применена).

### Сборка

`src\build-chg.sh` (тот же рецепт, что `src\build.sh`, без подписи) →
**`out\elishbat-chgprobe2.unsigned.sys`**. Лог сборки: **`out\build-compile.log`**.
Результат: линковка успешна, ошибок нет; 17 warnings — все из заголовков WDK (intrin_type/visibility/
no_init_all/forward enum), своих предупреждений нет. Полный флаговый набор — в `src\build-chg.sh`.

---

## 3. Доказательство «только чтение SPMI»

1. **Opcode.** Единственная запись в регион SPMI observer (`E->SpObs`) во всём исходнике —
   `O[0] = (1u << 27) | ((Addr & 0xFF) << 4)` (`src\elishbat.c:192`). Это формат EXT_READL (чтение 1 байта):
   бит 27 = 1 — read; в поле команды нет write-опкодов (EXT_WRITE* имеют бит 27 = 0 и поле данных).
   Остальные обращения к observer — чтения статуса/данных (`O[2]`, `O[6]`, строки 193/196).
   Обращение к SPMI core (`SpCore`) — только чтение mapping-таблицы APID (`*(SpCore+0x900+4A)`, строка 207).
2. **ChgDumpPass** (`src\elishbat.c:370-393`) только вызывает `SpmiReadSt` (чтение) и `RegSetVal` (запись
   в реестр Windows, не в PMIC). Список адресов (0x1006…0x1653) — регистры статуса SMB5 (PM8150B, SID2),
   чтение безопасно; запись в PMIC отсутствует физически — ни одного write-опкода.
3. **Реестр** — побочный канал диагностики: ChgR_XXXX (байт регистра или 0xFFFF / 0xFFFF0000|St),
   ChgDumpN (счётчик), ChgDumpT (время прохода). Записи — только в служебный ключ драйвера (где Guard).

Т.о. проба выполняет только чтение SID2 через SPMI observer; запись в PMIC невозможна существующим кодом.

---

## 4. SHA1 артефактов

| Артефакт | SHA1 | Размер |
|---|---|---|
| `out\elishbat-chgprobe2.unsigned.sys` | `56CAFD8BA437646A733628F2F2F07FC5DB771045` | 12800 |
| `out\elishbat-prepwr.unsigned.sys` (baseline, = 438E1532 по секциям) | `38B0201AAD20C31EAFEABA60638B24ECBA42F107` | 11264 |
| `src\elishbat.c` (pre-pwr + ChgDump, исходник пробы) | `8F4808EFAE21A9FE85E0E13895D247A7FA57F0EE` | 24856 |
| `diffs\elishbat.c.diff` | — | 156 строк |

Для сверки: `python out\pe_cmp.py <A.sys> <B.sys>` — секционное сравнение (pefile).

## 5. Как тестировать на устройстве

1. Координатор: подписать `elishbat-chgprobe2.unsigned.sys` (цепочка nvtbb-cert2) → `elishbat.sys`.
2. Заменить установленный драйвер (rename + grant на папку), перезагрузиться (одна правка на одну загрузку, kd под рукой).
3. Включить пробу: в ключе службы elishbat (тот же, где Guard) создать/выставить DWORD **ChgDump=1**
   (по умолчанию 0 — драйвер ведёт себя как исходный 438E1532). Перезапустить устройство/драйвер.
4. После опросов (пауза ≥5 с между проходами, не более 12 проходов) читать в том же ключе:
   `ChgDumpN` (сколько проходов), `ChgDumpT` (время последнего), `ChgR_1006`…`ChgR_1653` (27 регистров SMB5;
   0xFFFF — APID не найден, 0xFFFF0000|St — ошибка статуса SPMI, иначе байт регистра).
5. Когда ChgDumpN достигнет 12, драйвер сам выставит ChgDump=0 и прекратит чтения.

## 6. Риски

- Драйвер тянет сборку исходника 438E1532 (без pwr-фиксов bitbang-I2C/DispOff) — т.е. на планшете
  останется прежнее поведение I2C/опроса, плюс проба. Если ожидается pwr-поведение — это не та ветка.
- ChgDump стартует только при ChgDump=1; при отсутствии/0 изменений в поведении нет (ГИПОТЕЗА: diff
  init-кода пишет лишь поля структуры, ветка ChgDumpPoll выходит сразу).
- Чтение 27 регистров SID2 в таймере: пауза 5 с, лимит 12 проходов; риск для PMIC минимален (read-only),
  но под kd — по правилам проекта (первая загрузка нового драйвера — под kd).
- Сравнение секций не покрывает возможные различия вне секций (заголовки/каталоги) — они как раз
  ожидаемо отличаются (время сборки, подпись).

## 7. Нетронутые оригиналы

`data\share\src\elishbat\*`, `data\share\elishbat.sys`, `data\xe\...` — только чтение (hash-контроль
обёрткой до/после, `originals untouched`). Правки только в `C:\elish-pc\work\dev\chg-probe2\`.

## Приложение: состав diff (7 ханков, только ChgDump)

- `@@ -13,6 +13,8 @@` defines CHG_DUMP_MAX/CHG_DUMP_GAP
- `@@ -50,6 +52,9 @@` EXT: ChgDump/ChgDumpN/ChgDumpLast
- `@@ -82,6 +87,33 @@` RegGet/RegSetVal
- `@@ -151,17 +183,23 @@` SpmiRead → SpmiReadSt + обёртка SpmiRead
- `@@ -318,6 +356,57 @@` ChgName/ChgDumpPass/ChgDumpPoll
- `@@ -326,6 +415,7 @@` вызов ChgDumpPoll(E) в PollWork
- `@@ -384,6 +474,9 @@` init ChgDump в Start

Полный текст: `diffs\elishbat.c.diff`.
