# p1b: минимальный диагностический патч `CP_ME_INIT` в qcdxkm8250 (Adreno A650) — итоговый отчёт

**Статус: FINAL (offline-артефакт, не подписан, не установлен, на устройстве не запускался).**
Дата: 2026-11-08. Песочница: `C:\elish-pc\work\dev\gpu-qcdx-p1b\` — все записи только здесь.
База и подписанный оригинал — read-only, не изменялись (проверено до/после всех прогонов:
QA `qa\QA.md` C0/C10, Lead spot-check `PROGRESS.md:20`).

Роли: source-анализ и предварительная проверка — task-1 (researcher, `notes\research.md`);
патч + верификатор — task-2 (developer, `patch_me_init.py`, `verify_me_init.py`,
`out\qcdxkm8250-s4a-p1b.unsigned.sys`); независимый QA — task-3 (builder-qa, `qa\QA.md`,
`qa\verify_qa.py`, `qa\logs\`); настоящий отчёт — task-4 (scribe).

**Ничего не подписывалось, не устанавливалось, не прошивалось и не запускалось; `ssh`/`scp`/
`adb`/`fastboot`/`kd`/web/подпись/установка не использовались. Хост-ПК и планшет не затрагивались.**

Легенда меток: **[ФАКТ / FACT]** — проверено по файлу/декомпиляции/инструменту (с указанием
`путь:строка` или RVA/file offset); **[РАСЧЁТ / DERIVED]** — строгий вывод из фактов;
**[ГИПОТЕЗА / HYPOTHESIS]** — обоснованное, но runtime-непроверенное; **[ПЛАН / PLANNED]** —
план для координатора, не выполнялся.

---

## 0. TL;DR

- **[ФАКТ]** Создан `out\qcdxkm8250-s4a-p1b.unsigned.sys`: size `0x2c5400` (2905088),
  SHA1 `73720fb0c02d3419ec368e3eecd220af2127a256`,
  SHA256 `cd0fc0399b2178587bb4192bc79ea78d89889cfc0c5fdcd5b1e967b44a3bf717`,
  PE CheckSum `0x002d39ea` (было `0x002cd1db`).
- **[ФАКТ]** Ровно **11 отличающихся байт** от базы (и ни одного другого): 4 байта патча
  (E1 2, E2 1, E3 1), 3 байта checksum, 4 байта занулённого security directory; оверлей
  0x1e60 удалён усечением до `0x2c5400`. QA verdict: **PASS 10/10, findings 0**
  (`qa\QA.md:9`).
- **[ФАКТ]** Патч в образе: header `CP_ME_INIT` `0x70C8800C -> 0x70C8000B` (count 12 -> 11),
  ordinal mask `mov w11,#0x56f -> #0x16f` (снят BIT10), писатель возвращает
  `param_2+0x34 -> param_2+0x30`.
- **[ФАКТ + DEVIATION]** E3 в ТЗ записан словом `0x9100D020` (`add x0,x1,#0x34`) — **в образе
  0 попаданий**. Реально изменена единственная инструкция, задающая возврат писателя:
  `add x0,x14,#4` @RVA 0x2b97f8/file 0x2257f8 -> `add x0,x14,#0`; это минимальный
  семантически-точный эквивалент запрошенного `return param_2+0x30` (см. §3.4, **E3 DEVIATION BOX**).
- **[ГИПОТЕЗА]** Приём нового формата микрокодом A650 (count 11 / mask 0x16F / ненулевой pad
  `ts_lo`) и фактическая runtime-композиция ring 37 dw / WPTR `0x25` / meta-length
  `0x00250402` — не проверены; это цель следующего диагностического прогона под kd (§5, §7, §8).
- **[ФАКТ]** Патч не меняет ни одной инструкции, кроме E2/E3; все non-PAGE секции
  byte-identical базе (QA `qa\QA.md` C8), импорты/PE-директории/entry/SizeOfImage не изменены (§4.5).

---

## 1. Задача и входы

**Задача:** минимальный диагностический byte-patch Windows ARM64 образа драйвера `qcdxkm8250`
(Adreno A650), приводящий пакет `CP_ME_INIT`, который пишет `FUN_1402b9698`, к эталонному
kgsl A650 формату: `count = 11` (header + 11 payload dword), ordinal mask `0x16F` (без BIT10),
писатель возвращает конец 12-dword пакета (`param_2+0x30`). Артефакт — только офлайн;
подпись/установка/запуск — вне рамок задачи.

### 1.1 Хэши и размеры (все проверены scribe независимо; совпадают с QA/Lead)

| Объект | Путь | SHA1 | SHA256 | Размер |
|---|---|---|---|---|
| **База (вход, read-only)** | `C:\elish-pc\work\dev\d6-gpu-s4\out\qcdxkm8250.s4a-unsigned.sys` | `ca149837c143a4177421ebd315c02228cef2cd2a` | `c8023b71b15ac15dedc4293139ff68d1d132edf3416eed606b415f6ee0ee9f3c` | `0x2c7260` = 2912864 |
| **Подписанный оригинал (cross-check)** | `C:\elish-pc\work\dev\signed\qcdxkm8250-s4a.sys` | `460a6adb796e9cb3cc41595af2aa985fe90e14f0` | `1b88c001febcd25a6647474f60284b71635a267eaf44c915ebbff6543ee1fd35` | `0x2c5d00` = 2907392 |
| **Выход (артефакт)** | `C:\elish-pc\work\dev\gpu-qcdx-p1b\out\qcdxkm8250-s4a-p1b.unsigned.sys` | `73720fb0c02d3419ec368e3eecd220af2127a256` | `cd0fc0399b2178587bb4192bc79ea78d89889cfc0c5fdcd5b1e967b44a3bf717` | `0x2c5400` = 2905088 |
| PE CheckSum выхода (@file 0x150) | — | `[ФАКТ] 0x002d39ea` | — | было `0x002cd1db` |

**Происхождение значений:** база/оригинал — `Get-FileHash` (scribe, prep и финальная проверка),
`PROGRESS.md:5`, QA `qa\QA.md:19-30`; выход — `Get-FileHash` (scribe) + байтовый разбор
(`Get-FileHash`/`hashlib`), `verify_me_init.py` C1-C10 (`qa\logs\verify_me_init_final.log`),
`qa\verify_qa.py` (`qa\logs\verify_qa_final.log`), Lead spot-check (`PROGRESS.md:20`).
База после всех прогонов осталась `ca149837...` (QA C0/C10, `qa\QA.md:305`).

### 1.2 Пометки о происхождении базы

