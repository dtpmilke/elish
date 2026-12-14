# REPORT: qcpep-lpi — бинарный патч qcpep8250.sys (LPI-нотификации при EPM=0)

Рабочий каталог: `C:\elish-pc\work\dev\qcpep-lpi`.
Оригинал только читался: `C:\elish-pc\work\dev\d3-pep\qcpep8250.src1216.sys`.
Планшет, kd, ssh, подпись не использовались. Выходной файл **не подписан**.

---

## 0. Короткий итог

| | |
|---|---|
| Исходник | `C:\elish-pc\work\dev\d3-pep\qcpep8250.src1216.sys` |
| SHA1 исходника | `1216D3CA2B8ABAF065079C6F3CFB5E0F239CE965` — совпадает с установленным 1216D3CA |
| Размер исходника | `0x22CCE0` (2 280 672) |
| **Основной выход** | `out\qcpep8250-lpi.unsigned.sys` |
| **SHA1 основного выхода** | **`99474EE8C5EF468904CB40D1C843A2576F54DDFA`** |
| PE CheckSum | `0x00230920` |
| Размер выхода | `0x22C400` (2 278 400) |
| Вариант без 0x01-gate | `out\qcpep8250-lpi-literal.unsigned.sys`, SHA1 `C526168DFE3EBAAD589FC3EB7E4F50DAA3E1C07B`, CheckSum `0x00235DD5` |

Патчи:

1. **RVA 0x215624**: `b.eq 0x140215638` → `nop` — при `EnableProcessorManagement=0` в
   `PEP_INFORMATION.AcceptProcessorNotification` всегда попадает `0x14007FAB0`, а не NULL.
2. **RVA 0x187250**, таблица нотификаций: у 16 не-LPI id обнулён handler. Дополнительно у
   соответствующих qword-handler'ов снят тип relocation `DIR64` → `ABSOLUTE`, иначе при
   переносе образа загрузчик прибавил бы delta к нулю и dispatcher вызвал бы мусорный указатель.
3. **RVA 0x80B54** (в основном выходе): `b.eq 0x80E00` → `b 0x80E00` в обработчике 0x01
   (QUERY_CAPABILITIES). Это предохранитель: при `DisablePCE=0` (значение INF и последнего
   снятого реестра) 0x01 иначе заходит в `0xEC670` и по цепочке
   `0xEA8F8 → 0xEA278 → 0xEA1D0 → 0xE9C68 → 0xF3AE8` доходит до того самого `0xF3B18`.
   Gate оставляет 0x01 «capabilities-only» и не трогает ни таблицу, ни LPI-обработчики.

Все проверки: `out\changes.txt`, `out\table_before.txt`, `out\table_after.txt`,
`out\reloc_before.txt`, `out\reloc_after.txt`, `out\disasm_*.txt`.
Независимая проверка: `python -I verify_qcpep_lpi.py` — PASS для обоих выходов.

---

## 1. Исходник, PE и подпись

### 1.1. ФАКТ: PE-разметка

`llvm-objdump -h` и собственный PE-парсер:

| Секция | RVA | VirtualSize | RawPtr | RawSize |
|---|---:|---:|---:|---:|
| `.text` | `0x00001000` | `0x1677C8` | `0x00000400` | `0x167800` |
| `.rdata` | `0x0016A000` | `0x018EE0` | `0x00167E00` | `0x019000` |
| `.data` | `0x00183000` | `0x052BE8` | `0x00180E00` | `0x043C00` |
| `.pdata` | `0x001D6000` | `0x004C50` | `0x001C4A00` | `0x004E00` |
| `PAGE` | `0x001DB000` | `0x059F50` | `0x001C9800` | `0x05A000` |
| `.reloc` | `0x00239000` | `0x006F54` | `0x00225400` | `0x007000` |

Примечание: в заголовке `.data` VirtualSize = `0x52BE8`, raw = `0x43C00`; handler-таблица и все
используемые RVA лежат в raw-части.
ImageBase = `0x140000000`, машина `0xAA64` (ARM64), PE32+ (`0x20B`).
Исходный PE CheckSum `0x00237CB6` — **сходится** с пересчётом (и с `pefile.generate_checksum()`).

### 1.2. ФАКТ: Authenticode

Security directory: file offset `0x22C400`, size `0x8E0`; сертификат занимает ровно
`0x22C400..0x22CCE0`, то есть до конца файла и до конца raw-данных последней секции.
В выходе:

