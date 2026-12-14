# elishnt — статические доказательства правок раунда 4

> **Раунд 5:** файл исторический. Номера строк дизассемблера ниже относятся
> к сборке раунда 4 (62 976 байт). Текущий `evidence\elishnt.disasm.txt` —
> от сборки раунда 5 (83 456 байт); доказательства раунда 5 — в
> `REPORT.md` §11 и `evidence\RVA-EVIDENCE.md` §7.

Сборка: `out\elishnt.unsigned.sys`, 62 976 байт, SHA1
`f9c0a3b8bb85117186e08c40fc6e32be3be34940`;
`src\elishnt.c` SHA1 `b1185ae77c4c264332367924b75242b1e50b9f21`.
PE: ARM64, NATIVE, `SizeOfImage=0x13000`, `TimeDateStamp=0x6AEE375E`
(`out\pe.txt`). Дизассемблер: `llvm-objdump -d` (LLVM 21.1.5),
`evidence\elishnt.disasm.txt`; номера строк ниже — по этому файлу,
адреса — по `out\elishnt.map`.

Устройство/установка/подпись в этой роли недоступны: всё ниже — только
исходник, дизассемблер и PE.

## 1. Единственная точка файлового I/O — `LogWrite`

Все ссылки на импорт-танки `ZwCreateFile`/`ZwWriteFile`/
`ZwFlushBuffersFile` в собранном образе (адреса танков:
`__imp_ZwCreateFile=0x14000f980`, `__imp_ZwWriteFile=0x14000f9c8`,
`__imp_ZwFlushBuffersFile=0x14000f990`):

| Строка disasm | Адрес | Инструкция | Функция |
|---|---|---|---|
| 3330 | `0x1400043ec` | `ldr x9,[x9,#0x980]` (`ZwCreateFile`) | `LogWrite` (`0x140004340`) |
| 3346 | `0x14000442c` | `ldr x8,[x8,#0x9c8]` (`ZwWriteFile`) | `LogWrite` |
| 3355 | `0x140004450` | `ldr x8,[x8,#0x990]` (`ZwFlushBuffersFile`) | `LogWrite` |

Других ссылок на эти три танка в дизассемблере нет (`Select-String` по
`#0x980|#0x9c8|#0x990` даёт ровно эти три строки). Значит, если
`LogWrite` не доходит до `ZwCreateFile`, файловых операций нет вообще.

`ZwSetValueKey` (`__imp=0x14000f9b8`) используется ровно в одной
инструкции — строка 3466, `0x14000460c`, функция `RegSetDword`
(`0x1400045d4`). Вызовы `RegSetDword` — только строки 1158 и 2316,
обе внутри `DispPnp` (там инлайн `Start`, arm/clear `Guard`). В
`ThreadProc` вызовов `RegSetDword`/`ZwSetValueKey` нет.

## 2. Гейт `SleepIoSuppressed` в `LogWrite`

Исходник: `src\elishnt.c:403`–`:408`

```c
if (E->SleepFlush) return FALSE;
if (E->Stopping) return FALSE;
return (E->DisplayKnown && E->DisplayValue == 0);
```

Дизассемблер `LogWrite`:

```
3297: 140004368: ldr  w8,[x0,#0x28]      ; SleepFlush
3299: 140004370: cbnz w8, 0x14000437c    ; !=0 -> старый режим, I/O разрешён
3300: 140004374: ldrb w8,[x0,#0x5d]      ; Stopping
3301: 140004378: cbz  w8, 0x1400044dc    ; ==0 -> проверить display
...
3390: 1400044dc: ldrb w8,[x0,#0x4f8]     ; DisplayKnown
3391: 1400044e0: cbz  w8, 0x14000437c    ; unknown -> I/O разрешён
3392: 1400044e4: ldr  w8,[x0,#0x4f0]     ; DisplayValue
3393: 1400044e8: cbnz w8, 0x14000437c    ; !=0 (on) -> I/O разрешён
3394..3396: DeferAppend (memcpy), return 0
```

