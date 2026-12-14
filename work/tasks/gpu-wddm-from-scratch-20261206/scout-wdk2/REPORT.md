# Независимая приёмка ARM64 WDDM KMD toolchain

Дата проверки: 2026-12-06. Область: локальный ПК `C:\elish-pc`; устройство, BCD/boot, подпись, живой KD и проектные файлы не затрагивались. Установка компонентов не выполнялась.

## Итог

- **PASS** — Visual Studio Build Tools 2022, `VsDevCmd.bat -arch=arm64 -host_arch=amd64` завершается с `VSCMD_EXIT=0`, выставляет `VSCMD_ARG_TGT_ARCH=arm64`.
- **PASS** — `cl.exe` выбран из `...\bin\Hostx64\arm64\`; `cl /Bv` сообщает MSVC 19.44.35230 для ARM64.
- **PASS** — `link.exe` выбран из `...\bin\Hostx64\arm64\`; версия Incremental Linker 14.44.35230, справка содержит `/MACHINE:ARM64`.
- **PASS** — WDK/SDK 10.0.26100.0 содержит `wdm.h`, `ntddk.h`, `ntoskrnl.lib`, `displib.lib` для ARM64.
- **PASS** — `ntoskrnl.lib` и `displib.lib` имеют члены с машинным типом `AA64 (ARM64)`.
- **MISSING** — точный файл `WindowsDriver.KernelMode.Miniport.targets` не найден ни в `Windows Kits\10`, ни в установке Visual Studio.
- **EXPECTED ABSENCE** — `dxgkrnl.lib` отсутствует в WDK 10.0.26100.0 как минимум в `km\arm64` и `km\x64`; это не основание считать WDK неустановленным.

## Фактические результаты

### Visual Studio / ARM64 environment

Установка:

```text
C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools
Visual Studio 2022 Build Tools 17.14.45 / installation 17.14.37906.3
MSVC tools: 14.44.35207
WindowsSDKVersion: 10.0.26100.0
```

После запуска `VsDevCmd.bat -arch=arm64 -host_arch=amd64`:

```text
VSCMD_ARG_HOST_ARCH=x64
VSCMD_ARG_TGT_ARCH=arm64
VCToolsInstallDir=C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\VC\Tools\MSVC\14.44.35207\
WindowsSdkDir=C:\Program Files (x86)\Windows Kits\10\
WindowsSDKVersion=10.0.26100.0\
```

Первые результаты `where` — ARM64 target tools:

```text
C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\VC\Tools\MSVC\14.44.35207\bin\Hostx64\arm64\cl.exe
C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\VC\Tools\MSVC\14.44.35207\bin\Hostx64\arm64\link.exe
```

`cl /Bv`:

```text
Оптимизирующий компилятор Microsoft (R) C/C++ версии 19.44.35230 для ARM64
```

`link /?`:

```text
Microsoft (R) Incremental Linker Version 14.44.35230.0
...
/MACHINE:{ARM|ARM64|ARM64EC|ARM64X|EBC|X64|X86}
```

`cl /Bv` запускался без исходного файла, поэтому сам `cl` после печати версии сообщил об отсутствии input (`D8003`). Это не ошибка обнаружения ARM64 toolset; компиляция проекта намеренно не выполнялась.

### Headers and libraries

```text
C:\Program Files (x86)\Windows Kits\10\Include\10.0.26100.0\km\wdm.h
C:\Program Files (x86)\Windows Kits\10\Include\10.0.26100.0\km\ntddk.h
C:\Program Files (x86)\Windows Kits\10\Lib\10.0.26100.0\km\arm64\ntoskrnl.lib
C:\Program Files (x86)\Windows Kits\10\Lib\10.0.26100.0\km\arm64\displib.lib
```

Размеры и SHA-256 проверенных ARM64 библиотек:

```text
ntoskrnl.lib  894366 bytes  5388DBF23C9BDFD99BDD76F1C386CCEEB2EFF32044B333E445266532C3DC86EE
displib.lib   715070 bytes  8FF0003AAB128E4AD9D68F67C80D996D6D31B3F15DFC19604F3DF2B48FF5532D
```

`dumpbin /headers` подтвердил для обеих библиотек `AA64 machine (ARM64)`.

## Miniport targets и фактическая библиотека

Точный путь, который проверялся:

```text
C:\Program Files (x86)\Windows Kits\10\build\WindowsDriver.KernelMode.Miniport.targets
```

Файл отсутствует. Поиск точного имени также не нашёл его в `C:\Program Files (x86)\Microsoft Visual Studio`.

В установленном WDK присутствует близкий файл:

```text
C:\Program Files (x86)\Windows Kits\10\build\10.0.26100.0\WindowsDriver.KernelMode.Miniport.props
```

В нём `Miniport.props` добавляет `KernelBufferOverflowLib` и для Win32 `int64.lib`; сам по себе он не добавляет `dxgkrnl.lib`.

Прямой WDM props-файл WDK добавляет базовые библиотеки:

```text
C:\Program Files (x86)\Windows Kits\10\build\10.0.26100.0\WindowsDriver.KernelMode.Wdm.props:4
AdditionalDependencies = ...;$(DDK_LIB_PATH)ntoskrnl.lib;$(DDK_LIB_PATH)hal.lib;$(DDK_LIB_PATH)wmilib.lib
```

Независимая локальная сверка фактического display-miniport link recipe:

```text
C:\elish-pc\data\share\src\elishdod\build.sh:22
.../ARM64/ntoskrnl.lib .../ARM64/hal.lib .../ARM64/displib.lib .../ARM64/ntstrsafe.lib .../ARM64/bufferoverflowfastfailk.lib .../ARM64/libcntpr.lib
```

Следовательно, для текущего локального WDDM display-miniport среза фактически нужен `displib.lib` (вместе с базовым `ntoskrnl.lib` и остальными явно перечисленными kernel libraries), а не отсутствующий `dxgkrnl.lib`. Это вывод по установленным файлам, содержимому WDK props и локальному link recipe; полная сборка проекта в рамках этой приёмки не запускалась.

## Ограничение результата

Приёмка подтверждает установленный ARM64 compiler/linker, headers, библиотечные файлы и их machine type. Она не подтверждает сборку, подпись, загрузку или работоспособность драйвера на планшете. Единственный обнаруженный дефицит по запрошенному списку — отсутствие точного `WindowsDriver.KernelMode.Miniport.targets`; в WDK 10.0.26100.0 фактически поставлены `.props` и общие `.targets`.