- **[ФАКТ]** База — это `s4a-unsigned` из `C:\elish-pc\work\dev\d6-gpu-s4\` (S4 `REPORT.md:236-237`),
  т.е. уже пропатченный относительно s3 образ (1 байт `0x2b5594`), а не оригинал.
- **[ФАКТ]** Несмотря на имя `*-unsigned.sys`, база содержит реальный Authenticode-сертификат
  `WIN_CERTIFICATE` размером `0x1e60` (bytes at file `0x2c5400`: `60 1e 00 00 00 02 02 00 30 82 ...`;
  `notes\research.md:259-263`, QA `qa\QA.md:113-115`). Выход сертификат корректно снимает (§2.2).
- **[ФАКТ]** База и подписанный оригинал в общем регионе `[0, 0x2c5400)` отличаются только
  4 байтами: checksum (file `0x150-0x151`) и размер сертификата (`0x1a4-0x1a5`);
  старые байты всех трёх patch-site идентичны (`notes\research.md:266-273`).

---

## 2. PE-структура: база и выход

### 2.1 База (проверено scribe; совпадает с `notes\research.md` §4, QA C3)

| Поле | Значение |
|---|---|
| `e_lfanew` / PE sig | `0xf8` |
| Machine / magic / subsystem | `0xaa64` ARM64 / `0x020b` PE32+ / `1` NATIVE |
| NumberOfSections / SizeOfOptionalHeader | 10 / `0xf0` |
| EntryPoint RVA / SizeOfImage / SizeOfHeaders | `0x1335f0` / `0x35b000` / `0x400` |
| ImageBase | `0x140000000` |
| PE CheckSum (@file `0x150`) | `0x002cd1db` |
| Security directory (@file `0x1a0`) | `(0x2c5400, 0x1e60)` |
| Last raw section end | `0x2c5400` (`.reloc`: rawptr `0x2c4400`, rawsize `0x1000`) |
| File size / overlay | `0x2c7260` = `0x2c5400` + `0x1e60` |
| PAGE rule | `file = RVA − 0x94000` (PAGE VA `0x25e000`, rawptr `0x1ca000`) |

### 2.2 Обработка PE в выходе ([ФАКТ], QA C3/C5)

1. **Security directory @file `0x1a0`** `00 54 2c 00 60 1e 00 00` (`0x2c5400`, `0x1e60`)
   -> `00 00 00 00 00 00 00 00` (`0`, `0`). Изменены 4 байта: `0x1a1 54->00`, `0x1a2 2c->00`,
   `0x1a4 60->00`, `0x1a5 1e->00` (байты `0x1a0/0x1a3/0x1a6/0x1a7` уже были `00`).
2. **Усечение:** файл `0x2c7260 -> 0x2c5400` (удалён оверлей `0x1e60` байт = Authenticode cert);
   `size == max(RawPtr+RawSize) == EOF` => **оверлея/сертификата нет** (QA C3, `qa\QA.md:111-115`).
3. **PE CheckSum @file `0x150`** `0x002cd1db -> 0x002d39ea`; записано 3 байта:
   `0x150 db->ea`, `0x151 d1->39`, `0x152 2c->2d`, `0x153` остаётся `00` (§6).
4. **Unsigned layout:** секции, raw-указатели/размеры, `SizeOfImage`, EntryPoint, `ImageBase`,
   `SizeOfHeaders`, `TimeDateStamp 0x672239f0` — как в базе; таблица секций (400 байт) и все
   non-PAGE секции byte-identical базе (QA C3/C8; scribe: `out` PE fields `0xaa64/0x20b/1/...`,
   секции identical = True).
5. **Импорты [ФАКТ]:** 4 DLL — `ntoskrnl.exe` 155, `HAL.dll` 3, `ksecdd.sys` 12, `WDFLDR.SYS` 4
   функций; набор/порядок/INT/IAT байт-в-байт как в базе; delay-import и bound-import
   директории `(0,0)` (QA C4; scribe через pefile подтвердил те же 4 DLL). **Замечание O2:**
   формулировка ТЗ «only ntoskrnl.exe/HAL.dll» к этой базе неверна — `ksecdd.sys`/`WDFLDR.SYS`
   были в базе изначально и патчем не добавлены (это не регрессия; `qa\QA.md:132-137`).

---

## 3. Патчи E1 / E2 / E3 (фактические значения из артефакта)

Адреса: RVA от базы загрузки драйвера; `file = RVA − 0x94000` (секция PAGE).
Все старые байты/слова проверены и на базе, и в выходе; writer `FUN_1402b9698`
(RVA `0x2b9698`, size `0x17C`, decompile `qcdxkm8250.c:268290-268348`).

### 3.1 Сводная таблица (факт применения)

| # | RVA | file off | Было (слово / байты) | Стало (слово / байты) | Изменённые байты | Обоснование |
|---|---|---|---|---|---|---|
| E1 | `0x2b9818` | `0x225818` | `0x70C8800C` / `0C 80 C8 70` | `0x70C8000B` / `0B 00 C8 70` | `0x225818 0C->0B`, `0x225819 80->00` | header count 12->11, parity(count) bit15 снят |
| E2 | `0x2b96c8` | `0x2256c8` | `0x5280ADEB` / `EB AD 80 52` (`mov w11,#0x56F`) | `0x52802DEB` / `EB 2D 80 52` (`mov w11,#0x16F`) | `0x2256c9 AD->2D` | снят BIT10 из mask |
| E3 | `0x2b97f8` | `0x2257f8` | `0x910011C0` / `C0 11 00 91` (`add x0,x14,#4`) | `0x910001C0` / `C0 01 00 91` (`add x0,x14,#0`) | `0x2257f9 11->01` | return `param_2+0x34 -> +0x30` (**DEVIATION §3.4**) |

Итог ядра: **4 байта кода/данных** + 3 байта checksum + 4 байта security-dir = **11 отличающихся
байт** (§4.1). Верификация значений: scribe (`out` words `0x70c8000b`, `0x52802deb`, `0x910001c0`);
`verify_me_init.py` C5-C9; QA C6/C7 (`qa\logs\verify_qa_final.log`).

### 3.2 E1 — литерал заголовка `DAT_1402b9818` (payload dword 0)

**[ФАКТ]** В образе ровно 1 слово `0x70C8800C`, по file `0x225818`; ровно 1 LDR-literal
xref: RVA `0x2b96ac` / file `0x2256ac`, word `0x18000B6C` = `ldr w12, #0x2b9818`
(`notes\research.md:57-66`; QA C7 `qa\QA.md:179-189`). Capstone до/после:

```
до  (база)                           после (выход)
2b96ac: 6c0b0018  ldr w12, #0x2b9818  2b96ac: 6c0b0018  ldr w12, #0x2b9818   ; unchanged
2b96b8: 28000bcb  sub x8, x1, x11    2b96b8: ...                              ; unchanged
2b96bc: 09fd4293  asr x9, x8, #2     2b96bc: ...                              ; unchanged
2b96c0: 6c5929b8  str w12,[x11,w9,uxtw #2]  2b96c0: same                      ; payload dword 0 = param_2
...
data RVA 0x2b9818: 0x70C8800C  ->  0x70C8000B   (2 изменённых байта)
```

Доказательство «dword 0»: store-адрес `x11 + ((x1 − x11)>>2)*4 = param_2`; decompile
`qcdxkm8250.c:268299-268301` пишет `DAT_1402b9818` в `param_2`. Побитовая арифметика
type7-заголовка (odd parity): `0x70C8800C` = type7, op `0x48`, parity(op)=1 (bit23),
count 12, parity(12)=1 (bit15); `0x70C8000B` = тот же op, count 11 = `0b1011` (popcount 3,
parity 0 => bit15=0) — самостоятельный пересчёт `notes\research.md:86-102`, ds §3.1 L88-90.

