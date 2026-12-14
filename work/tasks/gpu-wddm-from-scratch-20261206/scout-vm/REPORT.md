# Read-only VM / hypervisor scout

Дата: 2026-12-06  
Рабочая область: `C:\elish-pc`  
Режим: только чтение. ПО не устанавливалось, VM не создавались, настройки хоста не менялись.

## Наблюдения на ПК

- ОС: Windows 11 Pro, build `26300`, `x64-based PC`, 16 logical processors.
- `Win32_ComputerSystem.HypervisorPresent = True`.
- Hyper-V доступен и активен:
  - модуль PowerShell `Hyper-V 2.0.0.0` присутствует в `C:\Windows\System32\WindowsPowerShell\v1.0\Modules\Hyper-V\2.0.0.0`;
  - службы `vmms` (Running/Automatic), `vmcompute` (Running/Manual) и `hns` (Running/Manual) обнаружены;
  - `Get-VM` не вывел зарегистрированных VM;
  - `Get-VMSwitch` не вывел виртуальных switch.
- VMware: CLI `vmrun`/`vmware` не найден, типичные каталоги `C:\Program Files\VMware` и `C:\Program Files (x86)\VMware` отсутствуют, соответствующие службы не обнаружены.
- VirtualBox: `VBoxManage` не найден, `C:\Program Files\Oracle\VirtualBox` отсутствует, `vboxdrv`/`vboxsup` не обнаружены.
- QEMU: `qemu-system-x86_64`, `qemu-system-aarch64` и `qemu-img` не найдены; типичные каталоги QEMU отсутствуют.
- WSL присутствует; `wsl --list --verbose` показал остановленный `Ubuntu-24.04` (version 2). Это не готовая Windows VM и не средство загрузки ARM64 display miniport.
- `systeminfo` сообщил: `A hypervisor has been detected`; это подтверждает работающий слой гипервизора, но не наличие гостевой VM.

## Вывод по доступности

Практически доступен только уже установленный Hyper-V. На текущем x64-хосте это пригодно для изолированной Windows x64 VM и проверки INF/CAT/политик установки, но не для загрузки ARM64 `.sys` как рабочего ARM64 display miniport. VMware, VirtualBox и QEMU в текущей инвентаризации недоступны.

## Безопасный план generic Windows VM проверки

План является проектом следующего офлайн-среза; в этой разведке он не выполнялся.

1. Подготовить отдельный disposable Hyper-V Gen 2 Windows x64 guest только после отдельного допуска. Использовать VHDX/VM-папку внутри task workspace, отключить сеть или оставить Internal-only, не подключать shared folders/USB/GPU passthrough и не использовать физический Adreno.
2. До запуска проверить пакет статически и сохранить хеши: состав (`INF`, `SYS`, `CAT`), PE machine для каждого `.sys`, `Class=Display`, `TargetOSVersion`, HWIDs, service/install sections, отсутствие post-install scripts. Не запускать неизвестные EXE/MSI.
3. В disposable guest выполнить только штатные проверки WDK/Windows: `InfVerif`, `signtool verify /kp` и, при необходимости, offline DISM/`pnputil` на копии гостевой ОС. Ожидаемый отдельный результат для неподписанного пакета — отказ политики подписи/стейджинга; это не считать проверкой работоспособности драйвера.
4. Если нужен тест загрузки, использовать только гостевую тестовую ОС с явно зафиксированным test-signing режимом и snapshot до изменения. Не ослаблять политику на хосте и не переносить тестовый режим на планшет. Для ARM64 package на x64 guest ожидаем архитектурный отказ; его фиксировать как отрицательный compatibility result.
5. Проверить журналы гостя (`SetupAPI.dev.log`, Code Integrity, Kernel-PnP/Display), `pnputil /enum-drivers` и код проблемы устройства. Сохранить только текстовые логи и хеши в отдельной task-папке; после теста удалить VM только с отдельного допуска.
6. Оценивать результат по трём независимым уровням: (a) корректность/применимость INF, (b) подпись и staging policy, (c) фактическая загрузка и rendering. Generic VM может дать evidence только по (a), (b) и частично по синтетическому display path.

## Что невозможно доказать без Adreno

Без физического Qualcomm Adreno нельзя доказать, что пакет реально работает с целевым display miniport: MMIO/firmware/IRQ/DMA, ring/fence и submit semantics, power/reset, TDR/recovery, device-specific HWID/resource mapping, WDDM scheduling и взаимодействие Qualcomm-драйвера с D3D9On12. Наличие картинки или успешный staging в Hyper-V/WARP не доказывает работу на Adreno и не заменяет device/KD проверку.

## Границы и критерий приёмки

Этот отчёт содержит только read-only наблюдения хоста и безопасный план. Никаких VM, установок, изменений BCD/boot/signing/DriverStore, обращений к `ELISH_SERIAL` или живому KD не выполнялось. Приёмка этого scout-среза: зафиксированы доступные средства, отсутствие VMware/VirtualBox/QEMU по локальным признакам и явная граница доказуемости без Adreno.