То есть при `SleepFlush==0`, `Stopping==0`, `DisplayKnown!=0`,
`DisplayValue==0` управление уходит в `DeferAppend` (копирование в
`DeferBuf`), а не в `ZwCreateFile` (строка 3330). Ни `ZwWriteFile`, ни
`ZwFlushBuffersFile` в этой ветке недостижимы.

## 3. Гейт в `FlushLogEx`

Исходник: `src\elishnt.c:1136`–`:1139` (ранний `return` до
`FlushDeferred`/форматирования).

```
8641: 1400096e8: ldr  w8,[x0,#0x28]      ; SleepFlush
8644: 1400096f4: cbz  w8, 0x140009708    ; ==0 -> проверить Stopping
8649: 140009708: ldrb w8,[x0,#0x5d]      ; Stopping
8650: 14000970c: cbz  w8, 0x14000ce84    ; ==0 -> проверить display
...
12200: 14000ce84: ldrb w8,[x24,#0x4f8]   ; DisplayKnown
12201: 14000ce88: cbz  w8, 0x140009710   ; unknown -> I/O разрешён
12202: 14000ce8c: ldr  w8,[x24,#0x4f0]   ; DisplayValue
12203: 14000ce90: cbnz w8, 0x140009710   ; on -> I/O разрешён
12204: 14000ce94: b 0x14000ce64          ; иначе epilogue, без I/O
```

Значит, при display off `FlushLogEx` не доходит ни до `FlushDeferred`, ни
до `LogWrite` — ни `ZwCreateFile`, ни `ZwWriteFile`, ни
`ZwFlushBuffersFile`.

Периодический flush в `ThreadProc` тоже обёрнут гейтом
(`src\elishnt.c:1466`–`:1473`):

```
12464: 14000d2a4: ldr  w8,[x19,#0x28]    ; SleepFlush
12465: 14000d2a8: cbnz w8, 0x14000d370   ; -> вычислить период
12466: 14000d2ac: ldrb w8,[x19,#0x5d]    ; Stopping
12467: 14000d2b0: cbnz w8, 0x14000d370
12468: 14000d2b4: ldrb w8,[x19,#0x4f8]   ; DisplayKnown
12469: 14000d2b8: cbz  w8, 0x14000d370
12470: 14000d2bc: ldr  w8,[x19,#0x4f0]   ; DisplayValue
12471: 14000d2c0: cbnz w8, 0x14000d370
12472: 14000d2c4: b 0x14000cef0          ; display off -> назад в цикл
```

## 4. Sleeptick: запись только в ring

Исходник: sleeptick пишет `AppendRecord(...SRC_SLEEPTICK...)`
(`src\elishnt.c:1427`–`:1428`), затем разрешает `FlushLog` только если
гейт открыт (`:1431`–`:1434`).

```
12654: 14000d59c: ... AppendRecord(SRC_SLEEPTICK=6): mov w8,#6; strb [x9,#0x2c]
12675: 14000d5f0: ldr  w8,[x19,#0x28]    ; SleepFlush
12678: 14000d5fc: cbnz w8, 0x14000d160   ; 1 -> старый flush
12679: 14000d600: ldrb w8,[x19,#0x5d]    ; Stopping
12680: 14000d604: cbnz w8, 0x14000d160
12681: 14000d608: ldrb w8,[x19,#0x4f8]   ; DisplayKnown
12682: 14000d60c: cbz  w8, 0x14000d160
12683: 14000d610: ldr  w8,[x19,#0x4f0]   ; DisplayValue
12684: 14000d614: cbnz w8, 0x14000d160
12685: 14000d618: b 0x14000d194          ; display off -> без flush
```

`0x14000d160` — общий вызов `FlushLogEx(E,TRUE,0)` (строка 12386);
до него при display off управление не доходит.

## 5. Сброс при включении экрана: DrainAll

Исходник: `src\elishnt.c:1379`–`:1389` — после первого сэмпла
(`ReadValues`, строка 12314) и записи `src=display` вызывается
`FlushLogEx(E, TRUE, TRUE)`.