### 3.3 E2 — ordinal mask в писателе (payload dword 1)

**[ФАКТ]** Кодировка MOVZ (32-bit): `word = 0x52800000 | (hw<<21) | (imm16<<5) | Rd`;
для `imm16=0x56F, hw=0` предикат `(W & 0xFFFFFFE0) == 0x5280ADE0`. В образе **11** таких слов;
только одно — в писателе (`RVA 0x2b96c8`, Rd=`w11`). Остальные 10 — константы номеров строк
логгера (в других функциях, вне pdata-границ писателя `0x2b9698..0x2b9814`), см. таблицу
`notes\research.md:113-126`; они не потребляются store-цепочкой пакета (полный список и роли:
`notes\research.md:113-139`). `movz xD,#0x56f` (64-bit форма) — 0 попаданий.

**Proof «MOVZ feeds STR to payload dword 1»** (capstone, слова цепи не изменены):

```
2b96b0: 9100102d  add x13, x1, #4          ; x13 = param_2 + 4
2b96c4: f9496e6c  ldr x12, [x19, #0x12d8] ; x12 = ring base [ctx+0x12d8]
2b96c8: 5280adeb  mov w11, #0x56f          ; <-- E2 (до) ; после: 52802deb mov w11,#0x16f
2b96cc: cb0c01a8  sub x8, x13, x12
2b96d0: 9342fd09  asr x9, x8, #2
2b96d4: b829598b  str w11, [x12, w9, uxtw #2]  ; store addr = x13 = param_2+4 = payload dword 1
```

**[ФАКТ]** decompile подтверждает: `qcdxkm8250.c:268302-268304` пишет `0x56f` в `param_2+4`.
Capstone декодирование: `0x5280ADEB -> mov w11,#0x56f`; `0x52802DEB -> mov w11,#0x16f`
(QA C7; scribe). `0x56F XOR 0x16F = 0x400` => снят только BIT10.

### 3.4 E3 — возврат писателя (+0x34 -> +0x30) и **E3 DEVIATION**

> # E3 DEVIATION BOX
>
> **[ФАКТ]** Литерал из ТЗ/анализов: `0x9100D020` (`add x0,x1,#0x34`, LE `20 D0 00 91`)
> **отсутствует в образе: 0 попаданий** — проверено scribe по 4-выровненным словам и по
> байтовому шаблону; 0 попаданий в базе, подписанном оригинале и выходе (scribe; QA C7
> `qa\QA.md:200-224`; lead recon `PROGRESS.md:7`; `notes\research.md:163-167`).
> Слово `0x9100C020` (`add x0,x1,#0x30`, предложенное в ds как NEW) также отсутствует.
>
> **[ФАКТ]** Реальная инструкция возврата — **`add x0,x14,#4`**, RVA `0x2b97f8` /
> file `0x2257f8`, word `0x910011C0`; в функции ровно одна инструкция задаёт `x0` после
> timestamp-вызова (`bl #0x9d60` @0x2b97d0; `sub x15,x0,x8` @0x2b97e0 потребляет x0;
> `ret` @0x2b9810 x0 не трогает). Цепочка регистров от `x1 = param_2`: `x13=x1+4`;
> `x14=x13+4`; …; `x20=x13+4=param_2+0x2c` (@0x2b9780); `x14=x20+4=param_2+0x30` (@0x2b97dc);
> `x0=x14+4=param_2+0x34` (@0x2b97f8). Независимая сверка: ts_hi store @0x2b9804 пишет в `[x14]`,
> а decompile пишет ts_hi в `param_2+0x30`; decompile **`qcdxkm8250.c:268347`: `return param_2 + 0x34;`**
> (`notes\research.md:169-201`; QA C7 `qa\QA.md:206-211`).
>
> **[РАСЧЁТ]** Минимальная семантически-точная правка: `add x0,x14,#4` -> `add x0,x14,#0`
> (`0x910011C0 -> 0x910001C0`), **1 байт** file `0x2257f9`: `11 -> 01`. Новый возврат =
> `param_2+0x30` = ровно конец 12-dword ME_INIT пакета (header + 11 payload) — это и есть
> запрошенная семантика «return param_2+0x30». Изменения: `0x2257f8 C0 11 00 91 -> C0 01 00 91`.
>
> **[ФАКТ]** Так предписывает сам исходный анализ: «Если `imm16=0x56F` не MOVZ, или хвост не
> `add x0,x1,#0x34` — пересчитать/не патчить» — deepseek ds answer **L107**; декомпиляция
> возврата — **`qcdxkm8250.c:268347`**. Мы не подставляли несуществующее слово, а пересчитали
> по фактическому дизасму и документируем отклонение. Оно **не молчаливое**: отражено здесь,
> в docstring `patch_me_init.py:26-38`, в выводе `verify_me_init.py` (C8/C10) и в `qa\QA.md:217-224`.
>
> **[ФАКТ]** E3 обязателен для согласованности: новый header объявляет count 11 =>
> CP потребит 12 dword, следующий dword считается следующим заголовком. Без E3 следующий пакет
> начинался бы с `param_2+0x34`, и dword `param_2+0x30` (ts_hi) был бы разобран как заголовок;
> с E3 следующий пакет пишется в `param_2+0x30` (`notes\research.md:214-224`).
>
> **[ФАКТ]** У писателя ровно 1 вызывающий: `bl #0x2b9698` @RVA `0x2b4508` / file `0x220508`,
> word `0x94001464` (не изменён); `x1 = x22 = param_2` (@0x2b4500), возврат используется только
> как указатель следующей записи (`0x2b451c mov x1,x0` -> эмиттеры), не как длина
> (`notes\research.md:372-381`; QA C8).

Capstone до/после (E3-регион, фактические байты):

```
до  (база)                                 после (выход)
2b97dc: 8e120091  add x14, x20, #4         2b97dc: 8e120091  add x14, x20, #4   ; unchanged (x14=param_2+0x30)
2b97e0: 0f0008cb  sub x15, x0, x8          2b97e0: ...                           ; unchanged
2b97ec: 8f5929b8  str w15, [x12,w9,uxtw #2] 2b97ec: 8f5929b8 ...               ; ts_lo -> param_2+0x2c (unchanged)
2b97f4: e8fd60d3  lsr x8, x15, #0x20       2b97f4: ...                           ; unchanged
2b97f8: c0110091  add x0, x14, #4          2b97f8: c0010091  add x0, x14, #0   ; <-- E3 (1 byte)
2b97fc: c9010dcb  sub x9, x14, x13         2b97fc: ...                           ; unchanged
2b9804: a8592ab8  str w8, [x13,w10,uxtw #2] 2b9804: a8592ab8 ...               ; ts_hi -> [x14]=+0x30 (unchanged)
2b9808: fd7bc2a8  ldp x29, x30, [sp], #0x20 2b9808: ...                          ; unchanged
2b9810: c0035fd6  ret                       2b9810: c0035fd6  ret              ; unchanged
```

### 3.5 Что НЕ патчилось (E4 и предупреждения)

