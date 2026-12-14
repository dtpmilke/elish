# ElishA650Render 0.7.12 — компоненты питания и F-state

12 декабря 2026. Только ПК. Неподписанная сборка ROOT для разработки. Не устанавливать. Планшет и BasicDisplay не изменялись.

## Источники и пределы

В work/tasks/clean-install-20261206/gpu-ssh/live-SSD3.dsl:218–6744 метод H1MD описывает компоненты 1–11. H0MD с 6745 содержит компонент 0. Для индексов 2–4 есть F0, F1, F2. У остальных есть F0 и F1. Итого 27 записей. В 1/F0 запрашивается cx_gdsc. resource-check/check.py сверяет порядок, состояния и CX по закреплённому хешу DSL. Это снимок одной конфигурации.

Формат вывода следует [типам запросов WDDM](https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/d3dkmddi/ne-d3dkmddi-_dxgk_queryadapterinfotype). Назначение GUID и Providers описано в [DXGK_POWER_RUNTIME_COMPONENT](https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/d3dkmddi/ns-d3dkmddi-_dxgk_power_runtime_component). По [контракту F-state](https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/d3dkmddi/nc-d3dkmddi-dxgkddisetpowercomponentfstate) требуется SupportRuntimePowerManagement. Обработчик не запрашивает Active. Поддержаны синхронные переходы через F0.

## Проверки

1. Severity 1. src/wddm_render.c:133 проверяет принадлежность профиля PDO, форму состояний, GUID, начальные состояния и зависимости, включая циклы. Профиль постоянен от AddDevice до RemoveDevice. В тесте переданы синтетические GUID, зависимость 0 от 1 и начальные F1. Восемь некорректных профилей отклонены. Проверка структуры не доказывает подлинность данных.
2. Severity 1. ElishSetFState не захватывает блокировку адаптера. При пересечении запросов второй отклоняется. Состояние меняется только при STATUS_SUCCESS. Проверены повторный вход, STATUS_PENDING с повторной попыткой, зависимость включения и выключения, F0/F1/F2 и шесть переходов при имитации Active/Idle. Реальная одновременная работа разных потоков не проверена.
3. Severity 2. Через QueryAdapterInfo прочитаны все 12 описаний, проверены короткие буферы, неверный индекс и отсутствие профиля. См. tests/mock_a650_hardware.h, round3.log:115,134. Остальные проверки в round3.log, panel.log и pair.log. WDK ARM64, анализ, InfVerif, Inf2Cat, ApiValidator прошли.

## Аппаратный путь

В src/a650_resource.c:4 ElishRuntimeForPdo возвращает NULL. Без профиля запросы компонентов отклоняются. Драйвер не объявляет SupportRuntimePowerManagement. В строке 104 сохранён STATUS_NOT_SUPPORTED. В тесте сведения о количестве получены через QueryAdapterInfo перед запуском, флаг регистрации имитируется. Фактический момент регистрации в Windows ещё не установлен. Нельзя включать Active в StartDevice на основании этого теста.

Далее нужны подтверждённые GUID, зависимости, характеристики состояний, обработчик сохранения контекста и порядок публикации DRIVERCAPS. GX и MMU1 требуют отдельных поставщиков. Аппаратный запуск и устранение артефактов не проверялись.

## Повторение

Из каталога задачи с VS 2022, WDK 26100, clang и Python. Контроль ресурсов предполагает один активный PCI-видеоадаптер ПК.

    .\tests\run-tests.ps1
    .\build-offline.ps1 -RenderOnly
    .\tests\panel.ps1
    .\resource-check\build.ps1
    .\resource-check\resources-control.exe | Set-Content -Encoding ascii resource-check/control.log
    python -B resource-check/check.py

Упаковщик читает сохранённые журналы. После изменения кода нужен новый прогон.
