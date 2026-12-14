# Scout: локальная готовность WDK/Visual Studio для ARM64 WDDM KMD

Проверено: 2026-12-06 01:29 +04:00, только локальный read-only аудит `C:\elish-pc`.

## Итог

Готовность к сборке ARM64 WDDM KMD: **нет**.

Есть рабочие x64 MSVC/MSBuild в VS 2019 и VS 2022, но отсутствуют ARM64 target-инструменты MSVC и весь ожидаемый Windows SDK/WDK tree (`Include`, `Lib`, `bin`, `build`). Поэтому сейчас нельзя доказать наличие `wdm.h`/`ntddk.h`, kernel/WDDM ARM64 libs и WDK MSBuild targets.

## Найденные версии и состояние

`vswhere.exe` найден в `C:\Program Files (x86)\Microsoft Visual Studio\Installer\vswhere.exe`.

| Установка | Версия | Состояние |
|---|---:|---|
| Visual Studio Build Tools 2019 | 16.11.51 / installationVersion 16.11.36422.26 | `isComplete=False`, `isLaunchable=True` |
| Visual Studio Build Tools 2022 | 17.14.45 / installationVersion 17.14.37906.3 | `isComplete=False`, `isLaunchable=False` |
| MSVC 2019 | 14.29.30133, `cl.exe` file version 19.29.30159.0 | x64 host/x64 target присутствует |
| MSVC 2022 | 14.44.35207, `cl.exe` file version 19.44.35230.0 | x64 host/x64 target присутствует; ARM64 target не найден |
| MSBuild 2019 | file version 16.11.6.22506 | присутствует |
| MSBuild 2022 | file version 17.14.60.43110 | присутствует |

Во время аудита были видны два процесса `setup.exe`; путь/назначение без повышения не раскрылись. VS 2022 файлы менялись непосредственно перед последней проверкой (около 01:28), поэтому результат может быть промежуточным. Процессы не останавливались.

## Проверка компонентов

Через `vswhere -requires` подтверждено:

- `Microsoft.VisualStudio.Component.VC.Tools.x86.x64` — найден в VS 2019 и VS 2022.
- `Microsoft.VisualStudio.Component.VC.Tools.ARM64` — **не найден**.
- `Microsoft.VisualStudio.Component.Windows10SDK.19041` — **не найден**.
- `Microsoft.VisualStudio.Component.Windows11SDK.26100` — **не найден**.