- **[ФАКТ]** `ts_lo` store @RVA `0x2b97ec` (word `0x8f5929b8`) и `ts_hi` store @RVA `0x2b9804`
  (word `0xa8592ab8`) не изменены (QA C7/C9, verify C9). Опциональная правка E4
  (pad=0: `str wzr` для ts_lo) **не применялась** — ds §3.2/§3.8 её не рекомендует;
  минимальный патч оставляет timestamp stores (решение T1/T2/T3).
- **[ФАКТ]** Не патчится `mov w11,#0x25` @RVA `0x2b4428`/file `0x220428` (это счётчик цикла
  копирования 37-entry MMIO init-list, а не длина ring; `notes\research.md:383-398`,
  gm 2.3 «Tochka 4» опровергнута).
- **[ФАКТ]** Соседние байты всех трёх site и второй dword литерала E1 (`0x22581a-0x22581b`)
  не изменены (verify C9; QA C6).

---

## 4. Точный diff и независимый QA

### 4.1 Whitelist: фактические 11 отличающихся байт (выход vs база, `[0,0x2c5400)`)

**[ФАКТ]** Проверено scribe прямым побайтовым сравнением; QA C6 независимо подтвердил
(`qa\QA.md:151-172`); `verify_me_init.py` C5. **Других отличий нет** (0). База-хвост
`0x2c5400..0x2c7260` в выходе отсутствует (усечён).

| File offset | Было | Стало | Что |
|---|---|---|---|
| `0x000150` | `db` | `ea` | PE CheckSum byte0 |
| `0x000151` | `d1` | `39` | PE CheckSum byte1 |
| `0x000152` | `2c` | `2d` | PE CheckSum byte2 (`0x153` остаётся `00`) |
| `0x0001a1` | `54` | `00` | security dir: cert offset byte1 |
| `0x0001a2` | `2c` | `00` | security dir: cert offset byte2 |
| `0x0001a4` | `60` | `00` | security dir: cert size byte0 |
| `0x0001a5` | `1e` | `00` | security dir: cert size byte1 |
| `0x02256c9` | `ad` | `2d` | E2: `mov w11,#0x56f -> #0x16f` (imm16 low byte) |
| `0x02257f9` | `11` | `01` | E3: `add x0,x14,#4 -> #0` (imm12 low byte) |
| `0x0225818` | `0c` | `0b` | E1: header literal `0x70C8800C -> 0x70C8000B` |
| `0x0225819` | `80` | `00` | E1: parity(count) bit15 cleared |

Нормализация checksum по методу проекта даёт «ровно 4 байта кода/данных + 4 байта checksum +
4 байта занулённого secdir» — (`notes\research.md:312-326`; S4 REPORT:230-234).

### 4.2 QA PASS/FAIL (task-3, `qa\QA.md`, `qa\QA.md:9`)

**VERDICT: PASS — 10/10 checks PASS — FINDINGS: 0 (clean, no developer action).**
QA — не автор патча; у QA собственный верификатор `qa\verify_qa.py` (свой PE32+/import/
checksum/diff/capstone), `verify_me_init.py` прогонялся отдельно (его PASS — свидетельство, не вердикт QA).

| ID | Проверка | Результат | Ключевое evidence |
|---|---|---|---|
| C0 | база+оригинал: identity/hashes, не изменены | PASS | `0x2c7260 / ca149837...`; `0x2c5d00 / 460a6adb...` |
| C1 | воспроизводимость + идемпотентность | PASS | rebuild byte-identical claimed artifact; run2 «no rewrite needed (idempotent)» |
| C2 | отказ на испорченной/усечённой базе; `--out==--base` | PASS | corrupt/truncated -> exit 2, no output; base-copy unchanged |
| C3 | PE integrity: ARM64/PE32+/native/entry/SizeOfImage/секции/размер/secdir/no cert | PASS | machine `0xaa64`, magic `0x20b`, sub 1, entry `0x1335f0`, SizeOfImage `0x35b000`, 10 секций identical, raw end `0x2c5400` == EOF, secdir `(0,0)` |
| C4 | импорты + delay-imports не изменены | PASS* | 4 DLL/174 funcs unchanged; delay dir `(0,0)`; *O2: ksecdd/WDFLDR были в базе |
| C5 | независимый checksum == stored == pefile | PASS | base `0x002cd1db`, signed `0x002c8b8f`, output `0x002d39ea` |
| C6 | exact-diff whitelist: ровно ожидаемые байты, 0 других | PASS | 11 байт (таблица §4.1), base tail отсутствует |
| C7 | capstone E1/E2/E3 + ts stores + header + phantom word | PASS | E1 unique literal xref; E2 store -> `param_2+4`; E3 `add x0,x14,#0` = `param_2+0x30`; ts_lo/ts_hi stores unchanged; `0x9100D020` 0 hits |
| C8 | kernel checklist / структурный no-op / ring consequences | PASS | все не-PAGE секции byte-identical; PE dirs identical; ring reservation unchanged |
| C9 | reported hashes/size/checksum + `verify_me_init.py` PASS | PASS | все значения совпали; verify 10/10, exit 0 |
| C10 | no side effects: база/оригинал нетронуты, сертификата нет, чисто | PASS | hashes unchanged; no overlay; temp binaries удалены |

QA также фиксирует: `python verify_me_init.py` -> exit 0, `SUMMARY: 10 checks, 10 PASS, 0 FAIL`,
`VERDICT: PASS` (`qa\logs\verify_me_init_final.log`); `python qa\verify_qa.py` -> exit 0,
`QA VERDICT: PASS (8 checks, 8 pass, 0 fail)` (`qa\logs\verify_qa_final.log`).

### 4.3 Reproducibility / refusal (фактические прогоны)

**[ФАКТ]** Команды из рабочей папки: `python patch_me_init.py` (пишет
`out\qcdxkm8250-s4a-p1b.unsigned.sys`); повторный запуск идемпотентен (byte-identical,
«no rewrite needed»); `python patch_me_init.py --base <copy> --out <path>` даёт тот же
SHA1 `73720f...`; на испорченной/усечённой копии базы скрипт **отказывает (exit 2) до записи**
и ничего не создаёт; `--out`, указывающий на базу, отклоняется (`qa\QA.md:54-94`;
логи `qa\logs\patch_run1.log`, `patch_run2.log`, `rebuild_control.log`, `refusal_*.log`,
`repro_evidence.txt`). Guard-логика: size/SHA1/SHA256 (строки 300-315) и проверка каждого
старого байта на каждом site (349-361) выполняются до записи (465-493), `Fail` -> exit 2 (576-584)
(`qa\QA.md:91-94`) — `[ФАКТ]` по статическому чтению `patch_me_init.py`.

### 4.4 Kernel checklist (task-3 C8; природа патча: данные/immediate)