* запись Security directory (`file 0x1A0`, 8 байт `00 c4 22 00 e0 08 00 00`) обнулена;
* файл обрезан до `0x22C400` (сертификат удалён);
* PE CheckSum пересчитан.

Выход **без подписи**; подпись/переподпись — координатор.

---

## 2. Патч A: RVA 0x215624, `b.eq` → `nop`

### 2.1. ФАКТ: байты и дизассемблер до/после

До (`out\disasm_before_2155e0.txt`):

```
14021561c: b9406fe8     ldr  w8, [sp, #0x6c]      ; EnableProcessorManagement
140215620: 7100011f     cmp  w8, #0x0
140215624: 540000a0     b.eq 0x140215638          ; EPM=0 -> NULL
140215628: d0fff348     adrp x8, 0x14007f000
14021562c: 912ac108     add  x8, x8, #0xab0        ; = 0x14007FAB0
140215630: f9003fe8     str  x8, [sp, #0x78]
140215634: 14000003     b    0x140215640
140215638: d2800008     mov  x8, #0x0
14021563c: f9003fe8     str  x8, [sp, #0x78]
140215640: f9403fe8     ldr  x8, [sp, #0x78]
140215644: f9004be8     str  x8, [sp, #0x90]      ; PEP_INFORMATION+0x10
```

После (`out\disasm_after_2155e0.txt`):

```
140215624: d503201f     nop
140215628: d0fff348     adrp x8, 0x14007f000
14021562c: 912ac108     add  x8, x8, #0xab0        ; 0x14007FAB0
140215630: f9003fe8     str  x8, [sp, #0x78]
140215634: 14000003     b    0x140215640
...
140215644: f9004be8     str  x8, [sp, #0x90]      ; PEP_INFORMATION+0x10
```

Байты: `file 0x00203E24`, RVA `0x215624`: `a0 00 00 54` → `1f 20 03 d5`.

### 2.2. ФАКТ: это действительно `PEP_INFORMATION+0x10`

`PEP_INFORMATION` (WDK `pep_x.h:1704-1716`):

```c
typedef struct _PEP_INFORMATION {
    USHORT Version;                         // +0x00
    USHORT Size;                            // +0x02
    PPEPCALLBACKNOTIFYDPM AcceptDeviceNotification;    // +0x08
    PPEPCALLBACKNOTIFYPPM AcceptProcessorNotification; // +0x10
    PPEPCALLBACKNOTIFYACPI AcceptAcpiNotification;     // +0x18
} PEP_INFORMATION;
```

В функции инициализации база структуры — `sp+0x80`:

```
1402155a0: 790103e8     strh w8, [sp, #0x80]      ; Version = 2
1402155a8: 790107e8     strh w8, [sp, #0x82]      ; Size = 0x20
1402155b4: f90047e8     str  x8, [sp, #0x88]      ; AcceptDeviceNotification = 0x14006C310
...
140215644: f9004be8     str  x8, [sp, #0x90]      ; AcceptProcessorNotification = +0x10
...
140215660: 910203e0     add  x0, sp, #0x80        ; &PEP_INFORMATION
14021566c: d63f0100     blr  x8                  ; PepSetInformation/PepRegister
```

### 2.3. ФАКТ: других ссылок на 0x14007FAB0 нет

Скан всех `ADRP` в `.text`/`PAGE`/`INIT`:

```
ADRP refs to 0x14007F000 page: ['0x215628']
```

То есть адрес `0x14007FAB0` материализуется только в этой точке. Других веток,
зависящих от `[sp+0x6c]` в этом окне, нет: `str` на `0x215604` (default 1), `ldr` на
`0x21561C`, `cmp` на `0x215620`, `b.eq` на `0x215624` — единственное использование.

### 2.4. Смысл

`EnableProcessorManagement` остаётся 0 (мы не меняем ни реестр, ни `str`/`cmp`).
Меняется только то, что при 0 в callback попадает `0x14007FAB0`, а не NULL.
CPU/DCVS-инициализация по-прежнему не включается.

---

## 3. Патч B: таблица нотификаций RVA 0x187250

### 3.1. ФАКТ: формат и индексация

Запись 16 байт: `{ULONG id; ULONG reserved; ULONG64 handler}`. Таблица лежит в `.data`,
`file 0x185050`, ровно `0x2C` записей (id 0x00..0x2B). Для всех записей поле `id`
совпадает с индексом; handler — VA (`0x140000000 + RVA`).