В `C:\Program Files (x86)\Windows Kits\10` существуют только `Catalogs`, `Redist`, `UnionMetadata`. Каталоги `Include`, `Lib`, `bin`, `Tools`, `build` отсутствуют; реестр содержит только `KitsRoot10 = C:\Program Files (x86)\Windows Kits\10\`.

## ARM64 environment smoke test

Для обеих установок выполнено:

```text
call "...\Common7\Tools\VsDevCmd.bat" -arch=arm64 -host_arch=x64
where cl
where link
where msbuild
set VCToolsInstallDir
set WindowsSdkDir
```

Результат для VS 2019 и VS 2022: `cl`/`link` разрешаются в `bin\Hostx64\x64`, `msbuild` разрешается, `WindowsSdkDir` не определён; команда завершилась с кодом 1. Для VS 2022 дополнительно напечатано `The system cannot find the file specified.` Это не является ARM64 toolchain smoke-pass.

## Отсутствующие обязательные артефакты

Проверялись следующие пути/шаблоны; все отсутствуют:

- `VC\Tools\MSVC\14.44.35207\bin\Hostx64\arm64\cl.exe`;
- `VC\Tools\MSVC\14.44.35207\lib\arm64`;
- `Windows Kits\10\Include\<version>\km\wdm.h`;
- `Windows Kits\10\Include\<version>\km\ntddk.h`;
- `Windows Kits\10\Lib\<version>\km\arm64\ntoskrnl.lib`;
- `Windows Kits\10\Lib\<version>\km\arm64\dxgkrnl.lib`;
- `Windows Kits\10\Lib\<version>\km\arm64\WdfDriverEntry.lib`;
- `Windows Kits\10\build\WindowsDriver.common.targets`;
- `Windows Kits\10\bin\<version>\arm64\rc.exe`;
- `Windows Kits\10\bin\<version>\x64\Inf2Cat.exe`.

## Что должно быть установлено для готовности

Для выбранного VS 2022/WDK baseline нужны:

1. VS 2022 Build Tools с workload `Microsoft.VisualStudio.Workload.VCTools` и MSVC host x64 + ARM64 target, включая компонент `Microsoft.VisualStudio.Component.VC.Tools.ARM64` (x64 host-компонент уже есть).
2. Windows SDK версии, совместимой с выбранным WDK; для текущей проверки разумный кандидат — SDK 26100 (`Microsoft.VisualStudio.Component.Windows11SDK.26100`), но окончательную пару нужно брать из версии WDK.
3. Сам WDK, совместимый с VS 2022 и выбранным SDK. WDK должен добавить kernel headers, ARM64 kernel/WDDM libraries, driver MSBuild targets и инструменты `Inf2Cat`/`rc`/прочие kit tools. Наличие одних VS Build Tools недостаточно.
4. Для последующей упаковки/подписи понадобится `signtool`; это не блокирует компиляцию, но сейчас также не найден в Windows Kits tree.

Spectre-библиотеки, ATL/MFC, CMake и подпись не нужны для минимального факта компиляции KMD, если их явно не требует проект.

## Конкретная команда проверки после завершения установки

Команда не устанавливает пакеты и ничего не записывает. Она проверяет ARM64 MSVC, WDK headers/libs/targets/tools и возвращает код 0 только при полном наборе:

```powershell
$ErrorActionPreference='Continue'
$vs='C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools'
$msvc=(Get-ChildItem "$vs\VC\Tools\MSVC" -Directory | Sort-Object Name -Descending | Select-Object -First 1).FullName
$kit='C:\Program Files (x86)\Windows Kits\10'
$inc=(Get-ChildItem "$kit\Include" -Directory -ErrorAction SilentlyContinue | Sort-Object Name -Descending | Select-Object -First 1).Name
$lib=(Get-ChildItem "$kit\Lib" -Directory -ErrorAction SilentlyContinue | Sort-Object Name -Descending | Select-Object -First 1).Name
$bin=(Get-ChildItem "$kit\bin" -Directory -ErrorAction SilentlyContinue | Sort-Object Name -Descending | Select-Object -First 1).Name
$need=@(
  "$msvc\bin\Hostx64\arm64\cl.exe",
  "$msvc\bin\Hostx64\x64\link.exe",
  "$msvc\lib\arm64",
  "$kit\Include\$inc\km\wdm.h",
  "$kit\Include\$inc\km\ntddk.h",
  "$kit\Lib\$lib\km\arm64\ntoskrnl.lib",
  "$kit\Lib\$lib\km\arm64\dxgkrnl.lib",
  "$kit\build\WindowsDriver.common.targets",
  "$kit\bin\$bin\arm64\rc.exe",
  "$kit\bin\$bin\x64\Inf2Cat.exe"
)
$bad=@($need | Where-Object { -not (Test-Path -LiteralPath $_) })
$need | ForEach-Object { if(Test-Path -LiteralPath $_){"PASS $_"}else{"MISS $_"} }
if($bad.Count){ exit 1 } else { exit 0 }
```

Также проверить среду VS без изменения проекта:

```powershell
cmd.exe /d /s /c 'call "C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\Common7\Tools\VsDevCmd.bat" -arch=arm64 -host_arch=x64 && where cl && where link && where msbuild && set VCToolsInstallDir && set WindowsSdkDir'
```

Ожидаемый pass: `where cl` указывает на `...\bin\Hostx64\arm64\cl.exe`, задан `WindowsSdkDir`, а проверка артефактов возвращает exit code 0.

## Блокеры

1. **WDK/Windows SDK отсутствуют или установка ещё не завершена** — критический блокер headers/libs/targets/tools.
2. **ARM64 MSVC target отсутствует** — критический блокер генерации ARM64 object/binary.
3. **Обе VS-инсталляции incomplete**; VS 2022 ещё менялся во время проверки — требуется повторный аудит после завершения текущего setup-процесса.
4. Нет оснований запускать сборку проекта: это не менялось и не проверялось; проектный код не трогался.

Планшет, подпись, BCD/boot, живой KD и пакеты не затрагивались.
