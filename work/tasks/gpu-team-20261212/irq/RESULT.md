# Выбор прерывания A650

`a650_irq.c` принимает полный набор нормализованных описателей `_CRS` с ролями из `RESI` и два списка Windows из одного назначения ресурсов GPU0. Он проверяет исходные индексы, типы и число элементов в трёх массивах, адреса и длины raw-окон, длины translated-окон и raw GSI. Выбирается единственная строка `GFX_INTERRUPT` из `GRAPHICS`. Из translated-IRQ на той же позиции возвращаются `Vector`, `Level`, `Group` и `Affinity`. Совпадение raw GSI или пары translated group/vector с другой строкой IRQ выдаёт неоднозначность. Любой отказ очищает результат.

## Данные и проверки

В SSD3 на строках 27–159 находятся `_CRS` и `RESI` для `\_SB.GPU0`. После двух числовых элементов заголовка `RESI` идут 14 пакетов `RESOURCE`, по одному на каждый ресурс `_CRS` в этой выгрузке. Строка `GFX_INTERRUPT` / `GRAPHICS` находится на позиции 5 при нумерации с нуля, её `_CRS` ExtendedInterrupt даёт GSI `0x14C`. `VSYNC_INTERRUPT` занимает позицию 2 и даёт GSI `0x73`, `VIDC_INTERRUPT` и `VIDC_WD_INTERRUPT` занимают позиции 12 и 13 и дают `0xCE` и `0xCF`. PnP-выгрузка перечисляет IRQ и окна отдельными блоками и подтверждает значения внутри типов. Подтверждение общего порядка и translated-полей требует парных списков. [SSD3](../../clean-install-20261206/gpu-ssh/live-SSD3.dsl) · [PnP-выгрузка](../../clean-install-20261206/gpu-ssh/gpu0-live-resources.txt)

На строках 28–67 `ElishFindA650Resources` считает пригодные translated IRQ. На строках 353–395 `ElishFindA650CpInterrupt` использует фиксированный raw GSI `0x14C` и парную позицию из двух списков. Новый модуль сверяет роль и raw GSI с данными `_CRS` / `RESI`, а вектор получает из translated-списка. [a650_windows_io.c](../../gpu-wddm-from-scratch-20261206/src/a650_windows_io.c)

Офлайн-команда из корня проекта. Ожидаются `PASS` для всех сценариев и `PASS ARM64 compile`.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File work/tasks/gpu-team-20261212/irq/run-tests.ps1
```

Прошли 19 сценариев на x64 и компиляция ARM64 с `/kernel /W4 /WX`. `llvm-readobj` подтвердил `COFF-ARM64` и `Machine 0xAA64` для `build/a650_irq.arm64.obj`. SHA-256 объекта проверенного прогона `4c1b4e6b4c0a0c676c8d30bf8c640c43ca70ba7f17024ada5b4781e8d9477d50`.

Тесты воспроизводят порядок и raw-значения SSD3. Все translated-векторы, IRQL, группы и маски заданы синтетически. Среди сценариев есть перестановка двух translated IRQ с сохранёнными исходными индексами, подстановка VSYNC, набор только с VSYNC и VIDEO, повтор роли или идентификатора, неполные списки и поля translated GFX, а также успешный выбор роли с другим индексом и GSI. SHA-256 `live-SSD3.dsl` равен `1943b6d6a7fb959f225a7e83cffb885bf21455d1dca5439f87411db4376a7d96`, `gpu0-live-resources.txt` равен `ce815299437a7d6225b37405b31aabf6d41da57c4bd8a4cd23c25575b1272e75`.

## Что нужно для интеграции

- Нужна пара настоящих `CM_RESOURCE_LIST` из одного PnP `IRP_MN_START_DEVICE` для того же PDO GPU0 и того же назначения ресурсов. Локальный WDK 10.0.26100.0 описывает `Parameters.StartDevice.AllocatedResources` и `AllocatedResourcesTranslated` в `km/wdm.h:33358–33359`. У `DXGK_DEVICE_INFO` в `km/dispmprt.h:1671–1675` есть только `TranslatedResourceList`, который получает текущий `DxgkCbGetDeviceInformation` на строках 82–84. Канал получения raw на текущем пути запуска ещё не определён. [wddm_render.c](../../gpu-wddm-from-scratch-20261206/src/wddm_render.c)
- Нужны `_CRS` и `RESI` того же GPU0 и проверенный разбор их версии и формата. Адаптеру нужно проверить записи `RESOURCE` и их типы, восстановить порядок `_CRS`, проверить одну полную пару списков PnP и фиксировать индексы при первом обходе. Текущий формат принимает дескрипторы памяти и уровневые IRQ. Адаптер должен отклонять неподдерживаемые ресурсы и передавать `Group` из WDK при наличии поля.
- Источник парности для однотипных IRQ — исходные позиции из этого назначения Windows. Перестановка до фиксации индексов не обнаруживается по translated vector/affinity. Для проверки нужен совместный снимок с привязкой к одному PDO и одному назначению ресурсов.
