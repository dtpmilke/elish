# elishpep-lab — лабораторный PEP/LPI-модуль для SM8250 (Xiaomi elish)

**Дата:** 2026-11-06  
**Область:** `C:\elish-pc\work\dev\elishpep-lab`  
**Режим работы:** только offline (сборка/анализ). Планшет не трогался: `adb/fastboot/ssh/kd`, `C:\kd\in.txt`, `secrets\` не использовались. Подпись не выполнялась, оригиналы `data\share`, `work\dev\d3-pep`, ACPI/DSDT не изменялись.

**Итог одной строкой:** второй PEP, который получал бы `PEP_NOTIFY_PPM_LPI_*` (0x22–0x28) одновременно с qcpep, **не поддерживается**; собран безопасный LPI-модуль + экспериментальная оболочка, которая по умолчанию **не регистрируется** и может проверить эту гипотезу под kd (`RegisterAsPep=1`).

---

## 0. Короткий вердикт по (a)

| Вопрос | Ответ |
|---|---|
| Как Windows находит PEP? | ACPI перечисляет устройство PEP (`PEP0`: `_HID=QCOM2519`, `_CID=PNP0D80`), PnP загружает его function-driver (qcpep по `ACPI\QCOM2519`), а драйвер **явно** вызывает `PoFxRegisterPlugin`/`PoFxRegisterPluginEx`. Это не `ExRegisterCallback` и не `PoFxRegisterCoreDevice`. |
| Можно ли «вторым PEP» получать только PPM/LPI, пока qcpep владеет PEP0? | **Нет, поддерживаемого пути нет.** Ядро может принять вторую регистрацию (список plugin'ов), но PPM-нотификация идёт через **один** указатель PEP в процессоре; веерной рассылки нескольким PEP нет. Второй PEP либо не получит 0x22–0x28, либо отберёт их у qcpep — это не сосуществование. |
| Что тогда возможно? | (1) ACPI-only «platform extension» со своим ACPI-устройством — так устроен WDK-пример PEP ACPI; PPM/LPI он не получает. (2) Патч qcpep (уже готовится в `work\dev\qcpep-lpi`). (3) Полная замена qcpep будущим `elishpep` с DPM/ACPI/RPMh/PDC — этот модуль является его LPI-заготовкой. |
| Что собрано? | `out\elishpep-lab.unsigned.sys` (ARM64, WDM, 15 872 байта, SHA1 `8c0d870d…`), PDB/MAP, INF, build-скрипт. По умолчанию `RegisterAsPep=0` — безопасный режим рядом с qcpep. |

**Почему это важно:** в текущем образе `platform.DRIPS` и вся цепочка C4→D4→DRIPS выключены флагами `_LPI` (`Flags=0`), поэтому `DRIPS=0` не доказывает, что PEP плохой. Сначала надо вернуть флаги/проверить `PpmPlatformStates`, а не делать вывод из счётчиков сна. См. `work\deepseek\20261106-152123-lpi-tree.answer.md:9-14,202-211`.

---

## 1. Разбор (a): регистрация PEP и «multiple PEPs»

### 1.1. Путь регистрации

1. **ACPI-устройство.** В живом DSDT:
   - `Device (PEP0)` с `_HID = "QCOM2519"` и `_CID = "PNP0D80"` — `work\mimo\acpi-cur\elish-v8g-h1only-DSDT.dsl:937-940`.
   - qcpep INF матчит именно vendor HID: `%PepDevice.DeviceDesc% = Pep_Device, ACPI\QCOM2519` — `data\share\drv\kona\Drivers\SOC\PowerManagement\qcpep.wp8250.inf:32`.
   - `PNP0D80` — compatible ID, запасной вариант, если vendor-драйвера нет. Windows выбирает **лучший по rank** драйвер для устройства, а не «первый по порядку».
2. **Регистрация.** Драйвер PEP вызывает `PoFxRegisterPlugin(&PepInformation, &KernelInformation)` (или `Ex`-вариант). `PEP_INFORMATION` содержит Version/Size и три callback'а; `PEP_KERNEL_INFORMATION` заполняется PoFx (`Plugin`, `RequestWorker`, …).
   - Заголовок: `pep_x.h:1704-1716` (`PEP_INFORMATION`), `pep_x.h:286-315` (`PEP_KERNEL_INFORMATION_STRUCT_V3`), `pep_x.h:1730-1738` (`PoFxRegisterPlugin`).
   - Документация: [PoFxRegisterPlugin](https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/pepfx/nf-pepfx-pofxregisterplugin), [PEP_INFORMATION](https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/pepfx/ns-pepfx-_pep_information), [PEP_KERNEL_INFORMATION_STRUCT_V3](https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/pepfx/ns-pepfx-_pep_kernel_information_struct_v3).
   - Вызов — только `PASSIVE_LEVEL`. После успешной регистрации PEP **не может** unregister; обслуживание — только перезагрузкой ОС.
3. **`AcceptDeviceNotification` обязателен**, даже если DPM не обслуживается (`PEP_INFORMATION` docs). `AcceptProcessorNotification` и `AcceptAcpiNotification` опциональны.
4. **`PoFxRegisterCoreDevice` — не PEP.** Это регистрация core system resource (таймеры, контроллеры прерываний HAL) для PoFx, к PEP-плагину отношения не имеет: [PoFxRegisterCoreDevice](https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/pepfx/nf-pepfx-pofxregistercoredevice). `ExRegisterCallback` — вообще registry callback, не путь PEP.

### 1.2. Сколько PEP бывает и почему второй не получает LPI

**ФАКТ (ядро, host x64 10.0.26100.9711, иллюстративно):**

- `PoFxRegisterPlugin` (RVA `0x758C00`) — тонкая обёртка над внутренней `0x5D31B8`; `PoFxRegisterPluginEx` — та же внутренняя с флагами.
- Внутренняя функция проверяет Version/Size (`Version==3` → Size ≥ 0x60), выделяет объект `0x1A8` байт и **линкует его в двусвязный список** по `nt+0xF0E400`. Явной проверки «PEP уже зарегистрирован» в этом пути нет. То есть вторая регистрация может **технически пройти**.
- Но доставка PPM: `PoFxProcessorNotification` (RVA `0x4B1530`) делает
  ```
  mov rax, [rcx+0x40]   ; PEP процессора
  mov rax, [rax+0x68]   ; AcceptProcessorNotification
  call <CFG guard>      ; один вызов
  ```
  и передаёт `[rcx+0x48]` (processor handle). Это **один** PEP на процессор, без обхода списка plugin'ов и без веера.
- Выписка: `analysis\ntoskrnl-pofx-excerpt.txt` (RVA `0x758C00`, `0x5D31B8`, `0x5D333C`, `0x4B1530`).

**Вывод:** «второй PEP только для LPI» не является поддерживаемым сценарием. Если вторая регистрация и пройдёт, то:
- либо PPM останется у qcpep (наш callback не вызовется ни разу);
- либо указатель процессора будет заменён/перехвачен, и qcpep перестанет получать LPI — это уже не сосуществование, а захват, с потерей RPMh/PDC/DRIPS.

**ФАКТ (документация/пример):** WDK «PEP ACPI Sample» — это **ACPI-only platform extension**. Его INF матчит собственный `ACPI\SAMPLEACPIPEP`, `LoadOrderGroup = Core Platform Extensions` с комментарием «ensure the test PEP loads at same time as ACPI (before real PEPs)», а PPM-callback в примере не реализован (`PepPpmNotify` — заглушка). Это подтверждает: несколько PEP-расширений для ACPI — да; несколько PPM/LPI-PEP — нет. Ссылки: [PEP ACPI Sample](https://learn.microsoft.com/en-us/samples/microsoft/windows-driver-samples/pep-acpi-sample/), [Using PEPs for ACPI services](https://learn.microsoft.com/en-us/windows-hardware/drivers/kernel/using-peps-for-acpi-services).

**ФАКТ (LPI-специфика):** `PEP_PPM_LPI_COMPLETE` документация прямо говорит: «This notification is only sent when using the ACPI LPI interface» — LPI-нотификации принадлежат ACPI-LPI-PEP, то есть тому же qcpep, который владеет PEP0: [PEP_PPM_LPI_COMPLETE](https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/pep_x/ns-pep_x-_pep_ppm_lpi_complete).

### 1.3. Что именно делает qcpep

| Факт | Доказательство |
|---|---|
| qcpep — function driver `ACPI\QCOM2519` | `qcpep.wp8250.inf:32` |
| `0x22 LPI_SUPPORTED` пишет `OverrideLpiStates=0` | handler `0x7FEB0`: `mov w8,#0; strb w8,[x9]` — `analysis\qcpep-lpi-handlers.txt` |
| `0x23/0x24` принимают список от PoFx и строят внутренний контекст; в видимой части обработчиков `Count` не перезаписывается | handlers `0x7FEE0`/`0x801D0`; выписка там же; согласуется с `OverrideLpiStates=0` |
| `0x25 PRE_EXECUTE` читает `{Status@0, Count@4, ids@8}` и пишет статус в `[x0]` | handler `0x80750`: `ldr w8,[x8+4]`, `ldr ... [x8+8]`, `str ... [x0]` |
| `0x26 COMPLETE` — парный | handler `0x80920` |
| `0x27/0x28` — system state enter/resume | handlers `0x80450`/`0x805D0` |
| `platform`/`DRIPS` LPR зарегистрирован | qcpep `0x15360`, enter `0x15DB0`, exit `0x16050`; см. `work\deepseek\20261106-142659-sleep-pep.answer.md:56-66` |
| `0x25` у qcpep может вернуть `0xC0000001`, и это не трассируется WPP | `0x80750` → `0x26A88`; см. `work\deepseek\20261106-151940-pep-lpi-exec.answer.md:15-33` |