| Пункт | Влияние | Evidence |
|---|---|---|
| control flow / branch targets | нет | изменены только imm16/imm12/данные; все прочие слова писателя identical; `.text` byte-identical |
| IRQL / waits | нет | никаких новых вызовов/ожиданий; меняется только содержимое ring-пакета |
| locks / spinlocks / guarded mutex | нет | код локов не тронут |
| allocation / free / pool | нет | аллокатор не тронут |
| SEH / exception handling | нет | `.pdata` byte-identical |
| MMIO / foreign memory | нет | все load/store (включая ts_lo/ts_hi) unchanged; меняются только значения в существующем ring-buffer |
| DPC/ISR timing, timeout loops | нет | timeout/loop код в `.text` byte-identical |
| journal/log message format | не тронут | ни один log-id immediate не изменён; `.text` byte-identical |
| PE load safety | safe | section table identical, entry/SizeOfImage unchanged, pdata/reloc/INIT/rsrc/loadconfig/debug unchanged, checksum valid, secdir `(0,0)` |
| rollback | тривиален | удалить выход / пересобрать `python patch_me_init.py`; база остаётся валидной |

Источник чеклиста: `work\kb\driver-guide\11-checklist.md` (crit. 5,6,7,9,10,19), 01-irql,
07-memory, 08-seh, 09-verifier (см. `qa\QA.md:251-252`, `notes\research.md:423-438`).

### 4.5 Наблюдения QA (не дефекты)

- **O1 (E3 deviation)** — ТЗ цитирует `0x9100D020`; 0 попаданий; применена минимальная
  эквивалентная правка `0x910011C0 -> 0x910001C0` (file `0x2257f9`). Обязательно остаётся
  документированной — §3.4.
- **O2 (imports)** — ТЗ говорит «only ntoskrnl/HAL», но база уже импортирует `ksecdd.sys` и
  `WDFLDR.SYS`; pre-existing, unchanged, не регрессия (`qa\QA.md:132-137`).
- **O3 (naming)** — база называется `*-unsigned.sys`, но содержит реальный 0x1e60-байтный
  Authenticode cert; выход корректно его снимает (size `0x2c5400`, secdir `(0,0)`).
- **O4 (runtime)** — приём нового ME_INIT формата микрокодом A650 остаётся HYPOTHESIS
  (offline-задача, устройство не использовалось).
- **O5 (документационная поправка; ИСПРАВЛЕНО)** — в ранней версии `qa\QA.md:267` значение
  `DAT_14001df98` было указано как `0x70268000`; **[ФАКТ]** проверенное значение — **`0x70E60001`**
  (data word @RVA `0x1df98` / file `0x1c598`), а `0x70268000` — это `DAT_14001ded4`/`DAT_14001df9c`
  (file `0x1c4d4`/`0x1c59c`). **Поправка внесена builder-qa по запросу Lead (doc-only):**
  `qa\QA.md:267-270` теперь содержит проверенное `DAT_14001df98 = 0x70E60001`, а
  `qa\QA.md:337-344` — заметку «O5 (CORRECTION, documentation-only)». Структурный вывод QA
  (заголовок следующего пакета пишется в возвращённый указатель +0x30 и перезаписывает ts_hi)
  не меняется: `FUN_14001de78` пишет `DAT_14001ded0 = 0x70DF0001` @file `0x1c4d0`,
  `FUN_14001def8` пишет `DAT_14001df98 = 0x70E60001` @file `0x1c598`
  (decompile `qcdxkm8250.c:20477-20479`, `20520-20522`). Вердикт QA (PASS 10/10, findings 0),
  артефакт, его хэши/размер/checksum и diff **не изменились**.

---

## 5. Изменение формата ME_INIT / journal

### 5.1 Пакет после патча — 12 dword = header + 11 payload ([ФАКТ] по изменённым значениям/коду)

| dword | offset от `param_2` | Значение после патча | Метка |
|---|---|---|---|
| d0 | +0x00 | `0x70C8000B` (type7, op `0x48`, count 11, parity(count)=0) | [ФАКТ] E1 + арифметика §3.2 |
| d1 | +0x04 | `0x0000016F` (mask; BIT10 снят) | [ФАКТ] E2 |
| d2 | +0x08 | `0x00000003` (MAX_CONTEXT) | [ФАКТ] store @0x2b96ec / decompile `:268307` |
| d3 | +0x0c | `0x20000000` (error detection) | [ФАКТ] store @0x2b9700 / `:268310` |
| d4 | +0x10 | `0` (header dump addr) | [ФАКТ] `:268313` |
| d5 | +0x14 | `0` (header dump size) | [ФАКТ] `:268316` |
| d6 | +0x18 | `0` (ucode workaround) | [ФАКТ] `:268319` |
| d7 | +0x1c | `2` (operation mode) | [ФАКТ] `:268322` |
| d8 | +0x20 | `[ctx+0x1508]` (init-list lo; в gpu5-прогоне было `0x00023000`) | [ФАКТ] код/` :268325-268326`; runtime-значение — [ГИПОТЕЗА] как в прошлом прогоне |
| d9 | +0x24 | `[ctx+0x150c]` (init-list hi; было `0x00000080`) | [ФАКТ] код/`:268329-268330` |
| d10 | +0x28 | `0` (spinlock) | [ФАКТ] `str wzr` @0x2b979c / `:268331-268333` |
| d11 | +0x2c | `ts_lo` — остаётся последним payload-dword (kgsl «pad») | [ФАКТ] `:268342-268343`; семантика pad — [ГИПОТЕЗА] |
| ~~d12~~ | ~~+0x30~~ | `ts_hi` — **вне 12-dword пакета**, перезаписывается заголовком следующего пакета | [ФАКТ] код `:268344-268346` + caller §5.3; runtime — [ГИПОТЕЗА] |
| — | return | `param_2+0x30` (было `+0x34`) | [ФАКТ] E3 + `:268347` |

**[ФАКТ]** dword-значения d0..d10 статически заданы кодом/литералами (проверены store-цепочкой
писателя и декомпиляцией); d8/d9 — runtime-значения из контекста (их источник в коде не изменён).
**[ГИПОТЕЗА]** Приём микрокодом A650: count 11 + parity + mask `0x16F`, игнорирование
непустого pad-слова d11 = `ts_lo`, и что BIT10 действительно был блокером (ds §2.2, §3.8;
`notes\research.md:400-421`).

### 5.2 Почему `ts_hi` перезаписывается (FACT кода)

**[ФАКТ]** Вызывающий `FUN_1402b4040`: `uVar5 = FUN_1402b9698(param_1,lVar6);`
(`qcdxkm8250.c:264985`), далее `FUN_14001de78(param_1,uVar5)` (в условной ветке,
`:264987`) либо `FUN_14001def8(param_1,uVar5,0)` (`:265006`) — оба пишут заголовок следующего
пакета в возвращённый указатель. После E3 возврат = `param_2+0x30`, поэтому:
- ветка с `de78`: `DAT_14001ded0 = 0x70DF0001` (file `0x1c4d0`) пишется в `param_2+0x30`
  (`qcdxkm8250.c:20477-20479`);
- fallback `def8`: `DAT_14001df98 = 0x70E60001` (file `0x1c598`) пишется в `param_2+0x30`
  (`qcdxkm8250.c:20520-20522`).
Т.е. `ts_hi` транзиентен на всех путях: store `ts_hi` @0x2b9804 остаётся, но немедленно
перезаписывается следующим заголовком (это и есть цель E3; `notes\research.md:361-363`).

### 5.3 Ring 37 dw / WPTR `0x25` / meta-length `0x00250402` — FACT code vs HYPOTHESIS runtime

