# Независимая offline-приёмка driver package 2

Дата проверки: 2026-12-06 (Asia/Dubai)

Проверяемый каталог: `C:\elish-pc\work\tasks\gpu-wddm-from-scratch-20261206`

## Итог

**PASS для заявленного offline-критерия package validation.**

`validate-all.ps1` завершился с кодом `0` и вывел:

```text
offline-test: PASS (x64 run + ARM64 core + WDDM contract compile)
offline-package: PASS (ARM64 .sys + /analyze + InfVerif /w + /h + Inf2Cat + ApiValidator)
validate-all: PASS (portable tests + ARM64 .sys/package validation)
```

Проверка была только локальной. Планшет `ELISH_SERIAL`, boot/BCD, подпись, DriverStore и live KD не использовались.

## Что проверено

### 1. `validate-all.ps1`

Файл `validate-all.ps1` последовательно запускает:

1. `tests\run-tests.ps1`;
2. `build-offline.ps1`;
3. проверяет `$LASTEXITCODE` после каждого шага.

Фактический результат portable tests: PASS — x64 test run, ARM64 compile hardware core и ARM64 WDDM contract compile.

### 2. ARM64 compile/link

`build-offline.ps1` использует VS 2022 `VsDevCmd.bat` с `-arch=arm64 -host_arch=x64`, затем:

- `cl.exe /kernel /GS- /O2 /Zl /W4 /WX /analyze /analyze:quiet`;
- ARM64 defines `_ARM64_`, `_ARM64`, `_WIN64`;
- WDK headers `km`, `shared`, `um` версии `10.0.26100.0`;
- `link.exe /DRIVER /SUBSYSTEM:NATIVE,10.0 /TSAWARE:NO /ENTRY:DriverEntry /MACHINE:ARM64 /NODEFAULTLIB`;
- kernel libraries `ntoskrnl.lib`, `hal.lib`, `displib.lib`, `ntstrsafe.lib`, `bufferoverflowfastfailk.lib`, `libcntpr.lib` из `Lib\10.0.26100.0\km\arm64`.

Прямая повторная проверка `link.exe /dump /headers package\ElishA6xx.sys`: код `0`.

Наблюдения PE:

- `AA64 machine (ARM64)`;
- `PE32+` (`20B` magic);
- `subsystem (Native)`;
- entry point `0x1028`;
- 7 секций, включая `.text`, `PAGE`, `INIT`, `.reloc`;
- checksum присутствует;
- Certificates Directory: RVA/size `0` — бинарник не подписан.

Обе копии `.sys` совпали по SHA-256, что подтверждает, что package получает именно собранный output:

```text
out\ElishA6xx.unsigned.sys  4AAE985461CA18013259B775BB598A2C3C2974EAC66B3627F9109D370A255DDE
package\ElishA6xx.sys        4AAE985461CA18013259B775BB598A2C3C2974EAC66B3627F9109D370A255DDE
```

### 3. `package\ElishA6xx.inf`

Структура INF согласуется с package:

- `CatalogFile=ElishA6xx.cat`;
- ARM64 manufacturer decoration: `NTarm64.10.0...16299`;
- model `ROOT\\ELISHA6XX`;
- `CopyFiles=DriverCopy` и копирование `ElishA6xx.sys`;
- `AddService=ElishA6xx,0x00000002,Service`;
- `ServiceType=1`, `StartType=3`, `ErrorControl=1`;
- `ServiceBinary=%13%\\ElishA6xx.sys`;
- `DestinationDirs` направляет `DriverCopy` в `13`.

INF не содержит ошибок, обнаруженных InfVerif/Inf2Cat. Версия драйвера в INF: `12/06/2026,0.1.0.0`.

### 4. InfVerif `/w` и `/h`

Вызваны как из `build-offline.ps1`, так и отдельно после сборки:

```text
InfVerif /w package\ElishA6xx.inf  -> exit 0
InfVerif /h package\ElishA6xx.inf  -> exit 0
```

Отдельный повторный вызов не вывел ошибок или предупреждений. Результат означает успешную верификацию INF в выбранных режимах; это не проверка реальной установки PnP на устройстве.

### 5. Inf2Cat

Проверены оба шага скрипта:

```text
Inf2Cat /driver:package /os:10_GE_ARM64 /uselocaltime /nocat    -> exit 0
Inf2Cat /driver:package /os:10_GE_ARM64 /uselocaltime /verbose  -> exit 0
```

В выводе Inf2Cat:

```text
Signability test complete.
Errors:
None
Warnings:
None
Catalog generation complete.
```

Каталог создан в `package\elisha6xx.cat` (Windows filesystem case-insensitive). Финальный SHA-256 каталога:

```text
D0FDF03DB047ACDB4F72E0BFBB6C382CC7D7859A1CB80309E0C3D78649B24C67
```

### 6. ApiValidator

Вызов выполнен с ARM64 Universal DDI XML и `-StrictCompliance:true`:

```text
ApiValidator -BinaryPath:package\ElishA6xx.sys \
  -SupportedApiXmlFiles:...\UniversalDDIs\arm64\UniversalDDIs.xml \
  -StrictCompliance:true
```

Результат: exit `0`; инструмент сообщил:

```text
"package\ElishA6xx.sys" is Universal
ApiValidation: All binaries are Universal
```

Это подтверждает соответствие обнаруженных API выбранному Universal ARM64 списку, но не подтверждает полноту WDDM runtime-контракта, загрузку драйвера или работу аппаратного пути.

## Package tree после проверки

```text
package\ElishA6xx.inf  810 bytes
package\ElishA6xx.sys  8192 bytes
package\elisha6xx.cat 1124 bytes
```

`build-offline.ps1` ожидаемо пересоздаёт/перезаписывает производные `out\wddm_kmd.arm64.obj`, `out\ElishA6xx.unsigned.sys`, `package\ElishA6xx.sys` и каталог при запуске validation. Исходники, INF и скрипты в рамках этой проверки не редактировались; единственный вручную созданный отчёт — этот файл.

## Ограничения и открытые вопросы

1. `.sys` unsigned: `Certificates Directory` пуст. Подпись намеренно не выполнялась.
2. Нет установки в DriverStore, PnP enumeration, загрузки на Windows ARM64 и runtime smoke test.
3. Не проверены MMIO, firmware, IRQ/DMA, scheduler, submit path, power management и реальное WDDM device behavior.
4. `InfVerif`, `Inf2Cat` и `ApiValidator` доказывают только локальные статические критерии, перечисленные выше.
5. `Inf2Cat /os:10_GE_ARM64` подтвердил signability/package для указанной цели, но не заменяет проверку фактической совместимости конкретной сборки Windows на планшете.

## Безопасностная граница

В ходе проверки не выполнялись команды fastboot/ADB/SSH, не читались и не изменялись BCD/boot-разделы, не запускались подпись, DriverStore или live KD. Следующий этап, если он понадобится, должен оставаться отдельным явно разрешённым этапом после независимой проверки подписи и deployment-плана.