**Следствие:** пока qcpep зарегистрирован как PEP, наш второй PEP не может «забрать только 0x22–0x28». Единственные честные пути — патч qcpep (быстрый эксперимент) или полная замена (будущий `elishpep`).

---

## 2. Что реализовано

### 2.1. Файлы

| Файл | Назначение |
|---|---|
| `src\elishpep_lpi.h` | структуры счётчиков/снимков/конфига, границы массивов, прототипы |
| `src\elishpep_lpi.c` | `PEP_INFORMATION`, callbacks DPM/PPM/ACPI, обработчики 0x22–0x28, счётчики, регистрация `PoFxRegisterPlugin` |
| `src\elishpep_lab.c` | WDM-оболочка: control device `\Device\ElishPepLab`, IOCTL, реестр, INF-режимы, PnP |
| `src\elishpep-lab.inf` | root-устройство `Root\ElishPepLab`, служба `elishpeplab`, параметры |
| `build-elishpep.ps1` | сборка clang-cl + lld-link (ARM64), SHA1, verify |
| `out\elishpep-lab.unsigned.sys` | **готовый бинарник** (unsigned) |
| `out\elishpep-lab.pdb` | символы для kd (`elishpeplab!g_ElishPepLpiCounters`, …) |
| `out\elishpep-lab.map` | RVA fallback, если PDB не подхватился |
| `out\elishpeplab.sys` + `out\elishpep-lab.inf` | копии с именами, которых ждёт INF (тоже unsigned) |