**ФАКТ (статически проверено, все байты вне whitelist):**
- Длина submission считается **до** писателя: `uVar11 = iVar2+iVar12+iVar4+0xd`
  (`qcdxkm8250.c:264905`), резервирование `FUN_14001aa68(param_1,uVar11)` (`:264906`),
  конец фиксирован `lVar6+uVar11*4` (`:265007`); ассемблер-резервирование
  `add w23,w9,#0xd` @RVA `0x2b42f8` / file `0x2202f8`, word `0x11003537` — **не изменено**
  (проверено scribe: base==out). Kick пишет `ring[+8]` в `CP_RB_WPTR` (0x201c) — `[ФАКТ]`
  по `notes\research.md:334-346`.
- Трейлер-эмиттер `FUN_14001d3e0` (`qcdxkm8250.c:19993-20109`; `notes\research.md:347-360`)
  не изменён: `trailer_size = FUN_14001d3a8(ctx,2) = 4`; при `gap > 4` пишется **1 dword
  CP_NOP(count 0)**; мета-длина = `param_6 & 0xFFFF | param_4<<16 | 0x400` = `2 | 0x25<<16 | 0x400`.
- Арифметика: база — ME_INIT 13 dw + de78 3 + 3×REG 12 + de28 2 + def8 3 = **33 dw**,
  gap = 37−33 = 4 => паддинга нет, трейлер d33..d36. После патча — ME_INIT **12** dw,
  всего **32 dw**, gap = **5** => **1 CP_NOP(0) pad в d32**, трейлер d33..d36;
  **ring остаётся 37 dw, WPTR `0x25`, мета-длина `0x00250402`** — `[РАСЧЁТ]`
  (ds §3.4 L109-113; `notes\research.md:354-366`).
- **[ФАКТ]** Значение `0x00250402` **не хранится статически** в образе (0 попаданий в базе и
  выходе — QA C8, проверено scribe): оно вычисляется в runtime; но **весь код, который его
  вычисляет, не изменён** (0 diff вне whitelist) => статическая несогласованность не обнаружена.
- **[ФАКТ]** CP_NOP(0) `0x70108000` — валидный type7/op 0x10/count 0 по PM4-правилам
  (ds §3.4 L111-112); runtime-приём ROQ-парсером — [ГИПОТЕЗА].

**Прогноз ring после патча (37 dw) — [ГИПОТЕЗА] (реконструкция ds §3.4 L112; runtime не проверено):**

| d | значение | | d | значение |
|---|---|---|---|---|
| d0 | `0x70C8000B` | | d18–d26 | продолжение 3×CP_REG_TO_MEM |
| d1 | `0x0000016F` | | d27 | `0x70DF0001` |
| d2 | `0x00000003` | | d28 | `1` |
| d3 | `0x20000000` | | d29 | `0x70E60001` |
| d4–d6 | `0` | | d30 | `0` |
| d7 | `2` | | d31 | `0x70268000` |
| d8/d9 | `0x00023000` / `0x80` (runtime) | | **d32** | **`0x70108000` (CP_NOP pad)** |
| d10 | `0` | | d33 | `0x70108003` |
| d11 | `ts_lo` | | d34 | `0x00250402` (meta-length) |
| d12 | `0x70DF0001` | | d35, d36 | `0` |
| d13/d14 | `0` / `0x70268000` | | | |
| d15–d17 | CP_REG_TO_MEM #1 (4 dw) | | | |

**[ФАКТ]** Предыдущий runtime-дамп базы (gpu5) показывает 37 dw,
`CP_RB_RPTR=CP_RB_WPTR=0x25`, d32=`0x70268000`, d33..d36=`70108003/00250402/0/0`,
d1=`0x56F`, d11=`ts_lo=0x277AD425` (ds §1 L24-48) — численно подтверждает w23=0x25 и место
трейлера. **[ГИПОТЕЗА]** что после патча ring примет именно эту форму и A650-ucode её примет.

---

## 6. PE CheckSum

**[ФАКТ]** Поле — `OptionalHeader+0x40` = file `0x150`; база `0x002CD1DB`, выход **`0x002D39EA`**
(`PROGRESS.md:14,16,19`, QA C5, verify C4). Проверено тремя независимыми путями:
1) собственная реализация 16-bit LE sum (занулить поле, сложить слова с end-around carry,
свернуть, + размер файла) — scribe выдал `0x002d39ea`; 2) `pefile.PE(...).generate_checksum()` —
`0x002d39ea`; 3) `stored @0x150` — `0x002d39ea`. Метод валидирован на базе (`0x002cd1db`)
и подписанном оригинале (`0x002c8b8f`) — QA C5, `notes\research.md:275-291`.
**[ФАКТ]** Изменены только байты checksum-поля `0x150-0x152` (`0x153` остаётся `00`);
`pefile.write()` меняет только эти 4 байта (`notes\research.md:287-289`).
**[ГИПОТЕЗА]** Обязательность checksum для загрузчика тест-подписанного драйвера локально
не доказана, но выставляется всегда по практике проекта (ds §7 L217; S4 REPORT:230-234).

---

## 7. Установка и откат (ТОЛЬКО для человека-координатора)

**Мы ничего не подписываем, не устанавливаем, не прошиваем и не запускаем на устройстве.**
Ниже — заметки/план для координатора; исполнение — его ответственность по правилам проекта.

### 7.1 Характер артефакта

**[ФАКТ]** Артефакт `out\qcdxkm8250-s4a-p1b.unsigned.sys` — **unsigned**: security directory
`(0,0)`, сертификата/оверлея нет, size == конец последних raw-данных. Его **нельзя
устанавливать как есть**; для теста требуется процедура тестовой подписи/загрузки координатора
(вне рамок T1-T4). **[ФАКТ]** Подписанный рабочий пакет-предшественник:
`C:\elish-pc\work\dev\signed\qcdxkm8250-s4a.sys`, SHA1 `460a6adb796e9cb3cc41595af2aa985fe90e14f0`.

### 7.2 Точные байты отката (вернуть вручную, если артефакт правился на месте)

| File offset | Вернуть (база) | Слово/смысл |
|---|---|---|
| `0x2256c8` | `EB AD 80 52` | `0x5280ADEB mov w11,#0x56f` |
| `0x2257f8` | `C0 11 00 91` | `0x910011C0 add x0,x14,#4` (return `param_2+0x34`) |
| `0x225818` | `0C 80 C8 70` | `0x70C8800C` ME_INIT header (count 12) |
| `0x000150` | `DB D1 2C 00` | `0x002CD1DB` PE CheckSum |
| `0x0001a0` | `00 54 2C 00 60 1E 00 00` | security dir = cert offset `0x2c5400`, size `0x1e60` |

(То же в `qa\logs\verify_me_init_final.log` C10; `notes\research.md:312-326`.)

### 7.3 Пересборка из базы (команды)

**[ФАКТ]** Из `C:\elish-pc\work\dev\gpu-qcdx-p1b`:

```
python patch_me_init.py                 # пишет out\qcdxkm8250-s4a-p1b.unsigned.sys
python verify_me_init.py                # ожидается: 10/10 PASS, exit 0
python qa\verify_qa.py                  # независимый QA: PASS, exit 0
python patch_me_init.py --base <copy> --out <path>   # контрольный rebuild (детерминизм)
```

**[ФАКТ]** База никогда не пишется; пересборка детерминирована (выход — чистая функция байтов
базы и констант; повторный прогон byte-identical). Альтернатива «отказу» — просто удалить
`out\qcdxkm8250-s4a-p1b.unsigned.sys` и использовать базу/предыдущий подписанный пакет.

### 7.4 Откат на устройстве

**[ФАКТ]** Штатный откат — вернуть предыдущий подписанный пакет s4a
(SHA1 `460a6adb...`) и перезагрузить (ds §3.6 L118-120; S4 `REPORT.md:308`). Мы не выполняем
и не инструктируем по установке/подписи; конкретные шаги подмены/подписи — по правилам
координатора. `[ПЛАН]` — не выполнялся.

### 7.5 Первый тест под kd и критерии (HYPOTHESIS, ПЛАН — НЕ ВЫПОЛНЯЛСЯ)

**[ГИПОТЕЗА / ПЛАН]** Из ds §3.7 L124-129 (адаптировано; в этой задаче kd не использовался):
1. `bu qcdxkm8250+0x2B450C` (инструкция сразу после `bl 0x2b9698`, ctx в x21) ->
   `dq poi(@x21+0x12d8) L20`: ожидание d0=`0x70C8000B`, d1=`0x16F`, d2=3, d3=`0x20000000`,
   d4–d6=0, d7=2, d8=`0x00023000`, d9=`0x80`, d10=0, d11=`ts_lo`, d12=ts_hi (будет перезаписан);
   `dd @x21+0x19d8 L1` = `0x86`.
2. `bu qcdxkm8250+0x1D144` (вход loop2) — должен сработать => loop1 прошёл.
3. `bu qcdxkm8250+0x1D194` (таймаут) и `bu qcdxkm8250+0x2B5468` (лог 0x10fb) — **НЕ должны**
   сработать.
4. Чтения MMIO через `x20=[ctx]`: `CP_ROQ_RB_STAT` (0x24E4) — ожидание **RPTR > 1**
   (в идеале = WPTR `0x25`); буфер `0x80_00022000` перестаёт быть `0xADADADAD`;
   `RBBM_STATUS` теряет bit2; fault=0; драйвер стартует без Code 43.
5. Различение: loop2 прошёл => формат ME_INIT был блокером (далее init-list A650 — следующий
   известный блокер, ds §2.3); loop1 прошёл, RPTR остался 1 => формат не решён, смотреть
   SQE-вход (ds §4); loop1 timeout/fault => правка сломала ring -> откат.

**[ФАКТ]** Все runtime-значения/критерии выше — прогноз; **никакой kd-прогон не выполнялся**,
поэтому они не являются доказательством.

---

## 8. Ограничения, что не доказано, остаточные риски

**Что не доказано (by design, offline):**
1. **[ГИПОТЕЗА]** A650-ucode принимает count=11/parity/mask `0x16F` и игнорирует ненулевой pad
   (`ts_lo`); что BIT10 был реальным блокером — проверяется только на устройстве.
2. **[ГИПОТЕЗА]** CP ROQ-парсер принимает CP_NOP(count=0) `0x70108000` в d32 и фактическая
   runtime-композиция ring 37 dw / WPTR `0x25` / meta `0x00250402`.
3. **[ГИПОТЕЗА]** `ts_hi`-перезапись в runtime детерминирована (статически код пути проверен:
   эмиттеры всегда пишут в возвращённый указатель; порядок записей в одном потоке).
4. **[ГИПОТЕЗА]** `CP_STATUS_1=0x80004106` семантика и кто держит CP_BUSY — не документировано
   (ds §7 L218).
5. **[ГИПОТЕЗА]** Init-list 37/30 пар vs kgsl A650 71 пара — следующий потенциальный блокер
   после исправления ME_INIT (ds §2.3 L69; не входит в этот патч).
6. Артефакт **не подписан/не установлен/не запускался**; подпись/загрузка — вне scope.

**Остаточные риски:**
- R1 (средний): микрокод отвергнет новый формат — симптом останется «тихий стоп» (RPTR=1)
  или появится fault; различается kd-прогоном §7.5.
- R2 (низкий): если A650 на самом деле ожидает BIT10, патч снимает нужную функцию ради
  диагностики; откат — байт-точный (§7.2) / пересборка из базы.
- R3 (низкий): CP_NOP-паддинг может быть не принят ROQ; тогда возможен fault/SError
  (WHEA 0x124), SEH не ловит (KB 08; `notes\research.md:404-413`).
- R4 (низкий): «unsigned»-образ нельзя ставить без тестовой подписи координатора.
- R5 (документационный, **исправлено**): в ранней версии `qa\QA.md:267` была опечатка
  значения `DAT_14001df98`; builder-qa по запросу Lead внёс doc-only поправку
  (`qa\QA.md:267-270` — проверенное `0x70E60001`; `qa\QA.md:337-344` — заметка
  «O5 (CORRECTION, documentation-only)»), см. §4.5 O5. На результаты/вердикт/артефакт
  не влияет; расхождений REPORT.md и `qa\QA.md` по этому пункту больше нет.