```
12340: 14000d0b4: ldr  w8,[x19,#0x4f0]   ; DisplayValue
12341: 14000d0b8: cbz  w8, 0x14000d0ec    ; ==0 -> w2=0 (старое поведение)
12343: 14000d0c0: mov  w2,#1              ; DisplayValue!=0 -> DrainAll=1
12356: 14000d0f4: mov  x0,x19
12357: 14000d0f8: mov  w1,#1              ; Flush=TRUE
12358: 14000d0fc: bl   0x1400096c0        ; FlushLogEx(E,1,1) — дренаж всего ring
```

`DrainAll` в `FlushLogEx` (`src\elishnt.c:1155`, `:1193`) игнорирует
`LogLines` и повторяет запись пачек, пока `WriteSeq != FlushedSeq`.

## 6. Stop: единственное исключение

Исходник: `src\elishnt.c:1864`–`:1894` — `Stopping=TRUE` до остановки
потока, затем `FlushLogEx(E, TRUE, TRUE)` и `# elishnt stop`, в конце
`Stopping=FALSE`.

```
3066: 140003fcc: strb w8,[x19,#0x5d]      ; Stopping=1
3097: 140004048: mov  x0,x19
3098: 14000404c: mov  w1,#1
3099: 140004050: mov  w2,#1
3100: 140004054: bl   0x1400096c0         ; FlushLogEx(E,1,1)
3258: 1400042cc: bl   0x140004340         ; LogWrite("# elishnt stop",...,TRUE)
3260: 1400042d4: strh wzr,[x19,#0x5c]     ; Started=0, Stopping=0
```

Это соответствует заданию: накопленное сбрасывается и при Stop, даже если
экран ещё погашен. Других обходов гейта нет.

## 7. Ёмкость на 1 час сна

`SAMPLE_REC` = 56 байт (8+8+4+4+4+12+4×1+2+2+4, выравнивание 8).
Ring: `RING_RECORDS=4096` (`src\elishnt.c:127`) = 229 376 байт;
при 1 записи/30 с это 4096×30 с = 122 880 с = 34,1 ч. Один час = 120
записей = 6 720 байт — в 34 раза меньше ring.

Форматированная строка `FormatRecord` — не более 222 байт (ISO-время 24,
`idx` до 11 цифр, три `refN` по 8 hex, `qpc` 16 hex, худший `src=` 22 +
10 цифр, `refs_valid=0`). 120×222 = 26 640 байт < `LOG_BUF_SIZE`
98 304 байт (запас 3,6×), поэтому записи часового сна дренируются одной
пачкой (одним `LogWrite` на записи; диагностическая строка, если была, —
отдельным `LogWrite`), без потерь и без зависимости от `LogLines`.

При переполнении ring (>4096 неотданных записей) `FlushLogEx` считает
`Lost = WriteSeq - RING_RECORDS - FlushedSeq` и пишет в начало блока
`# ring overflow: dropped <N> oldest records`
(`src\elishnt.c:1148`–`:1153`, `:1164`–`:1168`; строка в .rdata —
`out\elishnt.map` `??_C@_0BK@FKKIAMKD@?$CD?5ring?5overflow?3?5dropped?5?$AA@`
по `0x14000f3a8`).

## 8. Параметр `SleepFlush`

Исходник: `OpenParams` `src\elishnt.c:462`, чтение `:492`, default `:475`;
`Start` `:1700` — `E->SleepFlush = (SleepFlush == 1)`. Дизассемблер
(в `DispPnp`, куда инлайн `Start`):

```
1043: 140002030: ldr  w8,[sp,#0x454]     ; значение DWORD
1044: 140002034: cmp  w8,#0x1
1045: 140002038: cset w8,eq              ; ровно 1 -> TRUE
...
1050: 14000204c: str  w8,[x19,#0x28]     ; E->SleepFlush
```

Значит, только значение `1` включает старый режим; `0` (default) и любое
другое значение оставляют sleep-I/O подавленным.

## 9. Что не проверено

На устройстве ничего не запускалось (запрещено в этой роли). Не проверено
фактическое отсутствие дискового трафика UFS во сне и влияние на DRIPS —
это следующий прогон на планшете. Локально доказаны: сборка, PE, импорты,
достижимость/недостижимость `Zw*`-вызовов по дизассемблеру и арифметика
ёмкости.