Проверка id=0x22:

```
entry RVA 0x187470, file 0x185270:
  id      = 0x22
  reserved= 0
  handler = 0x000000014007FEB0  (RVA 0x7FEB0)
```

(В отчёте-разборе было «0x40007FEB0» — это опечатка; фактически `0x14007FEB0`.)

### 3.2. ФАКТ: dispatcher 0x7FAB0

```
14007fae8: d2800208     mov  x8, #0x10
14007faec: 9b087d29     mul  x9, x9, x8          ; id * 16
14007faf0: 90000848     adrp x8, 0x140187000
14007faf4: 91094108     add  x8, x8, #0x250      ; table base
14007faf8: 8b090108     add  x8, x8, x9
14007fafc: 91002108     add  x8, x8, #0x8
14007fb00: f9400108     ldr  x8, [x8]            ; handler
14007fb04: f100011f     cmp  x8, #0x0
14007fb08: 54000061     b.ne 0x14007fb14
14007fb0c: 52800000     mov  w0, #0x0            ; NULL -> FALSE
14007fb10: 14000070     b    0x14007fcd0
...
14007fcb8: d63f0100     blr  x8                  ; call handler
14007fccc: 52800020     mov  w0, #0x1            ; handled -> TRUE
```

Следовательно, **NULL-handler безопасен**: dispatcher проверяет его до вызова и
возвращает 0, не переходя по NULL. Это подтверждено и кодом, и тем, что таблица
содержит нули для id 0x00, 0x02–0x08 и т.д. — эти id уже сейчас обрабатываются как
«не поддержано».

Таблица используется только dispatcher'ом: скан `ADRP 0x140187000` + `ADD #0x250`
даёт ровно три точки — `0x7FAF4`, `0x7FB28`, `0x7FC98`, все внутри 0x7FAB0.

### 3.3. ФАКТ: что обнулено и что оставлено

Оставлены (KEEP):

| id | имя (WDK) | handler |
|---:|---|---:|
| 0x01 | PEP_NOTIFY_PPM_QUERY_CAPABILITIES | `0x140080AE0` |
| 0x22 | PEP_NOTIFY_PPM_LPI_SUPPORTED | `0x14007FEB0` |
| 0x23 | PEP_NOTIFY_PPM_LPI_PROCESSOR_STATES | `0x14007FEE0` |
| 0x24 | PEP_NOTIFY_PPM_LPI_COORDINATED_STATES | `0x1400801D0` |
| 0x25 | PEP_NOTIFY_PPM_LPI_PRE_EXECUTE | `0x140080750` |
| 0x26 | PEP_NOTIFY_PPM_LPI_COMPLETE | `0x140080920` |
| 0x27 | PEP_NOTIFY_PPM_ENTER_SYSTEM_STATE | `0x140080450` |
| 0x28 | PEP_NOTIFY_PPM_RESUME_FROM_SYSTEM_STATE | `0x1400805D0` |

Обнулены (ZERO), 16 записей:

| id | имя (WDK) | старый handler |
|---:|---|---:|
| 0x09 | QUERY_FEEDBACK_COUNTERS | `0x1400ED5D0` |
| 0x0A | FEEDBACK_READ | `0x1400ED300` |
| 0x0B | QUERY_PERF_CAPABILITIES | `0x1400ECAE0` |
| 0x0C | PERF_CONSTRAINTS | `0x1400ECB20` |
| 0x0E | PARK_SELECTION | `0x1400EEE60` |
| 0x11 | QUERY_LP_SETTINGS | `0x140080E80` |
| 0x17 | QUERY_PLATFORM_STATE_RESIDENCIES | `0x140035D30` |
| 0x18 | QUERY_VETO_REASONS | `0x14002A750` |
| 0x19 | QUERY_VETO_REASON | `0x14002AA10` |
| 0x1A | ENUMERATE_BOOT_VETOES | `0x14002AB90` |
| 0x1F | PARK_SELECTION_V2 | `0x1400ED870` |
| 0x20 | PARK_MASK | `0x1400ED780` |
| 0x21 | PERF_CHECK_COMPLETE | `0x1400ED8F0` |
| 0x29 | QUERY_DISCRETE_PERF_STATES | `0x1400ED9A0` |
| 0x2A | QUERY_DOMAIN_INFO | `0x1400EDBE0` |
| 0x2B | PERF_SET_STATE | `0x1400EDCF0` |