### 2.2. Обработчики 0x22–0x28

| Нотификация | Что делает модуль | Строки |
|---|---|---|
| `0x22 LPI_SUPPORTED` | `OverrideLpiStates = Config.OverrideLpiStates` (по умолчанию 0, как qcpep: «используй `_LPI` из ACPI») | `elishpep_lpi.c:303-315` |
| `0x23 LPI_PROCESSOR_STATES` | валидирует и копирует до 16 состояний; `Count` **не меняет**; пишет `ProcessorStateCount`, флаги/латентности/EntryMethod; снимок под spinlock | `:62-116`, `:316-321` |
| `0x24 LPI_COORDINATED_STATES` | валидирует и копирует до 8 состояний, до 16 зависимостей каждое; `Count` не меняет; сохраняет `OptionCount`/указатели, не разыменовывает `Options[0]` | `:118-195`, `:322-327` |
| `0x25 LPI_PRE_EXECUTE` | записывает `Count`/ids/QPC; ставит `Status = Config.PreExecuteStatus` (0 = `STATUS_SUCCESS`); **никакого MMIO** | `:197-242`, `:328-333` |
| `0x26 LPI_COMPLETE` | записывает `Count`/ids/QPC; парный счётчик | `:244-281`, `:334-339` |
| `0x27 ENTER_SYSTEM_STATE` | логирует `TargetState` | `:340-354` |
| `0x28 RESUME_FROM_SYSTEM_STATE` | логирует `TargetState` | `:355-370` |