**Явно НЕ выполнялось:** ssh/scp/adb/fastboot/kd, подпись, установка/прошивка, изменение
host/device, web, запись в `C:\kd\in.txt`/`secrets\`, запись в базу/подписанный оригинал.

---

## 9. Артефакты (инвентарь рабочей папки)

| Артефакт | Размер | Роль/содержимое |
|---|---|---|
| `out\qcdxkm8250-s4a-p1b.unsigned.sys` | 2905088 (`0x2c5400`) | **итоговый артефакт**; SHA1 `73720fb0...`, SHA256 `cd0fc039...`, cks `0x002d39ea` |
| `patch_me_init.py` | 25745 | патчер: guards base SHA1/SHA256/size, проверка старых байт, E1/E2/E3, strip cert, checksum; детерминирован/идемпотентен; docstring §E3 deviation (`:26-38`) |
| `verify_me_init.py` | 41930 | независимый верификатор C1-C10 (own checksum, exact diff, capstone, rollback note); `SUMMARY: 10/10 PASS`, `VERDICT: PASS` |
| `notes\research.md` | 37209 | task-1: полный FACT/HYPOTHESIS-анализ E1/E2/E3, PE, ring, KB, refutations |
| `notes\scan_p1b.py` + `notes\scan_out.txt` | 12900 + 17570 | воспроизводимый сканер (word/LDR/ADRP/BL scans, PE checksum) и его вывод |
| `qa\QA.md` | 21177 | task-3: VERDICT PASS 10/10, findings 0, наблюдения O1-O4 |
| `qa\verify_qa.py` + `qa\PLAN.md` | 39346 + 15759 | независимый QA-верификатор (8/8 PASS) и план Q1-Q13 |
| `qa\logs\` | 11 файлов | `verify_me_init.log`/`verify_me_init_final.log`, `verify_qa_pre.log`/`verify_qa_final.log`, `patch_run1.log`, `patch_run2.log`, `rebuild_control.log`, `refusal_corrupt.log`, `refusal_overwrite_base.log`, `refusal_trunc.log`, `repro_evidence.txt` |
| `PROGRESS.md` | — | журнал команды (ASCII), фактические прогоны/результаты |
| `REPORT.md` | этот файл | итоговый отчёт task-4 |
| База (read-only) | 2912864 (`0x2c7260`) | `C:\elish-pc\work\dev\d6-gpu-s4\out\qcdxkm8250.s4a-unsigned.sys`, SHA1 `ca149837...` (не изменена) |
| Подписанный оригинал (read-only) | 2907392 (`0x2c5d00`) | `C:\elish-pc\work\dev\signed\qcdxkm8250-s4a.sys`, SHA1 `460a6adb...` (не изменён) |

---

## 10. FACT / HYPOTHESIS — сводный индекс

| # | Утверждение | Метка | Evidence (path:line / RVA / file) |
|---|---|---|---|
| 1 | Выход size `0x2c5400`, SHA1 `73720fb0...`, SHA256 `cd0fc039...` | ФАКТ | scribe Get-FileHash; QA C0/C9 (`qa\QA.md:11-18`); verify C1/C2 |
| 2 | CheckSum `0x002cd1db -> 0x002d39ea` (valid, 3 метода) | ФАКТ | §6; QA C5; verify C4; `notes\research.md:275-291` |
| 3 | Security dir `(0x2c5400,0x1e60) -> (0,0)`; truncation `0x2c7260 -> 0x2c5400` | ФАКТ | §2.2; QA C3; bytes base/out |
| 4 | Ровно 11 differing bytes, 0 других | ФАКТ | §4.1; QA C6; scribe byte diff |
| 5 | E1 `0x70C8800C -> 0x70C8000B` @file `0x225818` (2 байта) | ФАКТ | §3.2; data word base/out; decompile `:268299-268301`; QA C7 |
| 6 | E2 `0x5280ADEB -> 0x52802DEB` @file `0x2256c8` (1 байт), store -> `param_2+4` | ФАКТ | §3.3; capstone chain 0x2b96b0/0x2b96c8/0x2b96d4; decompile `:268302-268304` |
| 7 | E3: literal `0x9100D020` = **0 hits**; real site `add x0,x14,#4` @RVA 0x2b97f8/file 0x2257f8 -> `add x0,x14,#0` | ФАКТ | §3.4; `notes\research.md:163-167,203-212`; QA C7; ds L107 |
| 8 | E3 правка даёт return `param_2+0x30` (12-dword пакет) | ФАКТ (статически) / HYPOTHESIS (runtime) | §3.4, §5.1; decompile `:268347`; QA C7/C8 |
| 9 | ME_INIT после патча = header + 11 payload dword (12 всего) | ФАКТ | §5.1; E1+E3+decompile `:268299-268347` |
| 10 | `ts_lo` остаётся d11 (pad), `ts_hi` вне пакета и перезаписывается следующим заголовком | ФАКТ кода / HYPOTHESIS семантики pad | §5.1-5.2; decompile `:268342-268346`, `:20477-20479`, `:20520-20522`; `notes\research.md:361-363` |
| 11 | Ring остаётся 37 dw, WPTR `0x25`, meta `0x00250402` (код резерва/трейлера не изменён) | РАСЧЁТ (статически) / HYPOTHESIS (runtime) | §5.3; `qcdxkm8250.c:264905,264985-265007,19993-20109`; reserver word @0x2b42f8 unchanged; 0 static hits for `0x00250402` |
| 12 | A650-ucode принимает count 11/mask 0x16F/pad `ts_lo`, CP_NOP(0), RPTR>1 | ГИПОТЕЗА | §5.3, §7.5, §8; ds §3.8; `notes\research.md:400-421` |
| 13 | Импорты: 4 DLL (ntoskrnl/HAL/ksecdd/WDFLDR) unchanged; не регрессия | ФАКТ | §2.2, §4.5 O2; QA C4 |
| 14 | Патч не меняет control flow/IRQL/locks/alloc/SEH/MMIO/DPC/log format; PE safe | ФАКТ (статически) | §4.4; QA C8; все non-PAGE секции identical |
| 15 | Артефакт не подписан/не установлен/не запускался; kd не использовался | ФАКТ | весь отчёт; `PROGRESS.md`; `qa\QA.md:346` |

---

## 11. Источники

- Отчёт T1: `notes\research.md` (полный анализ; ключевые разделы: §0 verdict, §1 E1, §2 E2 вкл.
  все 11 MOVZ, §3 E3, §4 PE, §5 constraints/ring/risks, §7 deviations D1-D6).
- Отчёт T3: `qa\QA.md` (PASS 10/10, findings 0, O1-O4, C1-C10, ring FACT/HYPOTHESIS);
  `qa\logs\` (сырые логи).
- T2-скрипты: `patch_me_init.py` (docstring/константы/guards), `verify_me_init.py`
  (C1-C10, E3 deviation, rollback note).
- Source-анализы: `C:\elish-pc\work\deepseek\20261107-232343-team-ti-meinit-ds.answer.md`
  §0 L14-17, §1 L24-48, §2.2 L61-64, §3.1 L88-90, §3.2 L92-94, §3.3 L96-107 (**L107** —
  «пересчитать/не патчить»), §3.4 L109-113, §3.5 L116-117, §3.6 L118-120, §3.7 L122-129,
  §3.8 L132-135, §7 L213-221;
  `C:\elish-pc\work\deepseek\20261107-232342-team-ti-meinit-gm.answer.md` §1.1 L51-70,
  §1.2 L74-100, §2.1 L110-141, §2.3 L159-192, §2.4 L193-203, §3.2-3.4 (и refutations D2/D3).
- Декомпиляция: `C:\elish-pc\data\xe\elish-gpu\work\qcdxkm8250.c`:
  `FUN_1402b9698` = L268290-268348 (header L268299-268301, mask L268302-268304,
  stores payload L268305-268333, ts L268334-268346, return L268347);
  caller L264895-265014 (length L264905, writer call L264985, emitters L264987/265004/265006,
  trailer L265007); `FUN_14001de28` L20449-20460; `FUN_14001de78` L20474-20488;
  `FUN_14001def8` L20509-20534.
- Образ: база/оригинал/выход (байты, PE-поля, capstone 5.0.7, python 3.13.7, pefile 2024.8.26);
  RVA/file offsets указаны в §1-§6.
- Стиль/метод предыдущего этапа: `C:\elish-pc\work\dev\d6-gpu-s4\REPORT.md`.
- Борда/ход работы: `PROGRESS.md` (фактические прогоны developer/QA/Lead, L13-L20);
  Team Task Board task-1..task-4.

---

*Отчёт подготовлен scribe (task-4) 2026-11-08 по фактическим артефактам T2/T3 и независимой
перепроверке scribe. Все хэши/размеры/смещения/слова получены из реальных файлов; runtime-риски
помечены HYPOTHESIS. Артефакт не подписан, не установлен и не запускался; ssh/scp/adb/fastboot/
kd/подпись/установка/web не использовались; база и подписанный оригинал не изменялись.*