Для остальных id (0x00, 0x02–0x08, 0x0D, 0x0F, 0x10, 0x12–0x16, 0x1B–0x1E)
handler в таблице уже был 0.

### 3.4. КРИТИЧНО: relocation handler'ов

**ФАКТ:** каждый ненулевой handler qword имеет base relocation `IMAGE_REL_BASED_DIR64`
(тип 0xA) по адресу `RVA handler = entry_rva + 8`. Например, id 0x09:
`RVA 0x1872E8`, relocation entry `file 0x226A38`, слово `0xA2E8`.

Если просто обнулить qword, при загрузке образа не по предпочтительному адресу
загрузчик применит DIR64: `0 + delta = delta` — и dispatcher увидит не NULL, а
мусорный указатель, вызовет его и получит падение. Поэтому в патче для каждого
обнуляемого handler'а **тип relocation заменён на `ABSOLUTE` (0)** с сохранением
offset:

```
0xA2E8 -> 0x02E8   (id 0x09, file 0x226A38)
...
0xA508 -> 0x0508   (id 0x2B, file 0x226A64)
```

Все 16 записей перечислены в `out\changes.txt`; после патча `reloc_after.txt`
показывает тип 0 для обнулённых и тип 0xA для оставленных (0x01, 0x22–0x28).
Размер `.reloc` и блоков не менялся.

---

## 4. Дополнительный патч C: 0x01 gate (почему он нужен)

### 4.1. ФАКТ: `DisablePCE=0` в INF и в последнем снятом реестре

* `data\share\drv\kona\Drivers\SOC\PowerManagement\qcpep.wd8250.inf:158`:
  `HKR, Parameters, DisablePCE, 0x00010001, 0`
* `work\runs\audit-20261106\svc-params.txt:28`:
  `DisablePCE REG_DWORD 0x0`

В таблице параметров драйвера (RVA `0x187A40`, указатель на неё — qword по
`RVA 0x187A20`) запись id 0x28: имя `DisablePCE`, default = 1.
Код инициализации (`PAGE`, около `0x2053E8`):

```
1402053e8: b9401be8     ldr  w8, [sp, #0x18]      ; DisablePCE
1402053ec: 7100051f     cmp  w8, #0x1
1402053f0: 54000101     b.ne 0x140205410
1402053f4: ...          strb #0, [0x18343F]       ; DisablePCE=1 -> flag=0
...
140205410: ...          strb #1, [0x18343F]       ; DisablePCE!=1 -> flag=1
```

То есть при живом `DisablePCE=0` флаг `[0x18343F]` = 1, а не 0.

### 4.2. ФАКТ: при flag=1 обработчик 0x01 заходит в perf/domain init

`0x140080AE0` (0x01 handler):

```
140080b44: adrp x8, 0x140183000
140080b48: ldrb w8, [x8, #0x43f]      ; flag
140080b4c: mov  w8, w8
140080b50: cmp  w8, #0x0
140080b54: 54001560     b.eq 0x140080e00 ; flag=0 -> capabilities-only
140080b58: ...                          ; flag=1 -> 0xEC670
140080b64: 9401aec3     bl   0x1400ec670
```

### 4.3. ФАКТ: цепочка 0x01 → 0xF3B18

Статически прослежены две ветки от `0xEC670` до `0xF3AE8` (внутри неё — `0xF3B18`):

```
0xEC670  (0xEC690) -> 0xEA8F8
0xEA8F8  (0xEAB04) -> 0xEA278
0xEA278  (0xEA298) -> 0xEA1D0
0xEA1D0  (0xEA214) -> 0xE9C68
0xE9C68  (0xE9CD4) -> 0xF3AE8
0xF3AE8  +0x30     -> 0xF3B18   ldr x9,[x8,#8]  ; [0x1CD310] == NULL -> fault
```

и вторая:

```
0xEC670  (0xEC6F8) -> 0xEADF0
0xEADF0  (0xEAEB0) -> 0xE9C68 -> 0xF3AE8 -> 0xF3B18
```