`0x22`/`0x23`/`0x24` вызываются на `PASSIVE_LEVEL`; после них (если `RegistrySnapshot=1`) оболочка пишет бинарный снимок счётчиков в `Parameters\LpiSnapshot`. `0x25`/`0x26` могут быть с выключенными прерываниями — там только `Interlocked*`, `KeQueryPerformanceCounter` и копирование малого числа `ULONG`, без реестра/аллокаций/`DbgPrint`.

**Важно:** `0x25` возвращает успех, но **не программирует RPMh/PDC/TCS**. Это значит, что реальный DRIPS с этим драйвом не наступит. Для lab это probe пути вызова; для боевого PEP нужно добавить RPMh flush, PDC arm, AMC и т.д.

### 2.3. Счётчики для kd

Глобалы (PDB public symbols):

| Символ | RVA (map) | Что внутри |
|---|---:|---|
| `g_ElishPepLpiCounters` | `0x140005000` | `Calls/Handled/Failed/LastQpc[0x22..0x28]`, `RegisterAttempts/Status/Registered`, `DeviceNotifications`, `AcpiNotifications`, `OtherPpmNotifications`, `ValidationErrors`, `ProcessorStateCount`, `CoordinatedStateCount`, `PreExecuteCount/Failures`, `CompleteCount`, `Enter/Resume`, последние ids/QPC |
| `g_ElishPepLpiState` | `0x1400051c0` | снимки processor/coordinated states, последние pre-execute/complete ids, spinlock |
| `g_ElishPepLpiConfig` | `0x1400051a0` | runtime-конфиг (RegisterAsPep, OverrideLpiStates, PreExecuteStatus, …) |
| `g_ElishPepLpiPlugin` | `0x1400066e8` | `POHANDLE`, который вернул PoFx |

Функции: `ElishPepLpiNotify` RVA `0x140001000`, `ElishPepLpiRegister` `0x140001910`, `ElishPepLpiAcceptProcessor` `0x140001a58`.

IOCTL (control device `\\.\ElishPepLab`):

| IOCTL | Код | Выход |
|---|---|---|
| `IOCTL_ELISHPEP_GET_COUNTERS` | `0x00226000` | `ELISH_PEP_LPI_COUNTERS` |
| `IOCTL_ELISHPEP_GET_STATE` | `0x00226004` | `ELISH_PEP_LPI_STATE` |
| `IOCTL_ELISHPEP_RESET_COUNTERS` | `0x0022A008` | — (счётчики, не регистрация) |
| `IOCTL_ELISHPEP_GET_CONFIG` | `0x0022600C` | `ELISH_PEP_LPI_CONFIG` |

Коды считаются макросом `CTL_CODE(FILE_DEVICE_UNKNOWN=0x22, 0x800..0x803, METHOD_BUFFERED=0, FILE_READ_DATA=1 / FILE_WRITE_DATA=2)`; проверять по `elishpep_lab.c:19-26`.

### 2.4. Режимы и параметры

`HKLM\SYSTEM\CurrentControlSet\Services\elishpeplab\Parameters`:

| Параметр | По умолчанию | Смысл |
|---|---:|---|
| `RegisterAsPep` | **0** | 0 — только библиотека/счётчики, **не** вызывает `PoFxRegisterPlugin`; 1 — эксперимент «второй PEP» |
| `OverrideLpiStates` | 0 | значение для 0x22; 0 = использовать `_LPI` (как qcpep) |
| `PreExecuteStatus` | 0 | статус, который вернёт 0x25; `0xC0000001` — имитация отказа qcpep |
| `RegistrySnapshot` | 1 | писать `LpiSnapshot` в реестр после 0x22/0x23/0x24 (только PASSIVE) |
| `VerboseDebug` | 1 | `DbgPrintEx` в PASSIVE-обработчиках |

