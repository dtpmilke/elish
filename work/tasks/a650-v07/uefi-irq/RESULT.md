# UEFI и ресурсы GPU0 последнего теста QCDX

Для загрузки перед тестом 12 декабря журнал ПК фиксирует отправку `Mu-elish-dcvs1-pep12c-soid3.img`. Распаковка именно этого образа подтверждает `_CRS` GPU0 с десятью окнами памяти и четырьмя IRQ, включая `GFX_INTERRUPT` с GSI `0x14C`. Все десять окон совпали с отчётом Windows той же загрузки. Windows-снимок сделан при BasicDisplay и не содержит строк IRQ. Фактическое назначение translated IRQ в запуске QCDX остаётся неизвестным.

## Привязка к тесту и проверка образа

- Лаунчер задаёт путь `data/xe/elish-gpu/next/img/Mu-elish-dcvs1-pep12c-soid3.img`, проверяет SHA-256 перед отправкой и вызывает временный `fastboot boot`. Локальный файл даёт `e190c0b04d2e3bb0c018101f1501b7ba5d63126ae0e14aa3cf391ae6fab77fdf`, как в журнале запуска. `BOOT_SENT=ELISH_SERIAL` фиксирует отправку образа с ПК. [Лаунчер, строки 13–27 и 51](../../auto-boot-gpu-20261210/boot-gpu-pep12c.ps1#L13) · [Журнал запуска](../../a650-v06/boot.log)
- Windows ARM64 build 26300, `BOOT=2026-12-12T15:25:45.1887630+04:00` и тот же GPU0 `ACPI\VEN_QCOM&DEV_253A&SUBSYS_MTP08250&REV_0D1E\0` связывают исходный PnP-снимок с пробой, переключением и возвратом. Для `oem7.inf` PnP 410 в 16:16:23.555, затем `CM_PROB_FAILED_POST_START` (43), после возврата PnP 410 для `display.inf` в 16:16:32.573. Код 43 сам по себе не указывает стадию ресурса или драйвера. [Исходный снимок](../../a650-v06/live.log#L1) · [Переключение](../../qcdx-0d1e/switch.log#L12) · [События](../../qcdx-0d1e/events.log#L1)
- Из Android boot image прочитан gzip kernel, затем раскрыт GUID-defined LZMA раздел DXE firmware volume и извлечён FFS `AcpiTables` (`7e374e25-8e01-4fee-87f2-390c23c606cd`). В нём 14 RAW-секций таблиц. Проверены размеры всех секций и контрольные суммы DSDT/SSDT. Снимок AML или аттестация UEFI в последней Windows-сессии не снимались. Дамп после отката — Mini Kernel Dump, содержащий регистры и стек. [Распаковщик](../../nokd-20261115/verify_uefi_baseline.py#L31) · [Анализ дампа](../../qcdx-0d1e/analysis.log#L30)

## Что определяет GPU0

Упакованный `SSDT`, OEM Table ID `ELSHGPU`, имеет длину 28 653 байт и SHA-256 `d06300e142a99124892a8a700102d9b77bb72c8c76de0109e5b7ac50874bda3e`. Он побайтно равен историческому `live-SSD3.aml`. Методы `\_SB.GPU0._CRS` и `RESI` в этом AML дают буфер `0x9E` байт и 14 строк `RESOURCE` после двух элементов заголовка `RESI`. Порядок и значения проверены по самим байтам из образа. [Исторический AML](../../clean-install-20261206/gpu-ssh/live-SSD3.aml) · [Читаемая декомпиляция](../../clean-install-20261206/gpu-ssh/live-SSD3.dsl#L27)

| Позиция `_CRS` с нуля | Роль из `RESI` | GSI |
|---:|---|---:|
| 2 | `DISPLAY / VSYNC_INTERRUPT` | `0x73` |
| 5 | `GRAPHICS / GFX_INTERRUPT` | `0x14C` |
| 12 | `VIDEO / VIDC_INTERRUPT` | `0xCE` |
| 13 | `VIDEO / VIDC_WD_INTERRUPT` | `0xCF` |

В каждой строке IRQ содержится `ExtendedInterrupt` с одним GSI и байтом flags `0x01`. Эти номера относятся к ACPI; Windows vector, IRQL, группа и affinity в таблице не закодированы.

В упакованном `DSDT SDM8250` методы основной декларации GPU0 называются `XCRS` и `XESI`. Оба буфера `XCRS` содержат по девять окон и четыре IRQ, с другими GFX/GMU адресами. Набор десяти окон из Windows ровно совпадает с отдельным `ELSHGPU._CRS` и отличается от обоих `XCRS`. Упакованный DSDT (`6a5f258143236dd0f5b3495f6ad3cea28be5b2e143e9dbb132cb18331be0a7e8`) и исторический live DSDT отличаются только четырьмя байтами. Смещения `0x42`–`0x43` меняют `SOID` с `0` на `0x164`, `0x86` меняет `SDFE` с `0` на `0x5D`, `0x09` — байт ACPI checksum. Эти отличия лежат перед `Device (GPU0)`. [Исторический DSDT](../../clean-install-20261206/gpu-ssh/live-dsdt.aml) · [Декомпиляция XCRS](../../clean-install-20261206/gpu-ssh/live-dsdt.dsl#L67444)

## Windows и текущий парсер v0.7

- В исходном Base64-выводе `pnputil /enum-devices /drivers /resources /services` и читаемом журнале совпали все десять пар `base–end`, в том же порядке окон, что в `_CRS` SSDT. IRQ/ALLOC-строк для данного захвата нет. Отчёт отражает BasicDisplay с problem 0 и не даёт пары `CM_RESOURCE_LIST` на PnP StartDevice для QCDX. [Исходный файл](../../a650-v06/gpu-resources.raw) · [Читаемый журнал](../../a650-v06/gpu-resources.log#L44) · [Команда захвата](../../a650-v06/gpu-resources.ps1#L7)
- `ElishGpu0Profile` v0.7 совпал с SSDT по 14 типам в исходном порядке и по всем адресам и длинам памяти. `ElishFindA650Resources` раньше проверяет окна GPU и GMU и требует хотя бы один подходящий translated IRQ. При подаче только 10 memory её результат — `STATUS_DEVICE_CONFIGURATION_ERROR` на фазе `translated-resources`. Если общий preflight прошёл, `ElishFindA650GfxInterruptCandidate` дополнительно требует 14 строк, четыре пригодных line IRQ и отсутствие совпадающих IRQ vector внутри группы. Результат этой функции — индекс кандидата 5. Его недостаточно, чтобы подтвердить исходную роль дескриптора Windows, например после перестановки двух одинаковых типов. [Общая проверка](../src/a650_windows_io.c#L28) · [Профиль и выбор кандидата](../src/a650_windows_io.c#L70) · [Порядок вызовов](../src/a650_resource.c#L21)

Отсутствие строк IRQ в `pnputil` подтверждено для данного Windows-снимка. Чтобы установить, был ли GFX IRQ в списке, который получил QCDX, нужен сохранённый полный захват raw/translated для того же PDO в момент StartDevice. Текущие данные поддерживают соответствие окна памяти образу, но не связывают отсутствие IRQ в `pnputil` с причиной кода 43.

## Повтор проверки

Из `C:\elish-pc` запустить `python -B work/tasks/a650-v07/uefi-irq/verify.py`. Проверка читает точный образ, бинарные AML, исходный PnP-снимок и код профиля. Полный результат выдаётся в JSON. [Проверка](verify.py) · [Проверенный вывод](CHECK.json)
