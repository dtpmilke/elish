# Проверка без устройства

## Что запускается локально

Единая команда:

    powershell -NoProfile -ExecutionPolicy Bypass -File .\validate-all.ps1

Она проверяет:

1. host x64 regression tests для profile/ring/fence и PnP с моками;
2. отказ при неизвестной ревизии, отсутствии ресурсов и сбое запуска;
3. ARM64 и AMD64 compile и /analyze всех трёх исходников проекта;
4. PE32+ link с /GS и GsDriverEntry, карта символов для каждой архитектуры;
5. проверка PE machine type, Native subsystem и ненулевого entry point;
6. InfVerif /w и InfVerif /h;
7. Inf2Cat для Windows 11 24H2 ARM64 и AMD64;
8. ApiValidator с Universal DDI list соответствующей архитектуры;
9. SHA-256 совпадение .sys в out и package.

ElishA6xx.cat создаётся unsigned. Подпись и установка намеренно не
выполняются.

## Что добавит VM

Для Windows 11 x64 build 26100 есть отдельный package-vm/ с
ElishA6xxVm.inf, ElishA6xxVm.sys и ElishA6xxVm.cat. Синтетический ID
ROOT\ELISHA6XXVM предназначен для отдельного гостевого devnode. На
будущем гостевом прогоне фиксировать фактический статус DxgkInitialize,
вызов AddDevice и, если он достигнут, результат StartDevice и cleanup.
Dxgkrnl может отказать уже при регистрации неполной таблицы DDI.
Текущий native Start запрашивает device information и завершится ошибкой
до запуска адаптера. Положительные сценарии Start и restart в этом
срезе покрыты моделью с моками. В госте пакет пока не запускался.

Целевой контракт render-only описан в SPEC.md. Caps, context/allocation,
paging/submit, IRQ, reset и совместимость UMD ожидают реализации.

## Что требует устройства

Реальное устройство нужно для resource translation, clocks/resets, firmware
upload, interrupts, IOMMU/DMA, command submission, GPU hang recovery и
вывода кадра. Эти результаты нельзя честно заменить VM.