Это тот же самый `qcpep+0xF3B18`, который давал `0x7E` при `EnableProcessorManagement=1`.
Именно поэтому **literal-вариант (только NOP + обнуление 16 handler'ов) небезопасен при
`DisablePCE=0`**: 0x01 — одна из первых processor-нотификаций, и она может упасть до того,
как дойдёт до LPI.

### 4.4. Что делает gate

`RVA 0x80B54`, `file 0x7FF54`:

```
до:   60 15 00 54   b.eq 0x140080e00
после: ab 00 00 14   b    0x140080e00
```

Теперь 0x01 **всегда** идёт в capabilities-only ветку, независимо от `DisablePCE`:

* не вызывает `0xEC670`;
* не доходит до `0xEA8F8/0xEA278/0xEA1D0/0xE9C68/0xF3AE8`;
* по-прежнему заполняет `PEP_PPM_QUERY_CAPABILITIES` (FeedbackCounterCount=2,
  IdleStateCount=0, PerformanceStatesSupported=0, ParkingSupported=…,
  DiscretePerformanceStateCount=…) и возвращает управление.

Табличный handler 0x01 **не обнулён**; LPI-обработчики 0x22–0x28 не тронуты.
Глобальный флаг `[0x18343F]` и его второй потребитель (`0x4DD30`) не меняются —
gate локализован в 0x01.

Если на планшете `DisablePCE=1` (или значение отсутствует → default 1), literal-вариант
тоже безопасен; gate в этом случае просто дублирует уже существующую ветку. Основной
выход собран с gate, чтобы не зависеть от реестра.

---

## 5. Что происходит в 0x7FAB0 для разных id

`w1` = notification id, `x0` = PEP handle, `x2` = data. Dispatcher:

| id | handler | поведение |
|---:|---|---|
| 0x01 | `0x140080AE0` | capabilities; с gate — capability-only; возвращает TRUE |
| 0x09–0x0C, 0x0E, 0x11, 0x17–0x1A, 0x1F–0x21, 0x29–0x2B | 0 (NULL) | dispatcher видит NULL и возвращает 0 (FALSE), handler не вызывается |
| 0x22–0x28 | LPI handlers | вызываются; 0x22 пишет `OverrideLpiStates=0`, 0x23/0x24 заполняют `ctx+0x618/0x628`, 0x25 идёт в pre-execute, 0x26 — complete, 0x27/0x28 — system state |
| 0x00, 0x02–0x08, 0x0D, 0x0F, 0x10, 0x12–0x16, 0x1B–0x1E | 0 (NULL) | возврат 0 |
| ≥ 0x2C | вне таблицы | возврат 0 (`cmp x8,#0x2c; b.lo`) |

Важно: после патча PoFx всё равно может **вызывать** 0x7FAB0 с id 0x09 и т.п.;
это нормально. Отличие в том, что dispatcher возвращает 0 **до** вызова handler'а.
Точка `bu qcpep8250+0x7FAB0` будет срабатывать и на этих id — смотреть `w1` и
убедиться, что дальше не идёт вызов соответствующего handler'а.

---

## 6. Почему 0x7E не будет

**ФАКТ:** `0x7E` был на `qcpep+0xF3B18` — это `ldr x9,[x8,#8]` внутри `0xF3AE8`,
где `x8 = [0x1CD310] + index*0x60`; при `[0x1CD310] == NULL` читается адрес
`index*0x60+8` и получается исключение.

**ФАКТ:** в 0xF3AE8 ведут только perf/domain-пути: прямые `BL` на `0xF3AE8`/`0xE9C68`
есть в `0xE9CD4`, `0xEA214`, `0xEAEB0`; в диапазоне LPI-обработчиков `0x7FEB0..0x80920`
таких `BL` нет.

**С gate:**

1. 0x01 не заходит в `0xEC670` → цепочки `0xEA8F8/0xEA278/0xEA1D0/0xE9C68` и
   `0xEADF0/0xEAEB0/0xE9C68` не исполняются.
2. Все 16 perf/domain handler'ов = NULL → dispatcher возвращает 0, не вызывая их.
3. Остаются только 0x01 (capabilities-only) и 0x22–0x28 (LPI). Они не обращаются к
   `[0x1CD310]` и не вызывают `0xF3AE8`.

**Остаточный риск (гипотеза):** 0x25 (`0x80750`) → `0x26A88` → mode-callback
(`mode+0x40`) может быть завязан на SM8150-таблицы TCS/клоков. Это уже не `0xF3B18`,
но может дать зависание/другой bugcheck. Поэтому первый запуск — только под kd,
с точками на 0x80750/0x26A88/0x15DB0/0x30B10/0x2F788/0x2FFC8.

**Остаточный риск (гипотеза):** 0x01 с gate всё ещё рапортует
`FeedbackCounterCount=2`; если PoFx пришлёт 0x09/0x0A, они вернут FALSE. По
decompiled `fxppm-26100.4202.c:26450-26474` и `:26162-26170` это приводит к
WPP-записи и ошибке запроса, а не к bugcheck. При первом прогоне проверить, что
нет `0x7E/0x14E` и что LPI-нотификации всё равно доставляются.

---

## 7. Риски

1. **0x25 / mode-callback.** Главный оставшийся риск: SM8150-таблицы TCS/клоков.
   Первый запуск — под kd; при `0x7E`, `0x14E`, зависании — откат.
2. **0x01 gate и capabilities.** После gate `PerformanceStatesSupported=0`;
   `FeedbackCounterCount=2` остаётся. 0x09/0x0A вернут FALSE. Это ожидаемо при EPM=0,
   но проверить в kd, что PoFx не считает это фатальным.
3. **ParkingSupported.** 0x01 по-прежнему выставляет его из `[0x187248]`; если 1,
   PoFx может прислать 0x0E/0x1F/0x20, которые теперь NULL → FALSE. При EPM=0 parking
   не должен использоваться; проверить отсутствие ошибок в kd.
4. **Подпись.** Выход без подписи; после подписи SHA1/CheckSum изменятся. Ставить
   только подписанный координатором файл.
5. **Реестр.** `DisablePCE` не менялся; gate делает его значение несущественным для
   0x01. Остальные параметры — `EnableProcessorManagement=0`, `EnableACPILPIPEP=1`,
   `DisableSystemLPM=0` — не трогаются.
6. **Relocation.** Обработана: 16 qword'ов переведены в ABSOLUTE. Если координатор
   будет править таблицу ещё раз, нельзя просто обнулять handler без снятия DIR64.
7. **PE-структура.** Патч не меняет `ImageBase`, не добавляет секций, не трогает `.reloc`
   размеры; PE CheckSum сходится с `pefile`.

---

## 8. План проверки под kd

### 8.1. Символы и база

```
lm m qcpep*
lm m fxppm
.reload
```

`bu`, а не `bp`: qcpep загрузочный.

### 8.2. Точки останова

```
bu qcpep8250+0x7FAB0 ".echo ACCEPT id=0x%x; r w1; g"
bu qcpep8250+0x80B54 ".echo GATE_BRANCH; g"
bu qcpep8250+0x80E00 ".echo CAPS_ONLY; g"
bu qcpep8250+0x80B64 ".echo BAD_EC670_CALL; kb; g"     ; после gate НЕ должна срабатывать
bu qcpep8250+0xEC670 ".echo BAD_INIT; kb; g"           ; после gate НЕ должна срабатывать
bu qcpep8250+0x80750 ".echo LPI_PRE; r x0; dd @x0 L2; dq @x0+8 L1; g"
bu qcpep8250+0x26A88 ".echo MODE; dq @x1+0x10 L1; g"
bu qcpep8250+0x15DB0 ".echo DRIPS; kb; g"
bu qcpep8250+0x30B10 ".echo AMC; r x0; dd @x0+0x98 L1; g"
bu qcpep8250+0x2F788 ".echo PRM_2F788; g"
bu qcpep8250+0x2FFC8 ".echo PRM_2FFC8; g"
```

Ожидаемо:

* на 0x7FAB0 — id 0x01, 0x22, 0x23, 0x24, 0x25, 0x26 (и, возможно, 0x09/0x0A);
* 0x80B54/0x80E00 — срабатывают; 0x80B64/0xEC670 — **не** срабатывают;
* 0x80750 — только после 0x24 и при выборе coordinated state;
* 0x26A88 — mode dispatcher; `[x1+0x10]` — mode, `poi(@x1+0x10)+0x40` — реальный callback;
* 0x15DB0 — вход platform/DRIPS (LPR callback);
* 0x30B10 — sleep AMC; `[x0+0x98]` — count sleep-наборов.

### 8.3. Чтение ctx

`ctx = qcpep8250+0x1C7780`:

```
dq qcpep8250+0x1C7780+0x618 L1    ; processor records
dd qcpep8250+0x1C7780+0x620 L1    ; processor count
dq qcpep8250+0x1C7780+0x628 L1    ; coordinated states
dd qcpep8250+0x1C7780+0x630 L1    ; coordinated count
```

Трактовка:

* `+0x620 == 0` → 0x23 не обрабатывался;
* `+0x630 == 0` → 0x24 не обрабатывался;
* оба 0 → callback всё ещё не доставляет LPI (смотреть 0x7FAB0 и gate);
* `+0x630 != 0` → 0x24 дошёл; можно идти по массиву `poi(+0x628)`.

Дополнительно:

```
dx nt!PpmPlatformStates
dx nt!PpmDripsStateIndex
!ppmidle
```

### 8.4. Как читать результат

| Наблюдение | Вывод |
|---|---|
| 0x80B64/0xEC670 сработали | gate не применился / не тот файл |
| 0x7FAB0 есть 0x22–0x24, `ctx+0x630 != 0` | LPI-нотификации доставляются |
| 0x80750 не срабатывает, `PpmPlatformStates == 0` | проблема выше qcpep: `_LPI`/`RegisterIdleComplete`, не 0x80750 |
| 0x80750 срабатывает, `[x0] == 0xC0000001` | mode-callback отказал; смотреть 0x26A88/mode |
| 0x15DB0/0x30B10 не срабатывают | платформенное состояние не выбрано; смотреть PpmPlatformStates/eligibility |
| `0x7E`, `0x14E`, зависание | откат |

---

## 9. Откат

1. Вернуть исходный подписанный `qcpep8250.sys` (SHA1 `1216D3CA2B8ABAF065079C6F3CFB5E0F239CE965`)
   из `work\dev\d3-pep\qcpep8250.src1216.sys` (копия сохранится у координатора).
2. Реестр (обе копии — service и `Enum\…\Device Parameters\Parameters`):
   `EnableProcessorManagement=0`, `EnableACPILPIPEP=1`, `DisableSystemLPM=0`.
   `DisablePCE` не обязателен для отката; gate в откате не участвует.
3. Загрузить старый образ (`win-p36-20261105` — бэкап раздела `win`); ничего не
   прошивать в разделы.
4. Если после отката остался `0x7E` — вернуть и `DisablePCE` к прежнему значению
   (0), проверить `StartOverride`, как обычно.

---

## 10. Воспроизводимость

```
cd C:\elish-pc\work\dev\qcpep-lpi
python -I patch_qcpep_lpi.py            # основной выход + literal-вариант
python -I verify_qcpep_lpi.py           # независимая проверка обоих
```

Один запуск создаёт оба файла: основной (с gate) и literal-вариант (без gate, для
сравнения/отката). Для боевого запуска рекомендуется основной.

Артефакты:

| Файл | Что |
|---|---|
| `out\qcpep8250-lpi.unsigned.sys` | основной (gate) |
| `out\qcpep8250-lpi-literal.unsigned.sys` | literal, без gate |
| `out\changes.txt` | полный список изменённых байт (offset, RVA, old→new) |
| `out\table_before.txt`, `table_after.txt` | таблица до/после |
| `out\reloc_before.txt`, `reloc_after.txt` | relocation-записи до/после |
| `out\disasm_before_2155e0.txt`, `disasm_after_2155e0.txt` | дизассемблер 0x2155E0 |
| `out\disasm_dispatcher.txt` | 0x7FAB0 |
| `out\disasm_gate_01.txt` | 0x80B54 после gate |
| `out\patch_run.log`, `verify_run.log` | логи прогонов |
| `out\patch.json` | машиночитаемая сводка |

---

## 11. Изменённые байты (сводка)

Полный список — `out\changes.txt`. Ключевое:

| file off | RVA | size | old → new | что |
|---|---:|---:|---|---|
| `0x00203E24` | `0x215624` | 4 | `a0 00 00 54` → `1f 20 03 d5` | `b.eq` → `nop` |
| `0x0007FF54` | `0x080B54` | 4 | `60 15 00 54` → `ab 00 00 14` | 0x01 `b.eq` → `b` (только gate-вариант) |
| `0x000001A0` | — | 8 | `00 c4 22 00 e0 08 00 00` → `00…00` | Security directory |
| `0x00000150` | — | 4 | `b6 7c 23 00` → `20 09 23 00` | PE CheckSum (gate-вариант) |

16 handler qword'ов (file offset / RVA самого qword'а = entry_rva+8 / old → 0):