Переключение режима (пример для координатора; делать только под kd):

```bat
reg add HKLM\SYSTEM\CurrentControlSet\Services\elishpeplab\Parameters /v RegisterAsPep /t REG_DWORD /d 1 /f
```

INF ставит `StartType=0`, `LoadOrderGroup=Core Platform Extensions` — чтобы при `RegisterAsPep=1` успеть до инициализации PPM. Это **риск**: см. §5.

### 2.5. Чего в модуле нет

- Ни одного `MmMapIoSpace`, `WRITE_REGISTER_*`, TCS/RPMh/PDC/ICB/AOP.
- Ни KMDF/WDF: только `ntoskrnl.lib` + `hal.lib` (импорты — `out\verify.txt`).
- Ни обработки DPM/ACPI: callback'и есть (DPM обязателен для регистрации), но возвращают `FALSE`; устройства/клоки этот драйвер не обслуживает.
- Ни подписи/каталога: `.cat` не создавался.

---

## 3. Сборка и проверка

### 3.1. Команда

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File C:\elish-pc\work\dev\elishpep-lab\build-elishpep.ps1
```

Скрипт использует уже распакованный WDK/SDK из `C:\elish-pc\work\dev\elishpcie-gpio20\winsdk` (при отсутствии — распакует три `.nupkg` из `data\share\winsdk` в локальный `.\winsdk`). Никаких записей вне `elishpep-lab` нет.

### 3.2. Результат

| Параметр | Значение |
|---|---|
| Файл | `out\elishpep-lab.unsigned.sys` |
| Размер | **15 872** байта |
| SHA1 | **`8c0d870d2c4c9594a95bd1ef6c5754c36e3c2980`** |
| Формат | PE32+ ARM64 (`IMAGE_FILE_MACHINE_ARM64`), `IMAGE_SUBSYSTEM_NATIVE`, 4 секции |
| Подпись | отсутствует (`CertificateTableRVA=0`) |
| Импорты | `ntoskrnl.exe` (в т.ч. `PoFxRegisterPlugin`, `IoCreateDevice`, `Zw*`), `HAL.dll` (`KeQueryPerformanceCounter`, `KeGetCurrentIrql`) |
| PDB | `out\elishpep-lab.pdb` (GUID `{438F8C1F-DB45-5CFD-4C4C-44205044422E}`, Age 1) |
| MAP | `out\elishpep-lab.map` |
| Компилятор | clang 21.1.5, lld 21.1.5, WDK 10.0.28000.2526, SDK 10.0.28000.2957 |
| Предупреждения | 0 (clang-логи пустые) |
| Воспроизводимость | `/Brepro`; две сборки подряд дали одинаковый SHA1 `8c0d870d…` |

SHA1 исходников/скрипта — в `sha1`/`sha1.txt`:

```
8c0d870d2c4c9594a95bd1ef6c5754c36e3c2980  out/elishpep-lab.unsigned.sys
6e9dfcd64f921d29bfebb4c9a28650db6ca7a79c  src/elishpep_lpi.c
fdd50034d7ccd16a0618abf2e16486c6f3c56eb2  src/elishpep_lpi.h
2c06877e2a4f06aec0a97143231008a2233ad5ce  src/elishpep_lab.c
e744ab7aaabb89b2e22964595f319af87bf98a20  src/elishpep-lab.inf
cd7059e7178b064000716917b2c5004d28b5199a  build-elishpep.ps1
```

### 3.3. Что проверено статически

- `C_ASSERT(sizeof(PEP_INFORMATION)==0x20)` и `C_ASSERT(sizeof(PEP_KERNEL_INFORMATION)==0x60)` — ABI совпадает с ожиданиями ядра (`pep_x.h`).
- `llvm-readobj --file-headers --coff-imports` — ARM64/native, нет WDF, есть `PoFxRegisterPlugin` (`out\verify.txt`).
- `llvm-pdbutil dump -publics` — символы `g_ElishPepLpiCounters`, `g_ElishPepLpiState`, `ElishPepLpiNotify`, `ElishPepLpiRegister` присутствуют.
- `lld-link` без ошибок; `.pdb`/`.map` сгенерированы; `/Brepro` даёт повторяемый SHA1 (проверено двумя сборками).
- Компиляторные логи `out\clang-lpi.log`, `out\clang-lab.log` — пустые (0 предупреждений).

**Не проверено:** загрузка на планшете, реальный `PoFxRegisterPlugin`, доставка 0x22–0x28, поведение с qcpep. Это запрещено условием задачи и требует отдельного kd-прогона.

---

## 4. План проверки под kd (не выполнять без разрешения)

### 4.1. Подготовка

1. Бэкап `win`/известный рабочий образ; kd запущен **до** загрузки (`docs/RUNBOOK.md`).
2. Установить драйвер как root-устройство (`pnputil /add-driver out\elishpep-lab.inf /install` после подписи/тест-режима) — **только координатор**.
3. Первый прогон — `Parameters\RegisterAsPep=0`: проверяем, что драйвер грузится, control device открывается, счётчики читаются, qcpep/DRIPS не затронуты.
4. Второй прогон — `RegisterAsPep=1`, под kd, с бэкапом. Одна правка на загрузку.

### 4.2. Символы

```
.sympath+ C:\elish-pc\work\dev\elishpep-lab\out
.reload /f elishpeplab.sys
lm m elishpep*
```

Если PDB не подхватился, использовать MAP/RVA:

```
bu elishpeplab+0x1910      ; ElishPepLpiRegister
bu elishpeplab+0x1000      ; ElishPepLpiNotify
bu elishpeplab+0x1a58      ; ElishPepLpiAcceptProcessor
```

### 4.3. Точки останова

| Точка | Зачем | Что читать |
|---|---|---|
| `bu elishpeplab!ElishPepLpiRegister` | факт вызова регистрации | на возврате `gu; r eax`; `dq elishpeplab!g_ElishPepLpiCounters+...` (RegisterStatus) |
| `bu elishpeplab!ElishPepLpiAcceptProcessor "r x1,x2; g"` | пришла ли PPM-нотификация второму PEP | `x1` = Notification (0x22–0x28), `x2` = Data |
| `bu elishpeplab!ElishPepLpiNotify "r x0,x1; g"` | то же на уровне библиотеки | `x0` = Notification, `x1` = Data |
| `bu qcpep8250+0x7feb0` | qcpep получил 0x22 | `OverrideLpiStates` |
| `bu qcpep8250+0x801d0` | qcpep получил 0x24 | входной `Count`/указатель |
| `bu qcpep8250+0x80750` | qcpep получил 0x25 | `{Status, Count, ids}` |
| `bu qcpep8250+0x15db0` | qcpep вошёл в platform.DRIPS | `kb` |

Счётчики (PDB):

```
dt elishpeplab!ELISH_PEP_LPI_COUNTERS
dq elishpeplab!g_ElishPepLpiCounters L 0x40
dq elishpeplab!g_ElishPepLpiState L 0x40
```

Если PDB нет — по MAP:

```
dq elishpeplab+0x5000 L 0x40    ; counters
dq elishpeplab+0x51c0 L 0x40    ; state
```

### 4.4. Ожидание / реальность

| Сценарий | Ожидание | Реальность (заполнить после прогона) |
|---|---|---|
| `RegisterAsPep=0` | драйвер грузится, `Registered=0`, qcpep работает, DRIPS не меняется | — |
| `RegisterAsPep=1`, qcpep владеет PEP0 | `RegisterStatus` либо ошибка, либо 0; но `Calls[0x22..0x28]` у нас = 0, у qcpep > 0 | — |
| `RegisterStatus=0` и наши `Calls>0` одновременно с qcpep | второй PEP реально получает LPI (broadcast/unsupported) — **не продолжать**, это риск | — |
| наши `Calls>0`, qcpep `0x80750` больше не hit | мы отобрали PPM у qcpep; DRIPS сломается (наш 0x25 — no-op) — **немедленный откат** | — |
| `PpmPlatformStates` | `dx -r2 ((nt!_KPRCB*)@$prcb)->PowerState.IdleStates`; `x nt!PpmPlatformStates*`; `!pep` | — |

**Ожидаемый вердикт по текущей архитектуре:** либо `RegisterStatus != 0`, либо регистрация есть, но 0x22–0x28 к нам не приходят. Это подтвердит §1.2.

### 4.5. Что смотреть в `PpmPlatformStates`

- `dx -r2 ((nt!_KPRCB*)@$prcb)->PowerState.IdleStates` — список C-состояний; если глубокие disabled, DRIPS недостижим независимо от PEP.
- `x nt!PpmPlatformStates*` / `dx -r2 nt!PpmPlatformStates` — опубликованные платформенные состояния; при `0x24 Count=0`/disabled их не будет.
- `!pep` (если расширение есть) — зарегистрированный plugin; в нашем случае второй.
- `!ppmidle` / `!ppmidleaccounting` — выбор/учёт idle.
- На qcpep: `0x80750` hit + `Status=0xC0000001` означает отказ pre-execute, а не «PEP не вызвали».

---

## 5. Риски и ограничения

1. **Не является заменой qcpep.** Нет DPM/ACPI, RPMh/TCS, PDC, ICB/BCM, AOP. Если поставить его единственным PEP (например, переименовать в qcpep/подменить service), платформа потеряет клоки/питание устройств и, вероятно, не загрузится.
2. **Второй PEP — unsupported.** Даже если `PoFxRegisterPlugin` вернёт успех, поведение PPM не документировано: возможен перехват у qcpep, потеря DRIPS, зависание. Только под kd, с бэкапом.
3. **`0x25` врёт.** Возвращает `STATUS_SUCCESS`, не программируя железо. Если ОС поверит, она попробует войти в состояние, которое никто не подготовил. Для lab это допустимо; для боевого PEP — нет.
4. **Boot-start + Core Platform Extensions.** При `RegisterAsPep=1` драйвер грузится очень рано; ошибка в callback'ах может повесить загрузку. `RegisterAsPep=0` по умолчанию смягчает.
5. **Реестр из callback.** `LpiSnapshot` пишется на PASSIVE после 0x22/0x23/0x24; это может задерживать инициализацию. Отключается `RegistrySnapshot=0`.
6. **Unload/remove после регистрации.** PoFx не поддерживает unregister; драйвер делает `KeBugCheckEx(DRIVER_VIOLATION)` при выгрузке/remove (как WDK-пример). Это ожидаемо, но означает: после `RegisterAsPep=1` — только перезагрузка.
7. **ACPI `_LPI` выключен.** В v8g `Flags=0` у C2–C4/D2/D4/DRIPS; пока их не вернуть, `DRIPS=0` — норма. Не путать с отказом PEP. См. `work\deepseek\20261106-152123-lpi-tree.answer.md`.
8. **Подпись.** Бинарник unsigned; для загрузки нужен тестовый режим/сертификат и подпись координатора. Каталог `.cat` не создавался.
9. **PDB.** В образе прописан абсолютный путь `C:\elish-pc\...\elishpep-lab.pdb`; на планшете его нет. Для kd скопировать PDB в symbol path и сделать `.reload`; GUID/Age совпадают.

---

## 6. Откат

| Ситуация | Действие |
|---|---|
| Драйвер установлен, `RegisterAsPep=0` | `sc stop elishpeplab` / удалить root-устройство; перезагрузка не обязательна, но безопаснее |
| `RegisterAsPep=1`, регистрация прошла | **Не** пытаться остановить/выгрузить (bugcheck). Перезагрузить в старый образ/с `RegisterAsPep=0`; при необходимости `pnputil /delete-driver ... /uninstall` и `sc delete elishpeplab` |
| Загрузка зависла/BSOD | Старый образ (`fastboot boot`/APK), kd `.reboot`; проверить `HKLM\...\Services\elishpeplab\Parameters` |
| Заменили qcpep (не этот сценарий) | Вернуть qcpep INF/службу и старый образ; `startoverride-fix` |

---

## 7. Изменения / инвентарь

**Все изменения — только новые файлы внутри `C:\elish-pc\work\dev\elishpep-lab`.** Оригиналы (`data\share`, `work\dev\d3-pep`, `work\mimo\acpi-cur`, `docs`) не менялись.

| Путь | Размер | SHA1 |
|---|---:|---|
| `src\elishpep_lpi.c` | 19 640 | `6e9dfcd6…` |
| `src\elishpep_lpi.h` | 6 200 | `fdd50034…` |
| `src\elishpep_lab.c` | 15 262 | `2c06877e…` |
| `src\elishpep-lab.inf` | 2 223 | `e744ab7a…` |
| `build-elishpep.ps1` | 7 796 | `cd7059e7…` |
| `out\elishpep-lab.unsigned.sys` | 15 872 | `8c0d870d…` |
| `out\elishpep-lab.pdb` | 131 072 | — |
| `out\elishpep-lab.map` | 18 309 | — |
| `analysis\ntoskrnl-pofx-excerpt.txt` | 10 412 | — |
| `analysis\qcpep-lpi-handlers.txt` | 22 012 | — |

Контрольные SHA1 оригиналов (не менялись):

- `work\dev\d3-pep\qcpep8250.src1216.sys` = `1216D3CA2B8ABAF065079C6F3CFB5E0F239CE965` (совпадает с установленным 1216D3CA).
- `data\share\drv\kona\Drivers\SOC\PowerManagement\qcpep.wp8250.inf` = `8D582D87BCF7811426191EE30CD0B59504869D48`.

---

## 8. Вывод и следующий шаг

1. **По (a):** сосуществование второго PPM/LPI-PEP с qcpep невозможно как поддерживаемый сценарий. Модуль поэтому — «библиотека обработчиков + экспериментальная регистрация», а не боевой PEP. Это прямое следствие архитектуры PoFx (один PEP на процессор) и того, что qcpep уже владеет `ACPI\QCOM2519`.
2. **Для быстрого ответа на вопрос «почему нет DRIPS»** дешевле не новый драйвер, а bp на qcpep `0x80750`/`0x15DB0` и проверка `PpmPlatformStates`/`IdleStates`; патч qcpep уже готовится в `work\dev\qcpep-lpi`.
3. **Для чистого PEP** этот модуль — готовый LPI-слой: его можно встроить в будущий `elishpep` с полным DPM/ACPI и RPMh/PDC. Тогда `RegisterAsPep` станет штатной регистрацией единственного PEP, а не экспериментом.
4. **Сегодня:** ничего не запускать на планшете; при необходимости — только `RegisterAsPep=0` для проверки загрузки/IOCTL, затем отдельный kd-прогон с `=1` и бэкапом.

---

### Источники

- WDK 10.0.28000: `pep_x.h:286-315,701-707,1421-1531,1704-1738`; `pepfx.h:1372-1429`.
- Документация: [PoFxRegisterPlugin](https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/pepfx/nf-pepfx-pofxregisterplugin), [PoFxRegisterPluginEx](https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/pepfx/nf-pepfx-pofxregisterpluginex), [PEP_INFORMATION](https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/pepfx/ns-pepfx-_pep_information), [PoFxRegisterCoreDevice](https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/pepfx/nf-pepfx-pofxregistercoredevice), [PEP_KERNEL_INFORMATION_STRUCT_V3](https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/pepfx/ns-pepfx-_pep_kernel_information_struct_v3), [PEP_PPM_LPI_COMPLETE](https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/pep_x/ns-pep_x-_pep_ppm_lpi_complete), [PEP ACPI Sample](https://learn.microsoft.com/en-us/samples/microsoft/windows-driver-samples/pep-acpi-sample/), [Using PEPs for ACPI services](https://learn.microsoft.com/en-us/windows-hardware/drivers/kernel/using-peps-for-acpi-services).
- Локальные: `work\mimo\acpi-cur\elish-v8g-h1only-DSDT.dsl:937-940`; `data\share\drv\kona\Drivers\SOC\PowerManagement\qcpep.wp8250.inf:32`; `work\deepseek\20261106-142659-sleep-pep.answer.md:34-66`; `work\deepseek\20261106-151940-pep-lpi-exec.answer.md:15-52`; `work\deepseek\20261106-152123-lpi-tree.answer.md:9-14,202-211`; `analysis\ntoskrnl-pofx-excerpt.txt`; `analysis\qcpep-lpi-handlers.txt`.
