# elishpcie: GPIO20 (WLAN_EN) active = 0x3C3

Рабочий каталог: `C:\elish-pc\work\dev\elishpcie-gpio20`.
Дата: 2026-11-06.

**Статус:** исходник изменён, `out\elishpcie-gpio20.unsigned.sys` собран, проверен
`llvm-objdump`. На планшете ничего не запускалось; подпись, `secrets\`, ssh/adb/fastboot/kd
и `C:\kd\in.txt` не использовались. Оригиналы в `data\share\src\elishpcie\` не изменялись.

---

## 0. Краткий итог

- **СДЕЛАНО.** В `GpioOut` (`src\elishpcie.c:175-187`) добавлен один спецслучай:
  для `N == 20 && High == TRUE` в CFG пишется `0x3C3` (pull-up 3, func 0, drive 7 = 16 мА,
  OE bit9). Для `N == 20 && High == FALSE` остаётся прежний `0x201` (pull-down 1, drive 0 = 2 мА,
  OE bit9). Для остальных GPIO формула не менялась.
- **СДЕЛАНО.** Собран новый unsigned-драйвер:
  `out\elishpcie-gpio20.unsigned.sys`, 29 696 байт,
  SHA1 `3A67C84B4293E6868B71F292589C1DE411F15B49`.
- **ПРОВЕРЕНО.** В дизассемблере ровно **3** инструкции `mov wN, #0x3c3`; каждая стоит в пути
  записи GPIO20 (`add ... #0x14, lsl #12` = `+0x14000`) и сопровождается `str wN, [x8]`.
  Для GPIO20-low и GPIO79 остались только `0x201`; `0x3c3` больше нигде нет.
- **НЕ ПРОВЕРЕНО.** Влияние на реальный старт Wi-Fi/SBL/BHI на планшете. Это отдельный шаг
  координатора: подпись, деплой, загрузка. Код сейчас лишь приводит active-конфигурацию
  GPIO20 к Linux `cnss_wlan_en_active`.

---

## 1. Что именно изменено

### 1.1. Файл и строки

Изменён только `src\elishpcie.c`; функция `GpioOut`, строки 175–187. Остальные функции,
вызовы `GpioOut`/`GpioIn`, задержки, `PowerUp`, `LinkUp` и режимы не менялись.

Исходник до правки сохранён как `orig\elishpcie.c` (932 строки, SHA1
`4D0EC5070A8ED1A3E407881C0560639EA4EADB63`). После правки — 938 строк, SHA1
`A6B71DA72BECA0A0D1304FED2F3BB2FE79EDD4E2`.

### 1.2. Unified diff

Полный diff — `elishpcie.diff`:

```diff
diff --git orig/elishpcie.c src/elishpcie.c
index 9c2ce6d..35b013b 100644
--- orig/elishpcie.c
+++ src/elishpcie.c
@@ -175,8 +175,14 @@ static VOID
 GpioOut(ULONG N, ULONG Func, ULONG Pull, BOOLEAN High)
 {
     /* cfg: [1:0] pull, [5:2] func, [8:6] drive (0 = 2 мА), bit9 OE; io: bit1 out */
+    ULONG Cfg = (Pull & 3) | ((Func & 0xF) << 2) | (1u << 9);
+
+    /* WLAN_EN (GPIO20): Linux cnss_wlan_en_active — gpio, pull-up, drive 16 мА (0x3C3);
+     * inactive остаётся 0x201 (pull-down, 2 мА), как и было. Другие GPIO не трогаем. */
+    if (N == 20 && High) Cfg = 0x3C3u;
+
     Wr(gTlmm, GPIO_IO(N), High ? 2 : 0);
-    Wr(gTlmm, GPIO_CFG(N), (Pull & 3) | ((Func & 0xF) << 2) | (1u << 9));
+    Wr(gTlmm, GPIO_CFG(N), Cfg);
     Wr(gTlmm, GPIO_IO(N), High ? 2 : 0);
 }
```

### 1.3. Почему так

- `GpioOut` — общая функция для GPIO20/21/79, поэтому менять её сигнатуру или все вызовы
  ради одной ножки не нужно. Спецслучай внутри функции — минимальная правка.
- Вызовы GPIO20 уже передают `Func = 0`, `Pull = 1`; для active Linux нужен `pull-up 3`,
  `drive 7`, `OE 1`. Итог ровно `0x3C3`, поэтому для `N == 20 && High` он записывается явно.
- `High == FALSE` не попадает в спецслучай: остаётся `0x201`, как в текущем коде и как
  в Linux sleep-состоянии (`output-low`, pull-down, 2 мА).