| file off | RVA | old handler |
|---|---:|---:|
| `0x001850E8` | `0x1872E8` | `0x1400ED5D0` |
| `0x001850F8` | `0x1872F8` | `0x1400ED300` |
| `0x00185108` | `0x187308` | `0x1400ECAE0` |
| `0x00185118` | `0x187318` | `0x1400ECB20` |
| `0x00185138` | `0x187338` | `0x1400EEE60` |
| `0x00185168` | `0x187368` | `0x140080E80` |
| `0x001851C8` | `0x1873C8` | `0x140035D30` |
| `0x001851D8` | `0x1873D8` | `0x14002A750` |
| `0x001851E8` | `0x1873E8` | `0x14002AA10` |
| `0x001851F8` | `0x1873F8` | `0x14002AB90` |
| `0x00185248` | `0x187448` | `0x1400ED870` |
| `0x00185258` | `0x187458` | `0x1400ED780` |
| `0x00185268` | `0x187468` | `0x1400ED8F0` |
| `0x001852E8` | `0x1874E8` | `0x1400ED9A0` |
| `0x001852F8` | `0x1874F8` | `0x1400EDBE0` |
| `0x00185308` | `0x187508` | `0x1400EDCF0` |

16 relocation-слов (file offset / old → new):

```
0x226A38  a2e8 -> 02e8     0x226A3A  a2f8 -> 02f8
0x226A3C  a308 -> 0308     0x226A3E  a318 -> 0318
0x226A40  a338 -> 0338     0x226A42  a368 -> 0368
0x226A44  a3c8 -> 03c8     0x226A46  a3d8 -> 03d8
0x226A48  a3e8 -> 03e8     0x226A4A  a3f8 -> 03f8
0x226A4C  a448 -> 0448     0x226A4E  a458 -> 0458
0x226A50  a468 -> 0468     0x226A60  a4e8 -> 04e8
0x226A62  a4f8 -> 04f8     0x226A64  a508 -> 0508
```