- Порядок записей `IO -> CFG -> IO` сохранён. На active-пути первая запись IO=2 происходит
  до записи CFG, затем CFG=`0x3C3`, затем IO=2; отдельной промежуточной записи `0x201`
  в active-пути нет.

---

## 2. Семантика GPIO после правки

Раскладка CFG: `[1:0]` pull, `[5:2]` func, `[8:6]` drive (`(drive+1)*2` мА), `[9]` OE;
IO: бит 1 — выход.

| Условие | CFG | IO | Где в коде (после правки) |
|---|---:|---:|---|
| GPIO20, `High=TRUE` (active) | **`0x3C3`** | 2 | `:264` (`PowerUp`), `:793` (Mode `0x1000`), `:894` (Mode `0x100`) |
| GPIO20, `High=FALSE` (inactive) | `0x201` | 0 | `:792` (Mode `0x1000`), `:892` (Mode `0x100`) |
| GPIO79, `High=FALSE` | `0x201` | 0 | `:258`, `:791`, `:890` |
| GPIO79, `High=TRUE` | `0x201` | 2 | `:391`, `:896` |
| GPIO80 (CLKREQ), `GpioIn` | `0x007` | не пишется | `:259` |
| GPIO81 (WAKE), `GpioIn` | `0x003` | не пишется | `:260` |

Проверка арифметики:

- `0x3C3 = 3 | (0 << 2) | (7 << 6) | (1 << 9)` — pull-up, gpio, 16 мА, OE.
- `0x201 = 1 | (0 << 2) | (0 << 6) | (1 << 9)` — pull-down, gpio, 2 мА, OE.

Источник active-значения — `data\share\live.dts:13080-13093`:
`function = "gpio"`, `drive-strength = <0x10>` (16 мА), `output-high`, `bias-pull-up`.
Соседний sleep `:13096-13110` — `0x02` (2 мА), `output-low`, `bias-pull-down`.

---

## 3. Сборка

### 3.1. Почему не `build.sh`

`src\build.sh.orig` (копия оригинала) рассчитан на Linux/WSL: пути `~/winsdk`, `~/nvtbb-cert2`,
`mv`, `osslsigncode`. В этой сессии WSL недоступен:

```
wsl -l -v
# Ошибка: Wsl/E_ACCESSDENIED
```

Поэтому сборка выполнена нативно на Windows: LLVM `clang`/`lld-link` + WDK/SDK из nupkg
`C:\elish-pc\data\share\winsdk\`. Nupkg распакованы в песочницу:

```
winsdk\microsoft.windows.wdk.arm64.10.0.28000.2526\c
winsdk\microsoft.windows.sdk.cpp.10.0.28000.2957\c
```

`build.ps1` не подписывает: выход — `*.unsigned.sys`. Подпись и деплой — только координатор.

### 3.2. Команды

```powershell
# из C:\elish-pc\work\dev\elishpcie-gpio20
tar -xf C:\elish-pc\data\share\winsdk\microsoft.windows.wdk.arm64.10.0.28000.2526.nupkg `
    -C .\winsdk\microsoft.windows.wdk.arm64.10.0.28000.2526
tar -xf C:\elish-pc\data\share\winsdk\microsoft.windows.sdk.cpp.10.0.28000.2957.nupkg `
    -C .\winsdk\microsoft.windows.sdk.cpp.10.0.28000.2957
powershell -NoProfile -ExecutionPolicy Bypass -File .\build.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File .\verify.ps1
```

`build.ps1` вызывает clang/lld-link через сгенерированный `.cmd` с перенаправлением
stdout/stderr в `out\clang.log` и `out\lld.log`; это сделано потому, что PowerShell 5.1
превращает stderr нативной программы в ErrorRecord, а `Start-Process` в песочнице запрещён.
Линковка с `/Brepro`: два пересбора дают одинаковый SHA1.

### 3.3. Результат

| Параметр | Значение |
|---|---|
| Файл | `out\elishpcie-gpio20.unsigned.sys` |
| Размер | 29 696 байт |
| SHA1 | `3A67C84B4293E6868B71F292589C1DE411F15B49` |
| Формат | `COFF-ARM64`, `IMAGE_FILE_MACHINE_ARM64`, `IMAGE_SUBSYSTEM_NATIVE` |
| Подпись | отсутствует (unsigned, как и заказано) |
| Предупреждения | 15, все из заголовков WDK (`arm64_neon.h`, `wdm.h`, `ntddk.h`); из `elishpcie.c` — 0 |
| Лог | `build.log` |

Импорты — только `ntoskrnl.exe` (`MmMapIoSpaceEx`, `Zw*`, `Ke*`, `Rtl*`, `_vsnprintf` и т.п.)
и `HAL.dll` (`KeStallExecutionProcessor`, `KfRaiseIrql`/`KfLowerIrql`), как в прежней схеме
сборки.

Оригинальный подписанный `data\share\src\elishpcie\elishpcie.sys` (27 904 байта, SHA1
`9C54E7C6B17EFA3C350E173270D3404889524496`) не изменялся. Побайтно с новым unsigned он не
сравнивался: у оригинала есть подпись, а сборка могла быть сделана другим компилятором/флагами;
эталоном для этой правки он не является.

---

## 4. Проверка дизассемблером

Команда:

```powershell
& 'C:\Program Files\LLVM\bin\llvm-objdump.exe' --triple=aarch64 -d `
    .\out\elishpcie-gpio20.unsigned.sys
```