---

## 12. Факты и гипотезы (сводка)

### ФАКТ

* Исходник SHA1 = `1216D3CA…`, PE CheckSum сходится, сертификат ровно в конце.
* RVA 0x215624 — `b.eq`, при EPM=0 пишет NULL в `PEP_INFORMATION+0x10`; fall-through
  пишет `0x14007FAB0`; это единственная материализация адреса.
* Таблица 0x187250: 16-байтовые записи, id совпадает с индексом; 0x22 → `0x14007FEB0`.
* Dispatcher 0x7FAB0 проверяет handler на NULL и возвращает 0; при вызове — TRUE.
* 16 qword'ов имеют DIR64 relocations; без их снятия нули unsafe при relocation.
* `DisablePCE=0` в INF и в последнем снятом реестре; код ставит `[0x18343F]=1`.
* При flag=1 0x01 вызывает 0xEC670; статически есть путь до 0xF3B18 через
  0xEA8F8/0xEA278/0xEA1D0/0xE9C68 и через 0xEADF0/0xEAEB0/0xE9C68.
* Gate 0x80B54 `b.eq`→`b` отрезает 0xEC670; выходной файл проверен, CheckSum сходится.

### ГИПОТЕЗА

* Текущий lpiS3-образ всё ещё имеет `DisablePCE=0` (в новых фактах он не перечислен;
  проверить в реестре). Если 1/отсутствует — gate избыточен, но не вреден.
* После патча PoFx начнёт доставлять 0x22–0x24, qcpep заполнит `ctx+0x618/0x628`,
  и 0x25 дойдёт до 0x80750. Проверяется в kd по `ctx+0x630` и точкам.
* 0x26A88/mode-callback не упадёт на SM8150-таблицах. Это главный оставшийся риск;
  проверять первым.
* 0x09/0x0A с NULL-handler вернут FALSE, и fxppm это переживёт (по decompiled коду —
  WPP-запись и ошибка запроса). Проверить отсутствие 0x7E/0x14E.

---

## 13. Что не делалось

* Планшет, adb/fastboot/ssh/kd не трогались.
* Оригинал не изменялся; подпись не накладывалась.
* `EnableProcessorManagement` не менялся; SM8150 perf/domain init не включался.
* `docs/`, `secrets/`, `C:\kd\in.txt` не трогались.