Полный вывод — `out\elishpcie-gpio20.disasm.txt`; автоматическая проверка —
`verify.ps1`, её вывод — `out\verify.log`.

### 4.1. Active GPIO20: ровно три `0x3C3`

| Смысл | Адрес (VA) | Код | Инструкция | Соседние инструкции |
|---|---|---|---|---|
| GPIO20 active, `PowerUp` | `1400015ac` | `5280786a` | `mov w10, #0x3c3` | `1400015a0 add x8,x8,#0x14,lsl#12`; `1400015b4 str w10,[x8]` |
| GPIO20 active, Mode `0x1000` | `140002190` | `52807869` | `mov w9, #0x3c3` | `140002184 add x8,x8,#0x14,lsl#12`; `140002198 str w9,[x8]` |
| GPIO20 active, Mode `0x100` | `1400052f0` | `5280786b` | `mov w11, #0x3c3` | `1400052e4 add x8,x8,#0x14,lsl#12`; `1400052f8 str w11,[x8]` |

Для сравнения: в baseline-сборке (`out\baseline\`, исходник `orig\elishpcie.c`) на этих трёх
местах записывался `0x201`; после правки — `0x3C3`.

`+0x14000` здесь — смещение регистра в TLMM (`0x0F900000 + 20*0x1000`), а не RVA файла.
Инструкция AArch64 занимает 4 байта; `0x3C3` кодируется как
`0x52800000 | (0x3C3 << 5) | Rd`: для `w10` — `0x5280786A`, для `w9` — `0x52807869`,
для `w11` — `0x5280786B`. Инструкция AArch64 занимает 4 байта.

### 4.2. Inactive GPIO20 и GPIO79: `0x201` остался

`0x201` в коде — 4 инструкции `mov`; они переиспользуются несколькими записями:

| Загрузка `0x201` | Использования | Что это |
|---|---|---|
| `1400014cc mov w22,#0x201` | `1400014d4` (адрес `1400014c0 +0x4f000`), `140001548` (адрес `140001538 +0x14000`) | GPIO79 low, GPIO20 low |
| `1400020b8 mov w24,#0x201` | `1400020c0` (`+0x4f000`), `14000212c` (`+0x14000`), `1400021fc` (`+0x4f000`) | GPIO79, GPIO20 low, GPIO79 |
| `14000504c mov w11,#0x201` | `140005054` (`+0x4f000`) | GPIO79 |
| `14000525c mov w10,#0x201` | `140005264` (`+0x4f000`) | GPIO79 |

Итог автоматической проверки:

```
0x3c3 instructions: 3 (expected 3)
0x201 total: 4; GPIO20-low uses: 2 (expected 2); GPIO79 uses: 5 (expected >=1)
RESULT: OK
```

То есть active-путь GPIO20 — `0x3C3` (3 вызова), inactive-путь — `0x201` (2 вызова),
все пять записей GPIO79 — `0x201`. Других `0x3C3` в образе нет; значения для GPIO21/80/81
не менялись.

---

## 5. FACT / HYPOTHESIS

**FACT:**

1. В `live.dts:13080-13093` active GPIO20 — `gpio`, `output-high`, `bias-pull-up`,
   `drive-strength = <0x10>` (16 мА); sleep — `output-low`, `bias-pull-down`, 2 мА.
2. Исходник изменён только в `GpioOut`; diff — выше. Вызовы, задержки и остальные GPIO
   не менялись.
3. Новый `.sys` собран, является ARM64 native PE, не подписан; SHA1 стабилен между
   пересборами (`/Brepro`).
4. В дизассемблере ровно 3 `mov #0x3c3`, все — в путях записи GPIO20 (`+0x14000`);
   для GPIO20-low и GPIO79 остались `0x201`; `verify.ps1` возвращает `RESULT: OK`.
5. Оригиналы в `data\share\src\elishpcie\` не изменялись (их SHA1 приведены в §8).

**HYPOTHESIS:**

1. Приведение active-конфигурации GPIO20 к Linux улучшит поведение WLAN_EN (фронт,
   помехоустойчивость) и уберёт откат `0x3C3 -> 0x201` при retry через `elishpcie`.
   Прямой связи с отказами SBL/BHI `0xef128100` нет; на планшете это не проверялось.
2. Спецслучай `N == 20 && High` безопасен для всех текущих вызовов: все они используют
   `Func = 0`, `Pull = 1`. Если когда-нибудь появится вызов GPIO20 с другой функцией
   (например, QUP7 I2C/SPI), он будет переопределён на `0x3C3` — это осознанное
   ограничение минимальной правки.
3. Остальные пути драйвера не изменились по смыслу; дизассемблер подтверждает отсутствие
   других `0x3C3`, но полный функциональный тест не проводился.

---

## 6. Что не делалось / ограничения

- Не выполнялись подпись (`osslsigncode`/`signtool`), деплой, ssh/scp/adb/fastboot/kd,
  запись в `C:\kd\in.txt`, `secrets\`, `docs\`.
- Не менялись оригиналы `data\share\src\elishpcie\*`; не менялся `C:\elish-pc` вне песочницы.
- Не добавлялись WLAON `0x01F8031C`, рельсы S4/S5/S6/S8a, GPIO21, задержки — это отдельные шаги.
- WSL в сессии недоступен (`Wsl/E_ACCESSDENIED`), поэтому сборка нативная; `build.sh` не
  использовался, его копия лежит как `src\build.sh.orig`.
- WDK/SDK распакованы в `winsdk\` внутри песочницы; это инструментарий, не часть патча.
- `build.ps1` рассчитывает на путь без пробелов/`&` (текущий путь такой); при переносе
  в каталог с пробелами генерацию `.cmd` нужно проверить/поправить.

---

## 7. Как проверить на планшете (план координатора, не выполнялось)

1. Подписать `out\elishpcie-gpio20.unsigned.sys` штатной цепочкой проекта и заменить
   установленный `elishpcie.sys` (rename + grant, как в RUNBOOK).
2. Для проверки активного уровня запустить службу с режимом, включающим бит `0x2`
   (например, `Mode=0x2`): `PowerUp` выставит WLAN_EN и `DumpGcc("after")` напечатает
   в `C:\Windows\elishpcie.log` строку вида `after gpio20 000003c3/00000002`.
   Для retry-пути `Mode=0x1000` активный уровень тоже `0x3C3`, но отдельного `after`-дампа
   GPIO в этом режиме нет — смотреть через kd или следующим запуском с `0x2`.
3. Убедиться, что после retry (`wifi-retry.ps1`) в логе больше не появляется `gpio20 00000201`
   для active-состояния.
4. Критерий полезности правки — отдельный прогон загрузок; в этой сессии он не выполнялся.

---

## 8. Артефакты

| Файл | Что это |
|---|---|
| `src\elishpcie.c` | изменённый исходник, 938 строк, SHA1 `A6B71DA72BECA0A0D1304FED2F3BB2FE79EDD4E2` |
| `orig\elishpcie.c` | исходник до правки, 932 строки, SHA1 `4D0EC5070A8ED1A3E407881C0560639EA4EADB63` |
| `elishpcie.diff` | unified diff `orig/elishpcie.c -> src/elishpcie.c` |
| `build.ps1` | нативная сборка clang/lld-link, без подписи |
| `verify.ps1` | проверка дизассемблера (3×`0x3C3`, 2×GPIO20-low `0x201`, 5×GPIO79) |
| `build.log`, `out\build.log` | лог сборки, 15 warning'ов WDK, 0 из `elishpcie.c` |
| `sha1`, `sha1.txt`, `out\sha1` | SHA1 финального `.sys` и исходника (одинаковое содержимое) |
| `out\elishpcie-gpio20.unsigned.sys` | финальный драйвер, 29 696 байт, SHA1 `3A67C84B4293E6868B71F292589C1DE411F15B49` |
| `out\elishpcie-gpio20.disasm.txt` | полный дизассемблер финального `.sys` |
| `out\verify.log` | вывод `verify.ps1` (`RESULT: OK`) |
| `out\elishpcie-gpio20.map` | карта компоновки |
| `src\build.sh.orig` | копия исходного `build.sh` (Linux/WSL, не использовался) |
| `out\baseline\` | сборка и дизассемблер до правки — для сравнения |

Оригинальный `elishpcie.sys` (подписанный, 27 904 байта,
SHA1 `9C54E7C6B17EFA3C350E173270D3404889524496`) остаётся в
`data\share\src\elishpcie\elishpcie.sys` без изменений.
