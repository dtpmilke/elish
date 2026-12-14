# COMMANDS.md — единственный источник консольных команд (2026-11-08)

## 13 декабря 2026. Временная загрузка elish

В work/tasks/a650-hal-probe разово выполнен `.\once.ps1 -Tools <путь Google Platform Tools>`. Подтверждение в boot.log, повтор заблокирован boot.attempt. Для новой загрузки нужен отдельный допуск. На ПК команда `Resolve-DnsName -Name EL -Type A -LlmnrNetbiosOnly -QuickTimeout` нашла адрес после отказа прямого разрешения el.local. Старый профиль SSH из read-win.ps1 отверг ключ новой установки. Проверку хоста сохранить.

## 13 декабря 2026. Проверки на ПК

В `work/tasks/a650-hal-probe` проверены `.\run.ps1`, `python -B validate.py --test` и `..\towin-20261203\boot-windows.ps1 -CheckOnly` с явным путём Google Platform Tools. См. run2.log, imports.log, validation.log, boot-check.log. По отдельному допуску проверена подпись через `wsl.exe -d Ubuntu-24.04 -- bash /mnt/c/elish-pc/work/tasks/a650-hal-probe/sign.sh`, результат в auth.log. Скрипт закреплён за одной сборкой и не перезаписывает выходной файл.

В `work/tasks/a650-hal-domain` проверены `.\run.ps1` и `python -B tests/check-filter.py`. См. tests-run.log 110–111, 625, 633, 749 и build-run.log 99–101, 157, 175. Проверяется импорт IoGetIommuInterfaceEx. В тестах HAL заменён имитатором.

В `work/tasks/a650-gmu-oob` проверены `.\run.ps1` и `python -B tests/check-filter.py`. См. tests-run.log 605–606, 623, 627, 631, 746, build-run.log 99–101, 157, 175 и lifetime.log. Проверка OOB и повторного запуска выполняется на модели. Компоненты grant v2 и runtime v10 собраны вместе.

В `work/tasks/a650-shared-power` проверены `.\run.ps1` и `python -B tests/check-filter.py`. См. tests-run.log 591, 617, 621, 735, build-run.log 99–101, 157, 175 и lifetime.log. Внешний арбитр и HAL проверены на модели.

В `work/tasks/a650-board-owner` проверены `.\run.ps1` и `python -B tests/check-filter.py`. См. tests-run.log 583–603, build-run.log 99–101 и 175, lifetime.log. Обработчик ElishGrantGuid собран в библиотеке ARM64. Модель подставляет владельца APSS и MMU1.

В `work/tasks/a650-bringup` проверены `.\run.ps1` и `python -B tests/check-filter.py`. Результаты в mmu1-run.log, apss-run.log, tests-run.log, build-run.log и lifetime.log. Сборка рабочей ветки сохраняет номер 48 в ROOT INF. Не проверяет наличие поставщика платформы в Windows.

В `work/tasks/a650-v0748` прошли `.\run48.ps1`, `python -B tests/check-filter.py` и `python -B bundle.py` после подготовки RESULT.md, verified.log, verified.map, lifetime.log и apss-check/verified.log. Архив проверен по 135 файлам. Два отдельных SYS, только ROOT miniport прошёл проверку INF и каталога. В AddFilter локальное исключение C6014.

В `work/tasks/a650-v0747` прошли `python -B ../a650-provider-study/trace.py a:2be520:2be688`, `.\run47.ps1` и после подготовки RESULT.md, hfi-layout.log, verified.log, verified.map и apss-check/verified.log команда `python -B bundle.py`. Сверены 125 файлов. В журнале модели есть отдельные результаты HAL bounded и assigned log and HFI.

В `work/tasks/a650-provider-study` прошла `python -B icache.py` по архивным файлам. В `work/tasks/a650-v0746` проверены `.\run46.ps1`, повтор `.\tests\run-tests.ps1` с уточнённым тестом ITCM и `python -B bundle.py` после подготовки отчёта, verified.log, verified.map и apss-check/verified.log. Проверены 123 файла.

В `work/tasks/a650-provider-study` прошёл `python -B check-flow.py` для ветвления HFI и TLB на архивных образах. В `work/tasks/a650-v0745` прошли `.\run45.ps1` и после подготовки verified.log, verified.map, apss-check/verified.log и отчёта `python -B bundle.py`. Проверен 121 файл.

Из `work/tasks/a650-provider-study` прошли `python -B verify.py`, `python -B pages.py` и `.\layout.ps1`. Статическая проверка 14 вызовов, структуры MDL и сохранённой таблицы BCM. Для выборки инструкций проверены `python -B slots.py` и `python -B trace.py a:267900:267990 b:2d850:2d878`. Буква a означает QCDX p2j, b означает qcsmmu v1, диапазон RVA в hex с исключённой правой границей.

В `work/tasks/a650-v0744` прошли `.\run44.ps1`, `.\probe\build.ps1`, `.\probe\preflight.ps1 -SelfTest`. После подготовки verified.log, verified.map, apss-check/verified.log и журналов probe команда `python -B bundle.py` сверила 124 файла. Без SelfTest сценарий на ПК не запускать.

В `work/tasks/a650-v0743` прошли `.\run43.ps1`, повтор `.\tests\run-tests.ps1` с IB и IRQ, `python -B verify42.py` и `python -B ../gpu0-trial-20261213/end-to-end/gmu-owner/verify.py`. После подготовки журналов и карты `python -B bundle.py` проверил 117 файлов.

В `work/tasks/a650-v0742` прошли `.\run42.ps1` для WDDM с сервисом DDR и доменом HAL, `python -B verify42.py` для кодировки команд qcpep. После подготовки журналов и карты `python -B bundle.py` проверил 116 файлов.

В `work/tasks/a650-v0741` команда `.\tests\check-apss.ps1` воспроизвела ранний выход в прежнем коде и прошла после правки. Прошли `.\run41.ps1` и `python -B verify41.py`. После подготовки журналов и карты `python -B bundle.py` проверил 114 файлов.

В `work/tasks/a650-v0740` тест `.\tests\check-apss.ps1` на старом коде воспроизвёл ошибку (baseline.log:9). После исправления прошли `.\run40.ps1` и `python -B verify40.py`. После подготовки журналов и карты `python -B bundle.py` проверил 112 файлов.

В `work/tasks/a650-v0739` прошли `python -B verify39.py` и `python -B verify-topology.py` для маршрута GFX3D, `.\run39.ps1` для APSS, модели и ARM64. После подготовки журналов и карты `python -B bundle.py` проверил 109 файлов.

В `work/tasks/a650-v0738` прошли `.\run38.ps1` (APSS, 84 отказа питания и ARM64), `python -B values38.py` и `python -B verify38.py` (арбитр и поля состояния qcpep). После подготовки журналов и карты `python -B bundle.py` проверил 108 файлов.

В `work/tasks/a650-v0737` прошли `.\run37.ps1` (APSS, отказы IRQ при отправке, ARM64), `python -B callers.py 107fd0 153378` и `python -B verify37.py` (список потоков qcpep). После подготовки журналов и карты `python -B bundle.py` проверил 108 файлов.

В `work/tasks/a650-v0736` проверены `python -B queue36.py`, `python -B verify36.py` для контекста потока qcpep и `.\run36.ps1` для APSS, тестов отказа IRQ и сборки ARM64. После подготовки verified.log, verified.map и отчёта команда `python -B bundle.py` сверила 108 файлов архива.

В work/tasks/a650-v0735 прошли `python -B callers.py 1079c0 107af0 107cc0 1081f0`, `python -B verify35.py`, `.\run35.ps1` (APSS, модель и ARM64). После сохранения журналов и карты `python -B bundle.py` проверил 108 файлов.

В work/tasks/a650-v0734 проверены `python -B find34.py`, `python -B tokens.py`, `python -B verify34.py`, `.\run34.ps1` (APSS, модель, ARM64). После сохранения журналов и карты `python -B bundle.py` проверил 109 файлов.

В work/tasks/a650-v0733 прошли `python -B callers.py 12e580`, `python -B flags.py`, `python -B verify33.py`, `.\run33.ps1` (APSS, модель, ARM64). После сохранения журналов и карты `python -B bundle.py` проверил 108 файлов.

В work/tasks/a650-v0732 проверены `python -B callers.py 1308a8`, `python -B verify32.py`, `.\run32.ps1` (проверки APSS, модель и пакет ARM64). После сохранения журналов и карты `python -B bundle.py` проверил 107 файлов.

В work/tasks/a650-v0731 прошли `python -B inspect31.py`, `python -B verify31.py`, `.\run31.ps1` (APSS, тесты модели, ARM64 RenderOnly). После сохранения логов и карты `python -B bundle.py` проверил 107 файлов.

В work/tasks/a650-v0730 прошли `.\tests\run-tests.ps1`, `.\build-offline.ps1 -RenderOnly`, `.\tests\check-apss.ps1`. После сохранения verified.log и verified.map команда `python -B bundle.py` проверила 101 файл. В work/tasks/a650-pep-ddr30 прошли `python -B trace.py 113f48-114040`, `python -B trace.py 114040-1142d0`, `python -B trace.py fe678-fe698` и `python -B verify.py` по архивному qcpep.

В `work/tasks/a650-v0729` прошли `.\tests\check-apss.ps1`, `.\tests\run-tests.ps1`, `.\build-offline.ps1 -RenderOnly` и после сохранения verified.log и verified.map — `python -B bundle.py` (102 файла). В `work/tasks/a650-pep-ddr29` проверены `python -B follow.py`, `python -B layout.py` и `python -B verify.py` по локальным копиям.

В `work/tasks/a650-v0728` после исправления прошли `.\tests\check-apss.ps1`, `.\tests\run-tests.ps1`, `.\build-offline.ps1 -RenderOnly` и повторная проверка WDDM. После сохранения журналов и карты `python -B bundle.py` сверила 103 файла. В `work/tasks/a650-pep-ddr28` проверены `python -B trace.py`, `python -B verify.py`, `python -B status.py`. Только ПК.

В `work/tasks/a650-v0727` прошли `python -B verify-pep.py` (в полном дереве), `.\tests\run-tests.ps1`, `.\build-offline.ps1 -RenderOnly` и после сохранения verified.log и verified.map — `python -B bundle.py` (98 файлов). В `work/tasks/a650-pep-ddr27` проверены `python -B verify.py` и `python -B audit.py c72d8 c7760` по локальным копиям.

В `work/tasks/a650-v0726` прошли `python -B verify-topology.py`, `.\tests\run-tests.ps1`, `.\build-offline.ps1 -RenderOnly` и после сохранения verified.log и verified.map — `python -B bundle.py` (96 файлов). PnP v5 и общий владелец DDR проверены на ПК.

В `work/tasks/a650-v0725` прошли `.\tests\run-tests.ps1`, `.\build-offline.ps1 -RenderOnly` и после сохранения verified.log и verified.map — `python -B bundle.py` (96 файлов). Проверка символов включает ElishInitMappedPlatform. Только ПК.

В `work/tasks/a650-v0724` проверены `python -B reference.py` (нужно полное дерево проекта), `python -B verify-topology.py`, `python -B providers.py`, `.\tests\check-apss.ps1`, `.\tests\run-tests.ps1`, `.\build-offline.ps1 -RenderOnly`. После сохранения журналов и карты в verified.log и verified.map команда `python -B bundle.py` сверила 96 файлов. Только ПК.

В work/tasks/a650-v0723 проверены команды версии 0.7.22 ниже. Для отдельной проверки APSS журнал получен через `.\tests\check-apss.ps1 *> apss-check/round3.log`. В общем прогоне проверить строки `native HFI ACK model`, `WDDM Add -> v3` и `offline-package arm64: PASS`. В карте проверить NativePrepareSqe, NativeRead, NativeWrite и StageSqe. Библиотека и SYS используют один интерфейс v3.

В work/tasks/a650-v0722 прошли `.\tests\check-apss.ps1`, `& { .\tests\run-tests.ps1; .\build-offline.ps1 -RenderOnly } *> round2.log` и проверки топологии, providers и bundle ниже. Использовать новые имена вывода при повторе. Сборка проверяет через llvm-nm символы render-only-arm64/out/ElishPlatformOwner.lib, отдельно сверяет карту минипорта. Критерии в verified.log включают PnP query v2, v2 owner и lower ARM64 library symbols. Для архива нужны APSS.md и apss-check/round3.log.

Из work/tasks/a650-v0721 проверены `& { .\tests\run-tests.ps1; .\build-offline.ps1 -RenderOnly } *> round2.log` и команды проверки топологии, providers и bundle ниже. При повторе выбрать новое имя лога. В карте SYS проверить ElishQueryRuntime и ElishReleaseRuntime. Обработчик a650_runtime_publisher.c компилируется отдельно в OBJ для нижнего драйвера. В журнале должны пройти PnP query v1 и publisher exclusive lease.

В work/tasks/a650-v0720 или a650-v0719 выполнить `python -B verify-topology.py`, `.\tests\run-tests.ps1`, `.\build-offline.ps1 -RenderOnly`. Для архива нужны verified.log обоих прогонов, verified.map из render-only-arm64/out/ElishA650Render.map и `python -B providers.py | Tee-Object providers.log`, topology.log от первой команды. Проверка архива через `python -B bundle.py`. Сохранённые журналы прогона не перезаписывать.

В work/tasks/nvtbb-d0-20261213 проверены `.\verify.ps1`, `python -B check_pe.py`, `.\swap.ps1 -Mode Check` и `wsl.exe --exec sh test-write.sh`. Check работает локально, проверяет синтаксис и два SHA256. Установка остановилась до записи при отказе NTFS из-за кэша Windows, см. INSTALL-RESULT.md. Нулевых флагов NTFS недостаточно для допуска записи. В work/tasks/nvtbb-preflight-20261213 команда `python -B settings.py` читает настройки из локальной копии без загрузки улья в реестр.

> Правка 2026-11-17 (Qwen): устранено противоречие /restart-device elishbat (§4); kd-харнес обновлён до kd-v3 (§0/§2/§3b); разведены базы e95616d9 (обычная) и e3a1ea06 (GPU/отладка) (§0/§3a). Основание: work/tasks/qwen-review-20261117/QWEN-SUBSYSTEMS-AUDIT.md §9.

Все команды здесь — из реально проверенных прогонов (RUNBOOK/CHECKPOINT). Копировать БУКВАЛЬНО.
Если нужной команды нет — сначала добавить её сюда (после проверки), потом использовать.
Исполнитель команд на устройстве/подпись/деплой — только основной агент. Субагентам (Hermes-скауты, elish-research, elish-runner) shell на планшет ЗАПРЕЩЁН.

> Актуальное состояние и допуск: сначала `work/tasks/NEXT.md` и `START.md`. Этот справочник команд не даёт разрешения на загрузку или запись. При конфликте со старым RUNBOOK действуют запреты §7 и свежий NEXT.

## 13 декабря — проверка Novatek recovery и GPU 0.7.18 на ПК

Из work/tasks/nvtbb-recovery-20261213 выполнить `.\verify.ps1` в PowerShell 7. Нужны сохранённый nvtbb.log от 13:04, clang, lld и WDK из work/dev/elishpcie-gpio20/winsdk. `python -B pack.py` упаковывает зафиксированную сборку out-20261213-131718 и round3.log. Не использовать для подтверждения последующих изменений.

Из work/tasks/a650-v0718 выполнить `.\tests\run-tests.ps1` и `.\build-offline.ps1 -RenderOnly`. Проверены также `python -B providers.py` для архивного дампа и `python -B bundle.py` для исходных verified.log и verified.map. Оба комплекта только для разработки.

## 13 декабря — тач и 0.7.17

Только по отдельному допуску на Android ELISH_SERIAL и раздел win. Из корня проекта команда `pwsh -NoProfile -File work/tasks/touch-20261213/collect.ps1` проверяет serial, elish и sda36, временно подключает NTFS ro,norecover и сверяет SHA-256 двух журналов. Убедиться в финальном UNMOUNTED. Для сохранённой копии от 13:04 на ПК использовать `pwsh -NoProfile -File work/tasks/touch-20261213/events.ps1`.

Из work/tasks/a650-v0717 на ПК команды сборки и проверки те же, что для 0.7.16. Компоновка проверяет функции платы и WDK GMU в MAP. bundle.py использует зафиксированные verified.log и verified.map. Не устанавливать.

## ElishA650Render 0.7.16, ПК, 13 декабря

Из work/tasks/a650-v0716 в PowerShell. Проверено с VS 2022, WDK 26100, clang и Python 3.11+. Для providers.py нужен оригинальный архивный дамп 0x101 в проекте. Для bundle.py нужны сохранённые round3.log и providers.log. Результат не подписан. Не устанавливать.

    .\tests\run-tests.ps1
    .\build-offline.ps1 -RenderOnly
    python -B providers.py
    python -B bundle.py

## ElishA650Render v0.7.8–v0.7.13, только ПК, 12 декабря

В PowerShell из work/tasks/a650-v0713 или из соответствующей папки предыдущей версии. Проверено с VS 2022, WDK 26100, clang и Python. Сборка не подписана и не устанавливается. Контрольный EXE читает текущую пару ресурсов одного дисплейного PCI-адаптера ПК. Целевой resources-arm64.exe на планшете не запускался.

Для 0.7.13 дополнительно выполнить `python -B power.py` и `python -B test_power.py` с Python 3.11+. В извлечённом комплекте первая команда требует `--snapshot`, так как исходные ETL и DSDT остаются в проекте.

    .\tests\run-tests.ps1
    .\build-offline.ps1 -RenderOnly
    .\tests\panel.ps1
    .\resource-check\build.ps1
    .\resource-check\resources-control.exe | Set-Content -Encoding ascii resource-check/control.log
    python -B resource-check/check.py

Исходная сборка, результаты и извлекаемый набор проверены в round3.log, panel.log, pair.log, bundle.log и extracted.log. Скрипт bundle.py упаковывает именно зафиксированные журналы. Не использовать их для подтверждения новых изменений.

## A650, проверка профилей PIL и таблицы ICB на ПК 12 декабря

Из корня проекта в Windows с Python, python-registry, pefile и WDK 26100. Используются только архивы и временные копии. Все три команды проверены. Сценарий read_only.py требует отдельного допуска к устройству и в эту проверку не входит.

    python -B work/tasks/a650-profile-1212/replay.py
    python -B work/tasks/a650-profile-1212/platform_check.py
    python -B work/tasks/a650-profile-1212/variant.py

## Два дампа 0x109 от 12 декабря, локальная проверка

Из корня ПК по сохранённым дампам и выводу отладчика.

    python -B work/tasks/a650-109-evening/compare.py

## A650, сравнение ETL и контрольного дампа на ПК

Из корня Windows x64 с pefile и Capstone. Сохранённые чтения KD относятся к старому 0x101.

    python -B work/tasks/a650-icb-match/verify.py
    python -B work/tasks/a650-icb-match/guard.py

## A650, сопоставление p2j и запуска GPU0 на ПК 2026-12-12

Windows x64, pefile, Capstone. Из корня для сохранённых ETL, L0 и снимков H.

    python -B work/tasks/a650-etw-engine/verify.py

## A650, проверка полей событий QCDX 12 декабря на ПК

Из корня на Windows x64 с pefile и Capstone. Проверяет хеши QCDX и ETL, повторно читает трассу и сверяет пары по потоку, адресу и длине.

    python -B work/tasks/a650-etw-code/verify.py

## A650, чтение сохранённого ETL с Code 43 на ПК 2026-12-12

Из корня проекта в PowerShell с доступом Get-WinEvent к ETL. Только офлайн. Скрипты подключения и захвата привязаны к завершённой попытке и не предназначены для повторного запуска.

    & .\work\tasks\a650-etw1212\read-etl.ps1 -Path work/tasks/a650-etw1212/gpu0.etl
    python -B work/tasks/a650-etw1212/raw.py work/tasks/a650-etw1212/gpu0.etl

## A650, проверка Code 43 до отката на ПК 2026-12-12

Из корня с локальным cfg.h Windows Kits 10.0.26100.0. Скрипт читает switch.log и дамп с проверкой SHA-256.

    python -B work/tasks/a650-poststart/check.py

## A650, модель питания GMU на ПК 2026-12-12

Из корня проекта с pefile и Capstone, без подключения планшета. PASS проверяет архивы и расчёт, состояние регистров на устройстве остаётся неизвестным.

    python -B work/tasks/a650-hfi-power/check_power.py

## A650, сравнение пауз R9 и FWT2A на ПК 2026-12-12

Из корня, только локальные снимки.

    python -B work/tasks/a650-hfi-idle/check_idle.py

## A650, сверка IRQ и публикаций HFI1R9 на ПК 2026-12-12

Из корня, только локальные архивы.

    python -B work/tasks/a650-hfi-irq/check_irq.py

## A650, сопоставление журнала GMU и очередей на ПК 2026-12-12

Из корня, чтение архивов без доступа к устройству.

    python -B work/tasks/a650-gmu-progress/check.py

## A650, тайм-аут HFI и очереди на ПК 2026-12-12

Из корня, только сохранённые файлы.

    python -B work/tasks/a650-hfi-timeout/check.py

## A650, проверка fence в архивах E1cu–E1cw на ПК 2026-12-12

Из корня, чтение локальных колец диагностики и QCDX.

    python -B work/tasks/a650-fence/check.py

## A650, проверка PMCL и Active/Idle на ПК 2026-12-12

Из корня, чтение локальных архивов, QCDX и заголовка WDK.

    python -B work/tasks/a650-active/check.py

## A650, проверка FState на ПК 2026-12-12

Из корня на ПК. Компиляция таблицы смещений WDK и чтение архивов.

    powershell -NoProfile -ExecutionPolicy Bypass -File work/tasks/a650-fstate/layout.ps1
    python -B work/tasks/a650-fstate/check.py

## A650, статическая проверка LTVR 2026-12-12

Из корня на ПК, только локальные копии.

    python -B work/tasks/a650-pep-id/inspect_pep.py
    python -B work/tasks/a650-pep-id/validate.py

## A650, архивные классы GPU0 и PEP0 на ПК 2026-12-12

Из корня, без устройства.

    python -B work/tasks/a650-provider/check.py
    python -B work/tasks/a650-provider/verify.py

## A650 v0.7.2–v0.7.7 на ПК 2026-12-12

Из каталога соответствующей версии work/tasks/a650-v072 … work/tasks/a650-v077 в PowerShell. Только тесты и неподписанная сборка.

    python ../../../tools/check-script.py tests/run-tests.ps1 build-offline.ps1
    powershell -NoProfile -ExecutionPolicy Bypass -File tests/run-tests.ps1
    powershell -NoProfile -ExecutionPolicy Bypass -File build-offline.ps1 -RenderOnly

## A650, повтор проверки FWT4B на ПК 2026-12-12

Из корня, PowerShell. Только локальный тест очереди.

    python -B tools/check-script.py work/tasks/a650-map/check.py
    python -B work/tasks/a650-map/check.py
    Push-Location work/tasks/a650-map
    clang -std=c11 -Wall -Werror -Ishim replay.c -o replay.exe
    if ($LASTEXITCODE -eq 0) { .\replay.exe }
    Pop-Location

## Локальная уборка vm-smoke 2026-12-13

Из корня в PowerShell. Plan проверен до переноса. Apply однократный, только для исходного набора. Restore возвращает диски QEMU и заново извлекает фрагменты из проверенного ISO по ranges.csv. Для старых режимов QEMU можно вернуть отдельный диск из архива в vm-smoke/qemu.

    ./archive/tasks-cleanup-20261213/cleanup.ps1 Plan
    ./archive/tasks-cleanup-20261213/cleanup.ps1 Apply
    ./archive/tasks-cleanup-20261213/cleanup.ps1 Verify
    ./archive/tasks-cleanup-20261213/cleanup.ps1 Restore

## Локальная уборка 2026-11-08 (без планшета)

Скрипт `docs/cleanup-20261108/elish_cleanup.py`: allowlist перемещений, SHA256 каждого файла, отказ при изменении входов и перезаписи. Read-only plan выполнен; тесты verify/corruption/rollback/collision на scratch-fixture прошли. Постоянное удаление не предусмотрено.

    python C:/elish-pc/docs/cleanup-20261108/elish_cleanup.py apply
    python C:/elish-pc/docs/cleanup-20261108/elish_cleanup.py verify
    python C:/elish-pc/docs/cleanup-20261108/elish_cleanup.py rollback

`apply` — однократный перенос по подготовленному плану, повтор запрещён. `verify` — сверка архива. `rollback` — возврат из manifest без перезаписи существующих путей; откат документов отдельно из `docs/cleanup-20261108/before/`.

## 0. Константы

    Планшет:      adb serial ELISH_SERIAL (рядом бывает BQ-5031G — ВСЕГДА -s ELISH_SERIAL)
    adb/fastboot: C:\Users\localuser\AppData\Local\Microsoft\WinGet\Packages\Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe\platform-tools\
    SSH-ключ:     C:\elish-pc\secrets\elish_ed25519
    SSH:          user@192.0.2.1 (MAC зафиксирован 02:00:00:00:00:00) — ВНИМАНИЕ: IP плавает .205/.206/.207 (2026-11-15 был .206); рабочий адрес — из tools/boot/wait-ssh.sh (`SSH_UP ip=`) или `arp -a | grep -i 88-52-eb`
    kd:           C:\elish-pc\tools\kd-v3 (старт kd-start.ps1, обёртка kdwrap.ps1 v3); рабочие файлы C:\kd (in.txt, out.log, break); tools/kd (v2) — история
    Базовый UEFI-образ (обычная загрузка §3a): data\xe\elish-gpu\next\img\Mu-elish-v8g-zf0-resi14-mem0-ur20-lpiS3-u1.img (sha1 e95616d9)
    База GPU/отладки (с 2026-11-12): Mu-elish-dcvs1-pep12c-soid3.img (sha1 e3a1ea06) — tools/boot/boot-pep12c.sh через debug-cycle.sh (§8); mem0/U1/PEP GPU0 отличаются от e95616d9, статусы и замеры между базами НЕ переносятся
    boot_b НЕ прошивать (решение 2026-11-06). Windows грузим ТОЛЬКО fastboot boot.

Переменные для Git Bash (ставить в начале сессии, один раз):

    export ADB="C:/Users/localuser/AppData/Local/Microsoft/WinGet/Packages/Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe/platform-tools/adb.exe"
    export FASTBOOT="C:/Users/localuser/AppData/Local/Microsoft/WinGet/Packages/Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe/platform-tools/fastboot.exe"
    export SSH="ssh -o HostKeyAlias=192.0.2.1 -i /c/elish-pc/secrets/elish_ed25519 user@192.0.2.1"

## 1. Где какая оболочка (главный источник прошлых ошибок)

1. Мой `terminal` = Git Bash. PowerShell-командлеты там НЕ работают.
2. ssh на планшет вызывать ТОЛЬКО из Bash. Из PowerShell ssh теряет вложенные кавычки
   (2026-11-07: bootsequence молча не выставлялся). Удалённая оболочка планшета = cmd.
3. Нативным программам Windows (git, adb, fastboot, python) пути давать в виде C:/... (прямые слэши),
   НЕ /c/... — MSYS-конверсия путей отключена; `git -C /c/...` падает.
4. Для WSL из Git Bash — только так (без кавычек-матрёшек):

    MSYS_NO_PATHCONV=1 wsl -d Ubuntu-24.04 -- bash /mnt/c/elish-pc/<скрипт>.sh

5. .ps1 для PowerShell 5.1 (на планшете) — файл в UTF-8 С BOM, иначе кириллица читается как ANSI.
6. Запуск .ps1 на планшете напрямую запрещён политикой. Длинные скрипты: scp в C:\elish\pkg и

    & ([scriptblock]::Create((Get-Content -Raw -Encoding UTF8 C:\elish\pkg\x.ps1)))

   Короткие — через tools\remote-ps.ps1 (сам делает EncodedCommand).
7. schtasks под $ErrorActionPreference=Stop падает из-за WARNING в stderr → вызывать через cmd /c "... 2>&1".
8. ВСЕ скрипты (hivexsh, adb-su, WSL, python) — ТОЛЬКО файлом через write_file, без inline однострочников:
   printf/echo в Git Bash съедают обратные слэши (октальные эскейпы \2, \E) и ломают кавычки
   (08.11: путь BCD `\Elements\23000003` превратился в мусор).

## 2. kd (kernel debug) — kd-v3 (постоянный harness; обновлено 2026-11-17)

Текущий харнес — tools/kd-v3 (kdwrap.ps1 v3); имена файлов и правила совместимы с v2. tools/kd (v2) — история, не использовать.
kd СТАРТУЕТ ТОЛЬКО через kdwrap v3 (PowerShell-Start-Process; из фонового Git Bash break-in не работает).
kdwrap держит kd живым: смерть kd = автоперезапуск (backoff 5 с; после 5 быстрых смертей подряд — 60 с).
Один экземпляр на KdDir (мьютекс Global\elish-kdwrap-v3-<KdDir>); чужой живой kd/обёртка — отказ старта (REFUSED).

    # Git Bash — статус одним взглядом (wrapper/kd/status.json/хвост лога):
    bash tools/kd-v3/kd-cmd.sh status     # work/ops/kd-status.sh — обёртка v2, история
    # Старт (окно скрыто; сам удалит in.txt и дождётся no_debuggee; REFUSED при живой обёртке):
    powershell -NoProfile -ExecutionPolicy Bypass -File C:\elish-pc\tools\kd-v3\kd-start.ps1
    # Стоп — ТОЛЬКО в состоянии no_debuggee (иначе файл игнорируется, защита от BSOD 0x109):
    echo x > /c/kd/stop

Состояние канала — C:\kd\status.json: State = starting | no_debuggee | running | break | target_fatal | exited | stopped.
Вывод сессии — C:\kd\out.log (авто-ротация в C:\kd\log\ при перезапуске, >256 КБ); принятые команды — C:\kd\requests\consumed\; удержанный опасный запрос — C:\kd\blocked-request.json (снять: work/ops/kd-cmd.sh unblock).
Команды — через work/ops/kd-cmd.sh 'cmd' [timeout] (фронтенд kd-v3 → kd-send.ps1; ждать rc=0 и state=...). Опасные команды (ed/eq/.reboot) — только kd-send.ps1 -Force [-AllowDanger] (§7 «Кольцевые пробы»).
Протокол подробно — заголовок tools/kd-v3/kdwrap.ps1.

Правила:
- Перед КАЖДОЙ отладочной загрузкой — чистый kdwrap (stop в no_debuggee, удалить in.txt, старт). Начальный break ловится только первым подключением после boot.
- Начальный break = ждать в C:\kd\out.log строку DebugService2 / "Kernel Debugger connection established" + "System Uptime".
  Потом: `kd-cmd.sh 'bc *; sxd ld; sxd ud; sxd iml'`, отдельно `kd-cmd.sh 'g'`
  (ошибка в любой команде строки отменяет остаток строки, включая g).
- Break-in из работающей системы: `echo x > /c/kd/break`, ЖДАТЬ "Break instruction exception" в out.log
  (нет за ~30 с — связь потеряна, не продолжать вслепую). После переподключения: `.reload`, заново sxd.
- После ЛЮБЫХ bp ВСЕГДА слать `g` — иначе планшет «висит» на DebugService2.
- Аппаратных `ba e4` одновременно максимум 2. Остальные — `bp` после события ld.
- kd НЕ читает MMIO (только RAM) и НЕСОВМЕСТИМ с глубоким сном (сон под kd = сброс платформы через ~2 с).
- НИКОГДА не убивать kd у живой ОТЛАДОЧНОЙ загрузки (2026-11-08: BSOD 0x109 + StartOverride=3 на qcgpio/QcTrEE).
  kdwrap сам не убьёт (stop игнорируется вне no_debuggee). «Закончить отладку» = перезагрузить планшет в обычный режим.
- Откат из kd: `kd-cmd.sh '.reboot'` (только её, без «;»). Это мгновенный сброс, реестр может не дойти до диска.
- Гигиена: taskkill //F //IM из Git Bash выдаёт невалидный аргумент — убийство через powershell Stop-Process (файлом, см. skill elish-kd-debug).

## 3. Загрузка Windows (два сценария)

### 3a. Обычная загрузка (без kd) — для замеров сна, зарядки, Wi-Fi
ВНИМАНИЕ: этот сценарий грузит e95616d9 (lpiS3-u1), НЕ текущую GPU-базу e3a1ea06 (pep12c, §0/§8) — сборки разные, результаты замеров между базами не переносятся. GPU-база без kd грузится через boot-pep12c.sh (default NODEBUG, без записи ESP; проверено B1 2026-11-15 при отключённом USB-контроллере).
Из Android:  `$ADB -s ELISH_SERIAL reboot bootloader` → дождаться `$FASTBOOT devices` →
`$FASTBOOT -s ELISH_SERIAL boot "C:/elish-pc/data/xe/elish-gpu/next/img/Mu-elish-v8g-zf0-resi14-mem0-ur20-lpiS3-u1.img"`
Из Windows: `$SSH 'shutdown /r /t 0'` → попадает в fastboot (shutdown /s и /r НЕ выключают: авто-включение от зарядки).
Ручной путь: кабель вынуть → долгий PWR 10–15 с → PWR+VOL- → Fastboot → кабель ПК → fastboot boot.
Старая APK «Загрузить Windows» использует слот B и несёт образ 3c130a93. Для временной загрузки `bdfsid` из Android подготовлена версия 2.0 с USB и ПК:

- Сверка образа и наличия Platform Tools без обращения к планшету: `powershell -NoProfile -File C:/elish-pc/work/tasks/towin-20261203/boot-windows.ps1 -CheckOnly`. Ожидается `UEFI_SHA256_OK`. Если SDK лежит вне стандартных путей, передать `-PlatformToolsPath` с каталогом, содержащим `fastboot.exe`.
- После допуска на установку: проверить Android (`sys.boot_completed=1`, `ro.product.device=elish`, `ro.serialno=ELISH_SERIAL`), затем `$ADB -s ELISH_SERIAL install -r "C:/elish-pc/work/tasks/towin-20261203/out/elish-towin-2.0.apk"`. Проверить `Success` и `versionCode=2` / `versionName=2.0` через `$ADB -s ELISH_SERIAL shell dumpsys package ru.elish.towin`. Открыть установленный APK можно через `$ADB -s ELISH_SERIAL shell am start -W -n ru.elish.towin/.MainActivity`.
- Отдельный диагностический APK без загрузки Windows: `pwsh -NoProfile -File C:/elish-pc/work/tasks/towin-diagnostic-20261204/install-diagnostic.ps1`. Скрипт сверяет SHA-256 подписанного APK 2.0, режим Android и `ELISH_SERIAL`, затем ставит `ru.elish.slotdiag`, проверяет версию и открывает экран диагностики. `-CheckOnly` сверяет только локальные файлы. При отказе ADB из ограниченной сессии использовать обычный терминал ПК.
- После допуска на перезагрузку подключи USB и запусти `powershell -NoProfile -File C:/elish-pc/work/tasks/towin-20261203/boot-windows.ps1` на ПК. При `WAITING_FOR_FASTBOOT=ELISH_SERIAL` нажми в APK «Перейти в Fastboot» и подтверди. При запросе предоставь права через штатный диалог Magisk. Ожидаются `FASTBOOT_READY=ELISH_SERIAL` и `BOOT_SENT=ELISH_SERIAL`; загрузку Windows подтверди на экране или по SSH. При таймауте сначала проверь экран и USB.

### 3b. Отладочная загрузка (под kd) — ручной порядок 2026-11-07 (актуальный цикл GPU-прогонов — §8: debug-cycle.sh + boot-pep12c.sh)

- Контролируемый разовый вход на `bdfsid` 04.12: `pwsh -NoProfile -File work/tasks/gpu-stabilize-followup-20261204/start-kd-boot.ps1 -Address <подтверждённый IP>`. Только после подтверждённой `no_debuggee` у отдельного `kd-session`, сверенного `S:\EFI\Microsoft\Boot\BCD`, свободного WPR и закрытия тестового Блокнота. Штатная команда выставляет единственное `bootsequence` существующей записи, сверяет исходный default, защищает резервную копию с SHA-256, снятым после перечисления записей, и отправляет обычный перезапуск. Для отмены **до потребления этой последовательности** при работающей Windows доступен тот же скрипт с `-ClearPending`.

1. Bash: `$SSH 'powershell -NoProfile -ExecutionPolicy Bypass -File C:\elish\pkg\seq-only.ps1'`
   (должно напечатать «bootsequence {69680f4d-…} ok»; запись одноразовая, расходуется каждой загрузкой).
2. Bash: `$SSH 'shutdown /r /t 0'`
3. По §2: `bash tools/kd-v3/kd-cmd.sh status` (убедиться что wrapper в no_debuggee), `echo x > /c/kd/stop`,
   дождаться смерти обёртки, затем `powershell -NoProfile -ExecutionPolicy Bypass -File C:\elish-pc\tools\kd-v3\kd-start.ps1` (in.txt удалит сам).
4. Дождаться fastboot, fastboot boot образа.
5. Ждать DebugService2 + System Uptime → in.txt `bc *; sxd ld; sxd ud; sxd iml`, отдельно `g`.
6. SSH появляется через ~60–90 с.

### 3c. Офлайн-правка BCD через root-adb — НЕ требует живой Windows (проверено 2026-11-10)

**Актуальный рецепт (2026-11-11, проверено 6 отладочными загрузками; скрипты в `tools/boot/`, см. README там):**
Windows `shutdown /r /t 0` → Android → (§2) перезапуск обёртки kd в no_debuggee (свежий kd = есть начальная остановка) →
1. `bash tools/boot/esp-preflight-ro.sh` (только чтение)
0. kd: в no_debuggee `echo x > /c/kd/stop` → дождаться смерти обёртки → `powershell -File C:\elish-pc\tools\kd-v3\kd-start.ps1` (НЕ kd-restart.ps1 — устарел, -KdExe). Точки bu в qcdx ставить только в .text (PAGE 0x25e000+ теряются молча).
2. `bash tools/boot/esp-stage.sh` → печатает `LIVE=`/`FIX=` и DIFF (норма — 7 участков ~36 КиБ: FSInfo, 2×FAT, каталог, кластеры BCD); образы в `work/runs/esp/`
3. **по допуску**: `bash tools/boot/esp-write.sh work/runs/esp/<FIX> <sha256 live>` → `ESP_WRITE_VERIFIED`; откат: `esp-write.sh <LIVE> <sha256 fixed>`
4. `bash tools/boot/initial-stop.sh <preset.kd>` (в фоне) → `bash tools/boot/boot-plain-3a.sh` (fastboot boot) → `bash tools/boot/wait-ssh.sh`
   **Обновление 2026-11-12:** `initial-stop.sh` и любые фоновые скрипты отправки пресета дают rc=1 на всех строках; рабочий способ — `boot-plain-3a.sh`, дождаться `nt!DebugService2` в C:\kd\out.log, затем ОДНИМ обычным (не фоновым) вызовом Bash: `.echo probe` и цикл `kd-send.ps1 -Command "$line" -Force -KdDir C:/kd -TimeoutSeconds 60 </dev/null` по строкам пресета, затем `-Continue`. Лимит kd — 32 точки останова (с динамическими и `bp /1`). Подробно — `docs/GPU-BRINGUP-2026-11-12.md` §3.
Перенос проверен офлайн 2026-11-11: esp-fix-local на снимке 1750 дал образ, отличный от прежнего только 4 байтами времени записи BCD в каталоге FAT.
Чекер: строки с намеренным WSL-путём помечать `# check-script: wsl-path`.

Историческая версия 2026-11-10 (пути scratch, не использовать как есть):

Когда bootsequence съеден, а Windows без kd падает на входе в сессию (ловушка «некуда записать»):
планшет в Android, Magisk root через `su`, ESP = `/dev/block/by-name/esp` (sda35), раздел 1 GiB.

Скрипты (scratch, проверены в работе 2026-11-10):
1. `esp-readonly-recon.sh` — `adb shell su -c 'dd if=/dev/block/by-name/esp of=/data/local/tmp/esp-ro.img'` + pull → `esp-live-<дата>.img` (read-only, безопасно).
2. WSL: `mcopy -i esp-live.img ::/EFI/Microsoft/Boot/bcd BCD.live`; правка hivex (`fix-bootseq.py`: bootmgr Objects/{9dea862c}/Elements/24000002 = {69680f4d…}, тип REG_MULTI_SZ); `mcopy -o` обратно в КОПИЮ образа → `esp-fixed-<дата>.img`.
   Чтение BCD только hivex — `bcdedit /store` НЕ работает с device-BCD. Проверка элементов: `inspect-bcd.py`.
3. `esp-deploy-fixed.sh` — `adb push` образа + `su -c 'dd of=/dev/block/by-name/esp'`, верификация: монтирование esp ro в Android, cat BCD, cmp с исправленной копией.
4. Грузить по §3b п.4–6 (без п.1–2 — bootsequence уже в BCD).

Свойства: весь ESP кроме 256 КБ BCD байт-в-байт прежний; откат = тот же пайплайн с `esp-live-<дата>.img`.
Хеши приёма 2026-11-10: esp-live c63d1067…, esp-fixed d0cc9ade…, BCD.live 5598e835…, BCD.fixed 4fef6e57….
После загрузки kd-сессией bootsequence расходуется — повторять §3c при необходимости.
ВАЖНО: запись раздела = write-операция, только с допуска пользователя; дамп/проверка — read-only.

## 4. SSH / работа внутри Windows планшета

- GPU 04.12, захват провайдеров QCDX на текущем `p2j`: `pwsh -NoProfile -File work/tasks/gpu-stabilize-followup-20261204/run-provider-trace.ps1 -Address <подтверждённый IP>`. Сверяет хост, драйверы и `GRAPHICS\EnableSystemCache=1`, затем записывает собственные короткие сессии WPR `GPU` и QCDX `-ets`. Ожидаются `TRACE_START`, `TRACE_STOP_REQUEST` и два `LOCAL_OK` с SHA-256. Сценарий сохраняет ETL, закрывает свои сессии и не перезапускает Windows.
- Проверка режима отладчика в уже работающей Windows: `powershell -NoProfile -File tools/remote-ps.ps1 -ScriptPath work/tasks/gpu-stabilize-followup-20261204/read-debug-state.ps1 -Address <подтверждённый IP>`. Читает `SystemKernelDebuggerInformation` и время загрузки, ожидаются `KERNEL_DEBUGGER_ENABLED` и `KERNEL_DEBUGGER_NOT_PRESENT`. BCD не читается и не меняется, подключение отладчика не инициируется.
- Для воспроизведения известного падения в пользовательском сеансе добавить `-Scenario Nfsu` к `run-provider-trace.ps1`. Запускается один установленный `Speed.exe` после сверки точного SHA-256, исполняемые файлы и профиль игры скрипт не заменяет. Сохраняет отдельные `nfsu-qcdx.etl` и `nfsu-gpu.etl`.
- В уже подтверждённой отладочной загрузке `-Scenario Nfsu -KdRun` выделяет отдельные пути `kd-nfsu-*` для того же воспроизведения. Одноразовый наблюдатель CP генерируется `pwsh -File work/tasks/gpu-stabilize-followup-20261204/build-cp-observer.ps1 -Module <имя из lm>` и ожидает `PE_FINGERPRINT_AND_OBSERVER_ENVELOPE_OK` после офлайн-сверки. Перед передачей `observe-cp.kd` и `observe-reset.kd` сверить загруженный p2j, свежий break, пустые слоты 16/17. ACK установки — маркер `ELISH-P2J-CP-ARMED` и строка `bl16`. Оба обработчика читают RAM и продолжают выполнение, невостребованные точки очистить отдельно под подтверждённой остановкой. См. `work/tasks/gpu-stabilize-followup-20261204/arm64/CP-OBSERVATION-P2J.md`.
- GPU Swarm 04.12, отдельный допуск на A/B `GRAPHICS\EnableSystemCache`: `pwsh -NoProfile -File work/tasks/gpu-swarm-20261204/system-cache-live-20261204/run.ps1 -Step <шаг> -Address <подтверждённый IP>`. `Init` создаёт выделенную папку на планшете, `Refresh` обновляет в ней диагностические скрипты. `Read` возвращает `STATE=`. `A`/`B`/`R` сохраняют ETL с пробой фокуса и 60 с покоя, `SettingsA`/`SettingsB`/`SettingsR` сохраняют снимок открывшейся страницы Параметров. `Apply` использует `A-state.json`, проверяет хеш p2j и ту же загрузку, сохраняет снимок отката и меняет один DWORD `1 → 0`. Ожидается `REGISTRY_APPLY_OK`. `Restore` использует `B-state.json` и снимок отката для `0 → 1`, ожидается `REGISTRY_RESTORE_OK`. Перезапуск отдельной командой `reboot-bdfsid.ps1`. Без операций с `boot_b`.
- NFSU, read-only preflight на подтверждённом адресе Windows: `powershell -NoProfile -File tools/remote-ps.ps1 -ScriptPath work/tasks/nfsu-gpu-20261125/preflight.ps1 -Address 192.0.2.1`; проверяет хост/ARM64/Adreno/QCDX и полный SHA-256 p2j, ожидается `NFSU_PREFLIGHT_OK`. Без записи на планшет.
- NFSU, отдельный допуск на копирование: `bash work/tasks/nfsu-gpu-20261125/copy-original.sh` копирует исходную папку из Downloads в `C:\Games` на известный Windows SSH-хост, не перезаписывая существующую папку. Проверяет оба SHA-256 образов, ожидается `COPY_OK FILES=8`. Ничего не устанавливает и не запускает из комплекта.
- Windows, обзор места на `C:` по запросу: `powershell -NoProfile -File tools/remote-ps.ps1 -ScriptPath work/tasks/nfsu-gpu-20261125/storage-readonly.ps1 -Address 192.0.2.1`. Только чтение размеров, без перехода по junction/symlink и без удаления.
- Windows, артефакты интерфейса: read-only `powershell -NoProfile -File tools/remote-ps.ps1 -ScriptPath work/tasks/nfsu-gpu-20261125/display-events.ps1 -Address 192.0.2.1`. Проверяет состояние адаптера и последние два часа событий Display/DxgKrnl/WER; не снимает изображение панели.
- Windows, тормоза оболочки: read-only `powershell -NoProfile -File tools/remote-ps.ps1 -ScriptPath work/tasks/nfsu-gpu-20261125/shell-lag-events.ps1 -Address 192.0.2.1`. Выбирает 1000/1001/1002 Explorer/DWM/Shell/LiveKernel за два часа и сообщает, были ли доступны operational-каналы; ничего не включает.
- Windows, пользовательский эпизод 25.11 20:11 +04: `powershell -NoProfile -File tools/remote-ps.ps1 -ScriptPath work/tasks/nfsu-gpu-20261125/lag-2011.ps1 -Address 192.0.2.1`. Журналы вокруг указанной минуты и короткая текущая выборка CPU/диска, без изменений системы.
- Windows, по просьбе проверить Проводник интерактивно: `bash work/tasks/nfsu-gpu-20261125/run-explorer-ab.sh`. Открывает `C:\Windows` и «Этот компьютер», измеряет время до окна с нужным заголовком и ответом на `WM_NULL`. Не вводит команды в окна, не закрывает их, не запускает установщик, удаляет только свою временную задачу/файлы.
- Windows, подготовка трассы задержек оболочки: `powershell -NoProfile -File tools/remote-ps.ps1 -ScriptPath work/tasks/explorer-lag-20261125/trace-preflight.ps1 -Address 192.0.2.1`. Только список процессов и `wpr -status/-profiles`, без старта записи.
- Windows, прямая проверка задержки фокуса: `bash work/tasks/explorer-lag-20261125/run-focus-probe.sh`. Одноразовая задача в существующем сеансе: при простое ввода от 10 с активирует только видимый Notepad и окно `C:\Windows`, мерит ответ, при отказе останавливается и старается вернуть прежний фокус. Системный резервный способ — только пара Alt down/up для разрешения активации; без кликов/текста.
- Windows, согласованная диагностика задержки: `bash work/tasks/explorer-lag-20261125/run-focus-trace.sh` проверяет, что WPR свободен, запускает свои CPU/DesktopComposition на 55 секунд в памяти, сохраняет свой ETL, копирует локально и сверяет SHA-256. Не отменяет чужую запись, не меняет драйвер и не перезагружает.
- Windows, согласованный обратимый A/B: `bash work/tasks/explorer-lag-20261125/run-animation-ab.sh [--drive-focus]`. WPR CPU/DesktopComposition; у `user` сначала читает SPI client-area animation, затем 22 с baseline / 22 с off, восстанавливает исходное в `finally`, сверяет readback. `--drive-focus` дополнительно вызывает проверенный фокус-пробник в начале каждой фазы (только при простое ввода). Без записи в профиль; если исходно выключено — не включает. Драйвер, TDR, Defender и прозрачность не меняются.
- Проверка/откат только для A/B с доказанным исходным `BASELINE=True`: `powershell -NoProfile -File tools/remote-ps.ps1 -ScriptPath work/tasks/explorer-lag-20261125/confirm-animation-restore.ps1 -Address 192.0.2.1`. В интерактивном сеансе читает SPI и при необходимости возвращает `True` без записи в профиль, ожидается `ANIMATION_RESTORE_OK ... AFTER=True`.
- `powershell -NoProfile -File tools/remote-ps.ps1 -ScriptPath work/tasks/explorer-lag-20261125/display-mode-readonly.ps1 -Address 192.0.2.1` — только CIM-инвентарь текущего режима и опубликованных частот; отсутствие списка не даёт права принудительно выставлять режим.
- Профильный обход по запросу исправления: `bash work/tasks/explorer-lag-20261125/run-transparency-workaround.sh Apply`. Меняет только `user` → `Themes\Personalize\EnableTransparency` (DWORD 1→0), сохраняет точный исходник в `C:\Games\elish-transparency-rollback-20261125.json`, сверяет readback и уведомляет оболочку. `…/run-transparency-workaround.sh Rollback` возвращает DWORD 1 из проверенного журнала. Без перезагрузки и правок драйвера/TDR/Defender.
- Сверка релизной конфигурации `p2j`: `powershell -NoProfile -File tools/remote-ps.ps1 -ScriptPath work/tasks/explorer-lag-20261125/p2j-baseline-readonly.ps1 -Address 192.0.2.1`. Только чтение узких DWORD и SHA-256 работающего QCDX; отсутствующие значения не дописывает.
- Проверка безопасной границы перед возможным контрольным рестартом: `powershell -NoProfile -File tools/remote-ps.ps1 -ScriptPath work/tasks/explorer-lag-20261125/restart-preflight.ps1 -Address 192.0.2.1`. Только uptime, процессы, состояние установки/WPR. Живой Блокнот или мастер требуют подтвердить сохранение/закрытие; не выполнять reboot автоматически.
- После допуска на работу с планшетом, до и после контрольного рестарта NFSU: `powershell -NoProfile -File tools/remote-ps.ps1 -ScriptPath work/tasks/gpu-nfsu-plan-20261125/phase1-readback.ps1 -Address 192.0.2.1`. Только чтение: время загрузки, SHA-256 p2j и резерва, ключевые значения фазы 1, `elishbat Guard=0`, `QCDX Start=3`. Ожидается `GPU_PHASE1_READBACK_OK`. Новую загрузку определять сравнением `LAST_BOOT`, а не по одному маркеру.
- Перезапуск временной Windows через подключённый ПК после явного допуска и сохранения работы: `pwsh -NoProfile -File C:/elish-pc/work/tasks/gpu-nfsu-plan-20261125/reboot-bdfsid.ps1`. Для локальной сверки добавь `-CheckOnly`. При смене IP укажи `-Address 192.0.2.1` или `.207`. Сценарий ждёт целевой Android или Fastboot, отправляет проверенный `bdfsid` один раз и ждёт до 240 с свежую запись загрузки Windows по SSH. Ожидается `WINDOWS_RESTART_VERIFIED`. После неё проверь рабочий стол и QCDX.
- NFSU, проверка BSOD после возврата в Windows: `powershell -NoProfile -File tools/remote-ps.ps1 -ScriptPath work/tasks/gpu-nfsu-plan-20261125/bugcheck-readonly.ps1 -Address 192.0.2.1`. Трёхдневный срез System с кодом и параметрами, состояние CrashControl и метаданные дампов, без чтения содержимого дампов и без изменений Windows. Ожидается `BUGCHECK_READBACK_OK`; маркер подтверждает завершение сбора, исход смотреть в событиях.
- Для сравнения прогонов APK и ADB 03.12: `powershell -NoProfile -File tools/remote-ps.ps1 -ScriptPath work/tasks/towin-20261203/boot-events-readonly.ps1 -Address 192.0.2.1` после подтверждения SSH. Читает время загрузки, события System после 15:55 +04:00 и последние пары запуска/выключения независимо от времени. Сверять по `RecordId` и событиям коррекции часов. Никаких настроек Windows не меняет.
- `bash work/tasks/explorer-lag-20261125/run-tdr-candidate-check.sh` — только явный `Check`, без записи в реестр; проверяет хеш p2j и текущие `TdrDelay`, `TdrDdiDelay`, `TdrLevel`. Не запускать этот param-скрипт напрямую через `remote-ps.ps1`: тот добавляет пролог раньше блока `param`.
- Windows, по отдельной просьбе пользователя о скриншоте: `powershell -NoProfile -File tools/remote-ps.ps1 -ScriptPath work/tasks/nfsu-gpu-20261125/screenshot-tablet.ps1 -Address 192.0.2.1`; одноразовая задача в активном сеансе `user`, без ввода, захват primary screen в `PNG_BASE64`, потом удаление только своей задачи и временного файла.
- Только по отдельному запросу на уборку: `powershell -NoProfile -File tools/remote-ps.ps1 -ScriptPath work/tasks/nfsu-gpu-20261125/clean-fo2-install-media.ps1 -Address 192.0.2.1`. После вычисления SHA-256 сохранённой локальной пары GOG удаляет только два совпавших файла установщика в `C:\Games\FO2-warp-20261125`, проверяет неизменность `FlatOut2.exe`; ожидается `CLEANUP_OK FILES=2`.
- NFSU после допуска на установку: `bash work/tasks/nfsu-gpu-20261125/stage-install.sh` переносит локально подготовленные `*-install.iso` и проверенный Widescreen ZIP в отдельную папку. Затем `powershell -NoProfile -File tools/remote-ps.ps1 -ScriptPath work/tasks/nfsu-gpu-20261125/open-install.ps1 -Address 192.0.2.1` проверяет все три SHA-256, монтирует только эти два ISO read-only и отправляет оригинальный Setup в интерактивный сеанс. `SETUP_DISPATCHED` не означает завершённую установку; сверить состояние. Без запуска отдельного драйвера защиты, заменённого EXE, правок QCDX или загрузки.
- NFSU, проверка хода интерактивной установки без ввода: `powershell -NoProfile -File tools/remote-ps.ps1 -ScriptPath work/tasks/nfsu-gpu-20261125/install-status.ps1 -Address 192.0.2.1`.
- NFSU, проверка сообщённого незапуска: `powershell -NoProfile -File tools/remote-ps.ps1 -ScriptPath work/tasks/nfsu-gpu-20261125/diagnose-launch.ps1 -Address 192.0.2.1`. Read-only: ожидаемые папки и путь из ключа EA, версия/хеш `speed.exe`, узкие события приложения и драйвера. Не читает ключ лицензии, не запускает игру/драйвер.
- NFSU, сведения по падениям 25.11 после 21:04: `powershell -NoProfile -File tools/remote-ps.ps1 -ScriptPath work/tasks/nfsu-gpu-20261125/launch-fault-details.ps1 -Address 192.0.2.1`. Только модуль/код/смещение из события 1000, статус SCM SecDrv и хеши EXE.
- NFSU после разрешения менять игровые файлы: `powershell -NoProfile -File tools/remote-ps.ps1 -ScriptPath work/tasks/nfsu-gpu-20261125/restore-disc-exe.ps1 -Address 192.0.2.1`. При точном совпадении двух полных SHA-256 атомарно возвращает только оригинальный `F:\SPEED.EXE` с резервом нестокового файла `.bin` в каталоге установки ISO; ничего не запускает, патч/видеофикс не меняет.
- NFSU, отмена нашего отката EXE по просьбе владельца: тем же `remote-ps.ps1` запустить `work/tasks/nfsu-gpu-20261125/restore-user-exe.ps1`; сверяет оба SHA-256, атомарно возвращает сохранённый пользовательский EXE, оставляет отдельный резерв оригинала и не запускает игру.
- NFSU Widescreen: тем же `remote-ps.ps1` запустить `work/tasks/nfsu-gpu-20261125/install-widescreen.ps1`; проверяет SHA-256 ZIP, устанавливает только пять разрешённых файлов, при существующем конфликте останавливается до записи, в игру не входит.
- NFSU Extra Options и Visual Reputation: `bash work/tasks/nfsu-gpu-20261125/stage-asi-addons.sh`, затем `remote-ps.ps1` с `work/tasks/nfsu-gpu-20261125/install-asi-addons.ps1`. Проверка SHA-256 обоих архивов и уже установленного Widescreen ASI Loader; ставит три файла в `scripts`, старый загрузчик Extra Options не подменяет новый, игру не запускает.

    $SSH 'whoami'                                        # проверка связи (cmd!)
    $SSH 'powershell -NoProfile -Command "..."'          # короткое — так
    # длинное — файлом:
    scp -o HostKeyAlias=192.0.2.1 -i /c/elish-pc/secrets/elish_ed25519 ./x.ps1 user@192.0.2.1:/elish/pkg/
    $SSH 'powershell -NoProfile -Command "& ([scriptblock]::Create((Get-Content -Raw -Encoding UTF8 C:\elish\pkg\x.ps1)))"'

- PowerShell на планшете только через EncodedCommand или scriptblock — кавычки в cmd ломаются.
- Замена загруженного .sys: rename + grant на папку (иначе «отказано»)
- DriverStore (не System32\drivers): rename может пройти, а Copy-Item нового .sys — «отказано в доступе»; grant выдавать ДО copy безусловно: takeown /f <dir> /a + icacls <dir> /grant '*S-1-5-32-544:(OI)(CI)F' (без /r и /T). Проверено 2026-11-08 (qcdxkm8250.sys). — готовые сценарии в work\dev\pack1\.
- НИКОГДА не делать `pnputil /restart-device` для драйверов зарядки (elishbat) и GPU-питания — зависание.
  Смену ключей зарядки применять ПОЛНОЙ перезагрузкой.
- После загрузки старого/чужого образа: `startoverride-fix.ps1`, проверить QCDX Start=4, armed.
- После ЛЮБОГО сброса/BSOD: проверить `HKLM\SYSTEM\CurrentControlSet\Services\elishbat Guard`;
  если 1 → Guard=0 + Flush ключа, затем ПОЛНАЯ перезагрузка. `pnputil /restart-device ROOT\ELISHBAT\0000` НЕ делать — запрещён выше (зависание).
- После правки реестра на планшете — Flush ключа, после загрузки — перечитать ДО прогона
  (.reboot из kd — мгновенный сброс, реестр может не дойти до диска).

## 5. Сборка и подпись (WSL Ubuntu-24.04)

Сборка своего драйвера:
    MSYS_NO_PATHCONV=1 wsl -d Ubuntu-24.04 -- bash -lc 'OUT=~/x bash ~/share/src/<drv>/build.sh'

UEFI-образ (только агент elish-runner по рецепту build_pepoff.sh; дерево ~/Mu-Silicium):
    MSYS_NO_PATHCONV=1 wsl -d Ubuntu-24.04 -- bash -lc 'source ~/venv/bin/activate; export CLANGPDB_AARCH64_PREFIX=aarch64-linux-gnu-; cd ~/Mu-Silicium && python3 build_uefi.py -d elish'

Подпись драйвера (osslsigncode в WSL, рецепты work\dev\signed\signNN.sh; готовый файл НЕ перезаписывать — переименовать старый):
После подписи ОБЯЗАТЕЛЬНО: sha1 + проверка Authenticode Valid, запись в work\dev\signed\SIGNED.md.

Проверка хеша (Git Bash): `sha1sum <файл> | cut -c1-8`

## 6. Локальные проверки и работа со скаутами

Текущие профили скаутов и условия вызова описаны в CLAUDE.md. Формат задания и передачи работы — docs/TASK-WORKFLOW.md.

### 6b. Проверка скрипта перед запуском (2026-11-10, проверено)

    python C:/elish-pc/tools/check-script.py <файл.ps1|.sh|.py> [...]

Ничего не запускает и не меняет. Код 0 = можно запускать; 1 = есть ошибки (список выводится).
Ловит: синтаксис .ps1 (Parser::ParseFile) / .sh (bash -n) / .py; не-ASCII в .ps1 без BOM; пути `/tmp/`, `/mnt/c/`
и MSYS-пути `/c/...` в строках с adb/fastboot/kd/python/git. Строки-комментарии пропускает.
Проверено на заведомо сломанных и исправных .ps1/.sh, на tools/gpu-state.ps1 (OK).

### 6a. Проверенная локальная RO-сверка BCD/evidence (2026-11-08)

    python C:/elish-pc/work/tasks/audit-bcd-ro-20261108/verify-final.py

Проверено: exit=0; читает локальные evidence и coordinator-verification.json, сверяет неизменность хешей BCD, GUID, политики, ntbtlog и заголовки hive; ничего не исправляет, устройство не использует. Это не заменяет штатный BCD enum. Прямой локальный `bcdedit /store <локальная-BCD> /enum all /v` для BCD и BCD.before-bootseq получил «Отказано в доступе»; повышение/исправление в этом аудите не выполнялись. Отчёт: work/tasks/audit-bcd-ro-20261108/RESULT.md.

### 6b. Локальная подготовка BCD (допуск пользователя 2026-11-08)

    powershell.exe -NoProfile -ExecutionPolicy Bypass -File C:/elish-pc/work/tasks/bcd-local-fix-20261108/launch.ps1 -ValidateOnly
    powershell.exe -NoProfile -ExecutionPolicy Bypass -File C:/elish-pc/work/tasks/bcd-local-fix-20261108/launch.ps1

Парсер PowerShell проверен, exit=0. Второй вызов требует UAC и запускает prepare.ps1: только копия BCD.before-bootseq -> work/tasks/bcd-local-fix-20261108/BCD.fixed; штатные /store /enum, /store /bootsequence GUID, повторный enum; контроль хешей исходников. Повышенный прогон выполнен: exit=0, prepare-result.json success=true. Координаторская проверка `uv run --with python-registry --python 3.13 C:/elish-pc/work/tasks/bcd-local-fix-20261108/verify.py` exit=0: REG_MULTI_SZ, GUID, точный diff. В полном diff два значения: BootSequence и служебное Description/KeyName; среди Objects только BootSequence. Независимая приёмка deleg_e950b19b PASS; повторный verify.py exit=0. Локальный артефакт принят, это не проверка загрузки и не допуск к устройству. Перезапись готовой копии запрещена; устройства/ESP/SYSTEM не используются.

### 6c. Свежий read-back ESP — только чтение (допуск пользователя)

    python C:/elish-pc/work/tasks/esp-readback-20261108/readback.py probe

Файл проверен синтаксически write_file; фиксирован serial ELISH_SERIAL, get-state должен вернуть device. exec-out su получает локальный probe.sh через stdin (скрипт на планшет не пишется): id/date/getprop/proc mounts/ls/blockdev/command -v. Без mount/remount/fsck/записи/перезагрузки. Первый exec-out su со stdin завис (timeout, не использовать); shell -T su с явным exit: exit=0, uid=0, elish, ESP не смонтирована, sda35 1073741824 байт. Исправленный probe.sh через shell -T su, без записи на устройство.

    python C:/elish-pc/work/tasks/esp-readback-20261108/snapshot.py

Синтаксис проверен. Перед чтением проверяет root/elish/PARTNAME=esp/размер/отсутствие major:minor раздела в mountinfo. Локальный образ создаётся эксклюзивно, exec-out su -c cat читает sda35 бинарно без stdin; SHA256 всего раздела до/после должен совпасть с локальным образом. Все записи — только на ПК. Фактический snapshot выполнен: exit=0, 1073741824 байт, SHA256 858780c1e479629e4872d482d1e4e68f8704b77805ff33d9c00dc66f6bfe59bb совпал на устройстве до/после и в образе.

    uv run --with pyfatfs --with python-registry --with 'setuptools<81' --python 3.13 C:/elish-pc/work/tasks/esp-readback-20261108/extract_verify.py

Локальное извлечение/проверка выполнены exit=0; PyFatFS read_only=True. Фактический путь из list_image.py: /efi/microsoft/boot/bcd (учесть регистр API); резерв ESP-BCD совпадает с прежней BCD ef029b6e…e460. Извлечены также BCD.pre-bootseq/LOG/LOG1/LOG2. PyFatFS сообщает dirty FAT (нечистое отключение); проверка/исправление FAT не выполнялись. Подробности RESULT.md, snapshot.json, bcd-verification.json в esp-readback-20261108. extract_verify.py создаёт файлы эксклюзивно: повторный запуск без нового выходного каталога запрещён.

### 6d. Локальная RO-проверка FAT образа (не планшета)

    python C:/elish-pc/work/tasks/esp-fat-check-20261108/check-fat.py

Python синтаксически проверен; launcher сначала sh -n, затем sh check-fat.sh в WSL Ubuntu-24.04. Использует только fsck.fat -n -v (никогда -a/-y/-w), по обычному локальному файлу образа, SHA256 до/после должен совпасть с ожидаемым 858780c1…59bb. stdout/stderr сохраняются локально. Инструмент не устанавливает пакеты, не монтирует, не обращается к устройству. Реальный результат: первый вызов exit=20 (нет fsck.fat). get-checker.sh (sh -n проверен) скачал apt download dosfstools и распаковал dpkg-deb -x только в локальный tools/, без установки/repair. Повтор check-fat.py: exit=1, dirty bit и boot backup offset65 01/00; Leaving filesystem unchanged, полный хеш до/после совпадает. raw-check.py exit=0: FAT копии идентичны, primary FSInfo free_count совпал с полным пересчётом FAT; backup FSInfo hints устарели, см. raw-fat-verification.json. Результат НЕ считать чистым fsck PASS.

### 6e. Локальная репетиция BCD и отката на копии ESP

    python C:/elish-pc/work/tasks/esp-rehearsal-20261108/rehearse.py

Python syntax проверен write_file. Исходный образ открывается только rb; запись только в эксклюзивную ESP.disposable.img. Разбирает FAT32/LFN и цепочку BCD, сверяет байты с ESP-BCD; пишет fixed в копию, проверяет все изменённые байты только внутри BCD, затем возвращает весь image hash к исходному. Отдельная имитация частичной записи 12345 байт с откатом. FAT/каталоги/логи не меняет. Без adb/WSL/mount/boot, это НЕ проверка replay загрузчика и НЕ live deploy. Реальный запуск exit=0: 1004 изменённых байта строго внутри BCD; фиксированный BCD hash совпал. Откат полной и частичной (12345 байт) записи вернул SHA256 всего образа к исходному 858780c1…59bb; исходник не изменён. ESP.disposable.img сохранена восстановленной, повторный запуск блокируется. См. esp-rehearsal-20261108/RESULT.md и rehearsal.json. Live deployment/log replay не проверены.

### 6f. Локальный Windows-open тест BCD со старыми logs

    powershell.exe -NoProfile -ExecutionPolicy Bypass -File C:/elish-pc/work/tasks/bcd-log-test-20261108/launch.ps1 -ValidateOnly
    powershell.exe -NoProfile -ExecutionPolicy Bypass -File C:/elish-pc/work/tasks/bcd-log-test-20261108/launch.ps1

ValidateOnly реально exit=0, проверяет parser обоих PS1. После UAC test.ps1 создаёт только новые локальные old-logs/no-logs директории с копией fixed, в первой добавляет резервные ESP .LOG/.LOG1/.LOG2; запускает явный bcdedit /store <copy> /enum all /v. Не изменяет host system BCD, исходники, устройство; сохраняет before/after hashes и проверяет неизменность inputs. Windows-open не равен UEFI boot/recovery. Реальный elevated запуск exit0, old-logs/no-logs enum оба exit0. Независимый uv run --with python-registry --python 3.13 C:/elish-pc/work/tasks/bcd-log-test-20261108/verify.py exit0: все registry values сохранились, checksum корректен. Хеши копий/LOG изменились из-за Windows-open, seq стал1831; исходники неизменны. Тестовые копии НЕ использовать для deploy вместо fixed. Повторять после частичного запуска нельзя без нового каталога.

### 6g. Live BCD — допуск пользователя получен, без reboot

    python C:/elish-pc/work/tasks/bcd-device-deploy-20261108/common.py

common.py реально exit0; fresh before.img совпал по before/host/after full SHA256 с прежним. Батарея100 Full. Toybox dd поддерживает notrunc,fsync; verify_map.py (uv pyfatfs,setuptools<81) exit0: повторно разобранная fresh FAT-chain1395..1402 совпала,32768bytes,offset7933952,seek1937 по4096. Пользователь явно разрешил установку только BCD, но НЕ boot, SYSTEM/StartOverride/FAT repair вне scope.

    python C:/elish-pc/work/tasks/bcd-device-deploy-20261108/stage_test.py

stage_test.py syntaxOK: staging /data/local/tmp/elish-bcd-deploy-20261108 эксклюзивный mkdir, push только fixed/original/test.img/write-bcd.sh; Android sh -n writer. На отдельном 8MiB regular test.img выполняет ТОТ ЖЕ dd bs4096 seek1937 count8 conv=notrunc,fsync, сравнивает размер и полный hash при установке/откате, ESP full hash после должен оставаться исходным. stage_test.py реально exit0: Android regular-file roundtrip+size/hash, sh -n, ESP unchanged проверены. Независимый review/RESULT.md Final PASS принят координатором по offset/size/hash/guards; уточнение к §5 reviewer: локальная rehearsal ESP была1GiB, Android selftest8MiB — не смешивать. Review превысил бюджет80с/8calls (220с/12); скрипты не изменял. Остаточные powerloss/concurrency риски не устранены, bootability не доказана.

    python C:/elish-pc/work/tasks/bcd-device-deploy-20261108/deploy.py install-reviewed-bcd-no-reboot

deploy.py syntaxOK; однократный install только32KiB BCD после свежего OLD hash и identity, remote writer hash==local; attempt.json до запуска, timeout/error STOP без повтора. Writer explicit dd4096 seek1937 count8 notrunc,fsync; при проверяемой ошибке bounded original rollback. После успеха host снимает full after.img, требует NEW SHA256=8ec57392…68ad, побайтно сверяет весь раздел с BEFORE+fixed; installed-BCD hash==FIXED. Без reboot/mount/изменений FAT/logs/SYSTEM. РЕАЛЬНЫЙ РЕЗУЛЬТАТ: attempt1 host exit1, exec-out/su rc0 EMPTY; DEPLOY_OK отсутствовал. RO inspection доказал ESP исходный, writer остановился до dd на payload hash guard: Android alias hash -> alias -t затенил функцию. ОРИГИНАЛЬНУЮ КОМАНДУ НЕ ПОВТОРЯТЬ, attempt.json/remote marker сохранены. prepare_v2.py реально exit0: функция переименована file_sha256, новая версия проверена ЦЕЛИКОМ на Android regular8MiB fixture с подменой только цели/expected fixture hashes; точный результат+откат проверены, ESP hash после исходный. Пользователь затем разрешил продолжить («го» после предложения установки/проверки загрузки). Новая попытка v2 отдельным драйвером, предыдущие маркеры сохранены:

    python C:/elish-pc/work/tasks/bcd-device-deploy-20261108/deploy_v2.py install-v2-bcd-no-reboot

Driver syntax/lint OK; строгий diff writer только переименование helper/marker, v2-selftest hash, новый live OLD hash/identity, remote writer hash, attempt-v2.json exclusive. Запуск через испытанный shell -T su с явным child RC+completion marker; full after-v2.img hash+побайтовый diff, разрешено1004 changed bytes только внутри BCD. Сам driver НЕ перезагружает. Реально deploy_v2.py exit0: full after-v2.img SHA256=8ec5739217605e6a29024623265ee4eb3605f26e47fc31b24a908e85cb4468ad; ровно1004 изменённых байта только BCD, installed-v2-BCD=FIXED, install-v2-status.json success. BCD УСТАНОВЛЕНА, до этого boot не было.

### 6h. Контролируемая первая загрузка после BCD
Пользователь разрешил продолжить к загрузке («продолжай»). inspect-kd.ps1 выполнен: старый kd18280/wrapper22952, лог только no_debuggee/Waiting to reconnect. boot.py проверяет живой Android/serial/ESP=NEW, неизменность утверждённого UEFI SHA1 prefix e95616d9, success install. prepare-kd.ps1 останавливает старый kd ТОЛЬКО при подтверждённом Android и отсутствии connection/uptime в старом логе, архивирует out/in/break, запускает штатный kdwrap скрытым Start-Process и ждёт fresh no_debuggee. Затем ровно одна временная загрузка, БЕЗ flash/смены slot:

    python C:/elish-pc/work/tasks/bcd-boot-test-20261108/boot.py boot-once-with-kd

Python lint/syntax OK. Если ошибка — STOP, не повторять. Fastboot success не доказывает Windows boot. Ждать свежий KD initial break/uptime, после подтверждения по §2 commands+отдельно g; не убивать kd у живой загрузки.

RO driver capture after confirmed desktop: `python C:/elish-pc/work/tasks/bcd-boot-test-20261108/diagnose_drivers.py`. One-shot break flag; wait NEW break response only; `vertarget; lm m nvt*; lm m qcw*; lm m qcgpio*; lm m qctr*; lm m qcpep*; !devnode 0 1; !reg help; .echo DRIVER_RO_CAPTURE_DONE`; explicit marker then separate g, keep kd alive. No registry/memory/file-on-target edits. Python syntax/lint OK.

### 6i. Восстановление привязок Enum (тач `nvtbb`, Wi-Fi `qcwlan`) — ПРОВЕРЕНО 2026-11-08

Симптом: узлы `ROOT\NVTBB\0000` и `PCI\VEN_17CB&DEV_1101&SUBSYS_010817CB&REV_01\4&354dc085&0&0000` есть/полые, драйвер не грузится. Лечение (все файлы — в `work/tasks/wifi-touch-restore-20261108/`):

    cp SYSTEM.fresh SYSTEM.fix4            # свежий куст, снятый с раздела
    python3 fix-enum.py <bak-SYSTEM> SYSTEM.fix4 --apply   # привязки из бэкапа, ConfigFlags НЕ переносить
    python3 fix-cfg.py SYSTEM.fix4 --apply                 # ConfigFlags 1->0 (снять CONFIGFLAG_DISABLED)
    bash push-fix4.sh                      # rw-монтирование, бэкап pre-fix4 + .LOG*, подмена, rm LOG1/LOG2, read-back
    python boot-plain.py                   # fastboot boot, sha1 UEFI e95616d9

Обязательно:
1. `ConfigFlags` в `Enum\<узел>` — биты: `0x1` = `CONFIGFLAG_DISABLED`. Копирование значений узла из старого бэкапа целиком переносит «выключено» → устройство появится в дереве с правильным именем, но с `CM_PROB_DISABLED` (код 22) и не заработает. Ставить `0`.
2. При подмене куста удалять `SYSTEM.LOG1`/`SYSTEM.LOG2`, иначе Windows реплеит логи на новый файл.
3. RW-монтирование `sda36` с первого раза даёт ro («Could not mount read-write»): нужен `fsck.ntfs -d /dev/block/sda36` (empties the journal), затем mount.ntfs -o rw.
4. Проверка результата — `elishdiag.txt` из автозагрузки (`pull-diag.sh`): узлы должны быть с `Service`/`Driver` и без `CM_PROB_*`.

### 6j. Новая диагностика звука без старых аудионаработок

    python C:/elish-pc/work/tasks/audio-clean-room/collect.py validate
    python C:/elish-pc/work/tasks/audio-clean-room/collect.py collect
    python C:/elish-pc/work/tasks/audio-clean-room/collect.py validate --details
    python C:/elish-pc/work/tasks/audio-clean-room/collect.py collect --details

Details: первоначальный probe-details.ps1 завершался timeout; стадия не установлена, SHA256/Authenticode/PnP properties НЕ получены. Текущий --details использует probe-minimal.ps1: только выбранные скалярные Enum/Class/Services поля и установленный INF двух audio узлов, без старых локальных исходников. Parser PARSE_OK, collect реально exit0, details.json: ELSH3541 отключён ConfigFlags1, elishwav/oem20.inf Provider REDACTED; QCOM251D qcsubsys/oem17.inf Qualcomm1.0.2140.0 ConfigFlags0. Никаких устройств не включали. Не доказано, что AMSS children2510 code28 относятся к отсутствию звука; UART2518 не считать audio без доказательств.

validate реально выполнен exit0/PARSE_OK штатным PowerShell Parser; Python syntax OK. Первый полный CIM probe по admin получил Permission denied; по user — timeout120с, без evidence (причина не установлена). Текущий collect использует probe-fast.ps1 (Get-PnpDevice/Get-Service/MMDevices, без CIM), stdin DEVNULL; реально exit0, live.json: REDACTED\\user, build26100 UBR4349, 281 present PnP nodes, один endpoint; Audiosrv/AudioEndpointBuilder/MMCSS Status4 (Running). Только RO, без старых аудиопатчей, установки/перезапуска устройств и записи реестра. Адрес192.0.2.1 найден по текущему ARP MAC02:00:00:00:00:00; рабочий SSH user (admin отвергнут), strict known host/HostKeyAlias. Отказ при существующем live.json; evidence только локально. Это не проверка работоспособности звука.

## 6k. Бесплатные LLM-эндпоинты для разработки (проверено 2026-11-10, реальными запросами)

[redacted]
а OVH и Kilo отвергают ЛЮБОЙ непустой токен — только запрос без заголовка):

    Скрипт:  C:\elish-pc\tools\llm-proxy\llm_keyless_proxy.py   (проверка: python C:/elish-pc/tools/check-script.py <файл>)
[redacted]
             127.0.0.1:8793 -> api.kilo.ai                            (Kilo free, без ключа)
    Автозапуск: ярлык в Startup (создан install_startup.ps1; schtasks /create — Access denied без прав, НЕ использовать)
    Занятый порт = штатный выход, двойной запуск безопасен.

Hermes (конфиг правится только `hermes config set`, прямое edit config.yaml заблокировано guard'ом):
именованные кастомные провайдеры — ключ `providers.<имя>.api` (НЕ base_url!), модель — алиас `custom:<имя>/<модель>`.

    hermes config set providers.kilo.api "http://127.0.0.1:8793/api/gateway"
    hermes config set providers.kilo.transport chat_completions
    hermes config set model.aliases.kilo "custom:kilo/nvidia/nemotron-3-ultra-550b-a55b:free"

Проверено живьём (по одному запросу, `hermes chat -m kilo ... -Q` → ответ `KILO_OK`):
    kilo — РАБОТАЕТ (Kilo gateway, ~200 req/hr, без ключа; роутер также выдаёт stealth-модели).
    ovh  — через Hermes НЕ ГОДИТСЯ: анонимный лимит ~2 RPM, а Hermes делает 3 POST на один
           ход (turn + служебные вызовы) → стабильный 429. Провайдер `providers.ovh` выключен
[redacted]
[redacted]
             -H 'Content-Type: application/json' -d '{"model":"gpt-oss-120b","messages":[{"role":"user","content":"say ok"}],"max_tokens":300}'

Статус ключевых провайдеров (по awesome-free-llm-apis, 2026-11): Gemini 1M ctx / Groq 1000 RPD /
Mistral 256K / Z AI GLM-4.7-Flash (free навсегда) — ждут выпуска API-ключей пользователем;
ключи писать в .env (hermes config env-path), НЕ в config.yaml.

## 7. ЗАПРЕЩЕНО всегда

1. fastboot flash / любая запись в разделы без явного разрешения пользователя. Только fastboot boot.
2. Отключать кабель ПК при подключённом kd (BSOD 0x101).
3. Убивать kd у отладочной загрузки (BSOD 0x109 → StartOverride=3 → чинить из OrangeFox).
4. Мерить сон/DRIPS под kd. Менять CsEnabled/PlatformAoAcOverride. Читать 0xB490000.
5. Сканировать MMIO-пины TLMM подряд (!dd по пинам → BSOD 0x124; чужой MMIO — только pool/образ).
6. Ставить EnableProcessorManagement=1 (BSOD 0x7E qcpep+0xF3B18). Запрещён pep-params-restore.ps1.
7. Скан памяти чужим кодом — только по allowlist с gate (образец elishgpu).
8. Две правки в одну загрузку (отступление — «общий пакет» — только с выключателями в реестре на каждую функцию).

## 7. Кольцевые пробы GPU через kd (2026-11-13, проверено)
- Записи в RAM цели из kd (`ed`/`eq`) отвергаются обёрткой без `-AllowDanger`: `kd-send.ps1 -Command '...ed @$t9+158 703d8003...' -Force -AllowDanger -KdDir C:/kd`. Всегда проверять эхо `>>> .echo [..]; ed` в `C:/kd/out.log` и читать записанное обратно.
- `.reboot` из kd работает только при state=break/target_fatal (`kd-cmd.sh status`); при running — `ssh ... 'shutdown /r /t 0'`.
- helper'ы: `work/tasks/gpu-ring-probe-20261111/tools/kickloop*.py` (точка `bu qcdxkm8250+0x1a910 ".echo [KICK]; r x0"` без g в `preset-e1bf.kd`), оркестратор `tools/run-experiment.sh <helper.py> <args>` (возврат в Android, debug-cycle, stray break→Continue, fw.ps1, helper + один gpu-arm; в деле не опробован). Не убивать все python.exe; kill по PID (`tools/lsproc.ps1`).
- Перед `debug-cycle.sh` поставить WinGet platform-tools ПЕРВЫМ в PATH и перезапустить adb-сервер (`adb kill-server; adb start-server`): в PATH бывает adb v39 из Intel Platform Flash Tool, он перебивает сервер v41 из WinGet, и `esp-stage.sh` падает на гейте «STOP: not in Android» (до записи ESP). Пример: `export PATH="/c/Users/localuser/AppData/Local/Microsoft/WinGet/Packages/Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe/platform-tools:$PATH"` (проверено 2026-11-14).
- UEFI с mem0 (2026-11-15, не проверен на планшете): тот же цикл, вторым аргументом `C:/elish-pc/tools/boot/boot-pep12c-mem0.sh` (образ work/dev/mem0-pep12c/out/…-mem0.img, гейт sha1 3b33fb4a; = e3a1ea06 + mem0). Откат — `boot-pep12c.sh`. Отчёт work/dev/mem0-pep12c/REPORT.md.

## 8. GPU/дисплей: запуск тестов и наблюдение (проверено 2026-11-14, p1i…p1k)
- Перед `debug-cycle.sh` — WinGet platform-tools первым в PATH + `adb kill-server; adb start-server` (см. выше). Цикл: `bash tools/boot/debug-cycle.sh <preset.kd> C:/elish-pc/tools/boot/boot-pep12c.sh` (фон, 4–8 мин, пишет ESP по хеш-гейту); stray break (`qci2c8250`/`Wdf01000`) — `kd-send.ps1 -Continue -Force -KdDir C:/kd -ClearBlock`; fw gate `C:\Users\user\fw.ps1` (SOID 0x164, DM0H True); установка драйвера `apply-pXX.ps1` (ожидает текущим предыдущий хеш); ОДИН `gpu-arm.ps1`.
- Тесты на планшете — задачей планировщика (не из SSH-сессии): `work/tasks/gpu-ring-probe-20261111/tools/{d3dtask,runexe,dispcfgtask,itask}.ps1` (копировать в C:\elish\gpu). `itask.ps1 -Script "<файл.ps1 аргументы>"` — интерактивная сессия со скрытым окном (modeflip/shot/keyshot/maxshot/scrollshot/selgpu); `d3dtask.ps1 -Runs N -PauseSec S -Mode M` — мой D3D-тест (`work/tasks/gpu-d3d-test-20261114/d3dtest.ps1`, Mode 1=карта пикселей, 2=Flush+Sleep, 4=EVICT-TEST); `runexe.ps1` — Codex `d3d11-draw-arm64.exe` (8×4096, лог d3d11-draw.log); `run-present.ps1` + `d3d11-present-arm64.exe` — RGB Present; `dispcfgtask.ps1` — QueryDisplayConfig.
- kd: пресеты только при загрузке (`preset-e1c{a,d,g,h,i}.kd`), non-stopping точки `…; g`; на работающем GPU НЕ делать break-in/установку точек дольше нескольких секунд (TDR → «посттдровое» состояние → только `.reboot`); вне KICK-контекста читать только RAM, MMIO GMU/MDSS не читать; опасные bp-команды (qcdx не загружен) — под `.catch { }`; правки dxgkrnl-структур фильтровать по признаку qcdx. Разбор: `tools/parse_kickl.py <out.log>` (KICKL), `data/xe/elish-gpu/tools/qcdx-ring-decode.py <ring.bin> <low32 базы>`.
- В Bash-инструменте двойные обратные слэши в тексте команды схлопываются: скрипты с путями — через Write-файл или `chr(92)`; .ps1 с кириллицей — с BOM.

- Реестр qcdx (DxKMD, 2026-11-15, E1cw подтвердил путь): `bash work/tasks/nokd-20261115/dxkmd-reg.sh <tag> <Sub> <Name> [<N>|-Remove]` после `CYCLE_READY_FOR_ARM` и ДО `arm-once.sh` (снимок реестра при StartDevice). Путь — `HKLM\SOFTWARE\QCOM\Drivers\DxKMD\GRAPHICS\<секция>`, Sub пишется через `/` (например, `GRAPHICS/A6x`). Без значения — только чтение. Скрипт на планшете — `dxkmd-reg.ps1` (BOM). Лог: work/runs/<tag>-reg-<Name>*.txt.
- Установка p1n под kd (E1cv, 2026-11-15, синтаксис проверен, на планшете не опробован): `debug-cycle.sh preset-e1cv.kd boot-pep12c.sh` → после `CYCLE_READY_FOR_ARM` `bash work/tasks/nokd-20261115/e1cv-apply.sh` (scp signed p1n C5F37785 в C:\elish\gpu, apply-p1n.ps1 через -File; гейт: текущий = p1m A6F4CBF7, бэкап C:\elish\gpu\backup\p1n-*) → `arm-once.sh e1cv`. Откат: `work/dev/p1n/rollback-p1n.ps1` тем же способом (гейт: текущий = p1n, ставит C:\elish\gpu\qcdxkm8250-s4a-p1m.sys).
- Реестр A6x\SleepMode (E1cu, 2026-11-15, опробован: драйвер значение НЕ применяет, [H+0x1080] ниббл остался 3): после `CYCLE_READY_FOR_ARM` и ДО `arm-once.sh` — `bash work/tasks/nokd-20261115/e1cu-reg.sh` (только чтение) → `bash work/tasks/nokd-20261115/e1cu-reg.sh -Write` (HKLM\SOFTWARE\QCOM\Drivers\DxKMD\A6x\SleepMode=0 DWORD, Flush, перечитать) → `bash work/tasks/gpu-ring-probe-20261111/tools/arm-once.sh e1cu`. Откат: `e1cu-reg.sh -Remove` (удаляет только значение, пустой ключ A6x). Скрипт на планшете — `sleepmode-reg.ps1` (BOM, sha1 ea306960). Логи: work/runs/e1cu-reg*.txt.
- Прогон-наблюдение E1cy (2026-11-15; скрипты проверены на синтаксис, на планшете НЕ опробованы): после `CYCLE_READY_FOR_ARM` — `bash work/tasks/nokd-20261115/e1cy-prearm.sh` (удаляет `GRAPHICS\A6x\Preemption`, читает повторно, снимает diag-display) → `bash work/tasks/gpu-ring-probe-20261111/tools/arm-once.sh e1cy` → `bash work/tasks/nokd-20261115/e1cy-load.sh 120 12 25 > work/runs/e1cy-load.log 2>&1` в фоне (простой 120 с, затем D3D-тест каждые 25 с; выходит, когда kd остановился).
- Съём на остановленной цели (после `[SMMU-FLT-STOP]`; 2026-11-15, на планшете НЕ опробован): `bash work/tasks/nokd-20261115/e1cy-stop.sh e1cy` — шлёт строки `e1cy-stop.kdc` по одной с `KD_ALLOW_DANGER=1` (нужен для `.writemem`), `g` не шлёт; лог `work/runs/e1cy-stop.log`, файлы колец копируются в `work/runs/`.
- Разбор на ПК (только чтение файлов; проверено 2026-11-15): `python work/tasks/nokd-20261115/gpuring.py <кольцо.bin> [--dump] [--far <адрес>]` — батчи кольца GPU: fence, корень, IB (образец: `python work/tasks/nokd-20261115/gpuring.py --text work/runs/e1bx-kd.log 5890 5945 --dump`); `python work/tasks/nokd-20261115/ptwalk.py cand <FAR36> [TTBR]`, `... step <таблица> <VA> <уровень>`, `... dec <запись> [уровень]` — индексы и готовые команды `!pfn` и `!dq` для обхода таблиц GPU (сверено с обходом E1be).
- Проверка пресета до загрузки (проверено 2026-11-15): `powershell -NoProfile -ExecutionPolicy Bypass -File C:/elish-pc/work/tasks/nokd-20261115/validate-preset.ps1 -Preset <файл.kd>` → `TOTAL commands=N not_ok=0` (синтаксис обёртки); `bash work/tasks/nokd-20261115/e1cy-engine-test.sh` → `RESULT ok` (тела точек в настоящем cdb из пакета WinDbg на тестовом процессе ПК, планшет не нужен). Приём годится для любых точек с вложенными `.if` и `.catch`: вместо регистра цели подставить псевдорегистр с поддельной структурой в памяти от `.dvalloc`.

### 8.x (2026-11-14) Зависшая kd-обёртка после ручного сброса планшета
Если планшет сброшен кнопкой (kd-send `.reboot` не прошёл), обёртка остаётся в `state=running`, `/c/kd/stop` игнорирует, debug-cycle падает на `STOP: kd-start` (`REFUSED: wrapper alive`).
Только убедившись, что планшет в Android (`adb -s ELISH_SERIAL get-state` = device, т.е. отладочной загрузки нет): завершить обёртку и kd ПО PID из `kd-cmd.sh status`
(`powershell -Command "Stop-Process -Id <wrapperPid>,<kdPid> -Force"`), проверить `WRAPPER_DEAD`, затем повторить debug-cycle. Не трогать прочие powershell/python.

- E1dc (2026-11-16, p1r без изменений, воспроизведение артефакта текста): `bash work/tasks/nokd-20261115/e1dc-check.sh` после CYCLE_READY_FOR_ARM (только чтение: SYS_SHA1 p1r 4D24049F…, QCDX_START=4; копирует startshot2.ps1 в C:\elish\gpu) -> `arm-once.sh e1dc` -> `bash work/tasks/nokd-20261115/e1dc-shots.sh <n> <period_s> <phase>` (startshot2.ps1 через itask: Esc, Win, снимок, Esc; кадры work/runs/e1dc-shots/) -> `python work/tasks/nokd-20261115/startcmp.py <t0.png> <кадры…>` (вырезки «Пуска» 2560x1600; 0 = как t0; сводка <кадр>-crops.png). Синтаксис проверен check-script.py; на планшете не опробовано.

- E1dd (2026-11-16, p1s): после CYCLE_READY_FOR_ARM `E1DD_P1S_SHA1=ef1a0c54a52ece4acc9a70734de267450cb08822 bash work/tasks/nokd-20261115/e1dd-apply.sh` (кладёт подписанные p1s и p1r в C:\elish\gpu, apply-p1s.ps1: гейт текущий p1r 4D24049F, Start=4) -> `arm-once.sh e1dd` -> `e1dd-shots.sh` (как e1dc-shots, кадры work/runs/e1dd-shots/). Откат: rollback-p1s.ps1 тем же способом (ставит p1r). Синтаксис проверен check-script.py.

- E1df (2026-11-16, p1v): `E1DF_P1V_SHA1=3e7e81009acac3734811ad84c747d5efa4e4060e bash work/tasks/nokd-20261115/e1df-apply.sh` после CYCLE_READY_FOR_ARM (гейт текущий ∈ {p1s, p1r}; кладёт p1v и p1r) -> `arm-once.sh e1df` -> `e1df-shots.sh`. Пресет preset-e1df.kd: bu12 без остановки. Откат rollback-p1v.ps1 (ставит p1r). Синтаксис проверен.

- OD1 «один дисплей» (2026-11-16, p1v без изменений; синтаксис проверен check-script.py, пресет validate not_ok=0; на планшете НЕ опробовано): `debug-cycle.sh preset-od1.kd boot-pep12c.sh` → после CYCLE_READY_FOR_ARM `bash work/tasks/onedisplay-20261116/od1-reg.sh read` (ворота: REG_RC=0, Start=4, в DriverStore только p1v 3E7E8100, значения ещё нет) → `OD1_GO=1 bash work/tasks/onedisplay-20261116/od1-reg.sh apply` (DxKMD\DISPLAY\DisableExternal=4, успех только по обратному чтению 0x4) → `arm-once.sh od1` → `od1-obs.sh t1` (QueryDisplayConfig через dispcfgtask, без снимков экрана) → до T0+8 мин (сторож) `od1-disarm.sh` (gpu-arm.ps1 -Disarm, снимает armed) → `od1-end.sh` (break, кольца, стек) → `.reboot`. Тела точек: `od1-engine-test.sh` → RESULT ok. Откат: `OD1_GO=1 od1-reg.sh rollback`. План: work/tasks/onedisplay-20261116/RUN-OD1.md.
- OD2 (2026-11-17, подготовлен, НЕ опробован): как OD1, но пресет preset-od2.kd (= e1df), вместо read/apply — `od1-reg.sh verify`; при флаге armed после загрузки сначала `od1-disarm.sh`; конец — `od2-end.sh` (без !stacks, + командное кольцо GPU по H). План: work/tasks/onedisplay-20261116/RUN-OD2.md.
- W1 (2026-11-17, p1w = p1v + p1t; синтаксис проверен check-script.py, пресет validate 32/0; на планшете НЕ опробован): `debug-cycle.sh preset-w1.kd boot-pep12c.sh` (первая загрузка холостая из-за armed) → `od1-obs.sh t0` + `od1-reg.sh verify` → `bash work/tasks/onedisplay-20261116/w1-apply.sh` (подписанные p1w 3E4720DB + p1v для отката; apply-p1w.ps1: гейт текущий p1v 3E7E8100, Start=4) → `w1-arm.sh` (enable-only gpu-arm-od3.ps1; гейты sha1 скрипта и [RING-DONE]=0) → до T0+8 `od1-disarm.sh` → `w1-end.sh` → `.reboot`. Откат: rollback-p1w.ps1 (ставит p1v). План: work/tasks/onedisplay-20261116/RUN-W1.md.

## FWT3: съём текущей подтверждённой SMMU-остановки (18.11)
Проверка: capture-fwt3 -Event SMMU -ValidateOnly ожидает VALIDATED SMMU. Живая сессия должна быть break; capture проверяет PC=qcdx+3bac, ACK и размеры трёх колец. После CAPTURE_OK снять bp12 и отдельно продолжить. Не перезапускать KD.

    powershell -NoProfile -ExecutionPolicy Bypass -File C:/elish-pc/work/tasks/gmu-fwt1-20261117/capture-fwt3.ps1 -Event SMMU -Tag fwt3d-20261118
    powershell -NoProfile -ExecutionPolicy Bypass -File C:/elish-pc/tools/kd-v3/kd-send.ps1 -Command "bc 12" -TimeoutSeconds 10
    powershell -NoProfile -ExecutionPolicy Bypass -File C:/elish-pc/tools/kd-v3/kd-send.ps1 -Continue -TimeoutSeconds 10

FWT3d recovery: по SSH выполнить tools/remote-ps.ps1 -ScriptPath work/tasks/gmu-fwt1-20261117/recover-fwt3d.ps1 -Address 192.0.2.1. Только после проверки SHA FWT3: состояние GPU и штатный cancel, без остановки работающего драйвера и без reboot. Ожидается CANCEL Start=4, FLUSH ok, RECOVERY_GATE_OK.

FWT3d чёрный экран после g: end-fwt3d.ps1 через tools/remote-ps.ps1 -Address 192.0.2.1. Проверяет Start=4/отсутствие StartOverride, flush ключа и тома, затем штатный shutdown /r /t 5. Ожидается SHUTDOWN_SCHEDULED; подтвердить Android ADB serial ELISH_SERIAL, sys.boot_completed=1. Файл FWT3 при этом остаётся на диске.

FWT3d аварийный выход после повторного deadlock и SSH timeout: сохранены журналы/владельцы блокировок, ранее Cancel подтвердил Start4+flush. kd-send.ps1 -Command .reboot -Force -AllowDanger -TimeoutSeconds 10 — мгновенный аварийный сброс, не штатное завершение. Затем подтвердить Android по ADB serial ELISH_SERIAL. Новых записей разделов нет.

FWT3e rollback service boot: bash tools/boot/boot-pep12c.sh (ELISH_SERIAL, e3a1ea06, временный fastboot boot). Найти SSH: bash work/tasks/gmu-fwt1-20261117/find-ssh-fwt3e.sh. Читать tools/remote-ps.ps1 -ScriptPath work/tasks/gmu-fwt1-20261117/service-state-fwt3e.ps1 -Address <проверенный IP>. Ожидается SERVICE_GATE_OK, QCDX Stopped, Start4, override/armed false, SHA FWT3 61797B94 Valid; Guard фиксировать отдельно.

FWT3e откат после SERVICE_GATE_OK: bash work/tasks/gmu-fwt1-20261117/rollback-fwt3e.sh. Копирует проверенный подписанный p1x и неизменный switch-control в C:\elish\pkg, remote-ps выполняет rollback-fwt3e.ps1: проверка quiescent, SHA/Authenticode источника, SHA256 switch, штатный атомарный Rollback с резервом FWT3, readback p1x, Guard проверка/при необходимости сброс по §4, flush, shutdown /r /t5. Ожидается SWITCH_OK Rollback 1E2BEA09 Valid START4 FLUSHok, ROLLBACK_VERIFIED_START4_FLUSH_OK, SHUTDOWN_SCHEDULED. Подтвердить Android ELISH_SERIAL boot_completed=1.

## FWT4 diagnostic pair 18.11
Офлайн: python work/tasks/gmu-fwt1-20261117/build_fwt4_journal.py; python .../logger-review/verify_pair.py; python .../logger-review/verify_stub.py. Ожидается PASS, unsigned control3c19554d... journal25a46062... . Независимый ACCEPT: logger-review/REPORT.md. Подпись принятой пары: WSL Ubuntu-24.04 bash /mnt/c/elish-pc/work/tasks/gmu-fwt1-20261117/sign-fwt4.sh (строгие входныеSHA256, не перезаписывать outputs). Затем проверить PE signature-only diff и Authenticode на планшете перед установкой.

FWT4 live: plan work/tasks/gmu-fwt1-20261117/RUN-FWT4.md. Bash remote-fwt4.sh control|journal stage|arm|cancel|end|rollback; runners strict sourceSHA/Authenticode/quiescent gates, rollback source p1x1E2BEA09. Start observer before debug boot: powershell -NoProfile -ExecutionPolicy Bypass -File .../run-fwt4-observe.ps1 -Tag fwt4a-20261118 (Fresh NoGo prep candidate, then unchanged observer); preset validation28/0, helper23+integration7 PASS. wait-android-fwt4.ps1 requires ELISH_SERIAL boot_completed1 before temporary boot-pep12c.sh. Save first capture, cancel/flush, clean end; rollback in separate service boot only while QCDX stopped. No ESP raw writes, no flash.

FWT4 initial recovery: only prep first_stop_not_confirmed/initial_symbol_missing, fresh wrapperStarted, accepted0, sameBoot, current connected/break, fresh connection+DebugService2 lines, no continue and no unresolved request. recover-fwt4-initial.ps1 -Tag fwt4a-20261118 sends only forced nonce if connected; requires ACK+real break, applies original28 preset lines WITHOUT Force, verifies bl, records truthful ready_no_go report, then existing observer. Does not restart live KD. check-script PASS.

FWT4 переход A→B без лишней служебной загрузки: после A cancel/flush/end, Android и service boot e3a1ea06, выполнить tools/remote-ps.ps1 -ScriptPath .../restore-control-for-journal.ps1 -Address192.0.2.1. Проверяет контрольный SHA256 switch и вызывает существующий Rollback на p1x при Stopped/Start4. Ожидается P1X_RESTORED_SERVICE_BOOT_CONTINUES_GPU_STOPPED. Затем journal stage/arm в той же служебной Windows; GPU не запускать до отдельной debug-загрузки.

FWT4B prep ACKnonce оказался валиден, но output содержал kd> kd>, helperотказал; через400мс status break подтверждён. retry-fwt4-prep.ps1 -Tag fwt4b-20261118 использует СОХРАНЁННЫЕ baseline/token/WaitResult исходногоprep, повторяеттотжебезопасныйproof безrestart, требуетrealbreak, затемACK28 безForce иbl, правдиво пишетready_no_go+RetryProof, запускаетobserver. check-scriptPASS. Никакого придуманногоbaseline.

RET1 A650v3 retention candidate: source p1xunsigned9a261773...→unsigned3c010c9c48591a48c682d1e8101ef82c9cba2b989c04b5ede4211b7c897e5942; independent design+artifact ACCEPT retention-review/{REPORT,ARTIFACT-REVIEW}.md. Три semanticwords+checksum, firmwareunchanged; normalA650GENERAL7start/stopoffset1e730иS/Rvalue1. Это controlled experiment, не provenHFIfix. Подпись WSL bash .../retention-candidate/sign.sh, строгийSHA/nooverwrite/osslsigncodeverify. Применение/откат только quiescent с подписаннымsource и baselinep1x, samee3a1ea06/USBoff/DisableExternal4, безновыхGPUfeatureflags.

RET1 live plan: work/tasks/gmu-fwt1-20261117/RUN-RET1.md. remote-ret1.sh stage|arm|cancel|end|rollback reusesstrictquiescent/source/signature/flushgates. Tagret1-20261118, samepreset28/0 andrun-fwt4-observe600s. Boot-pep12c.sh onlytemporaryboot ELISH_SERIAL/e3a1ea06. SourceunsignedindependentACCEPT; signed15126214...12DF9, SIGNED.jsonsignature-only verified. RollbackonlywhenQCDXstopped→p1x1E2BEA09. НеобновлятьWindows/UEFI/firmware одновременно.

EARLY1 18.11 baseline-p1x observer: plan work/tasks/gmu-fwt1-20261117/RUN-EARLY1.md. python .../prepare_early1.py; python .../verify_early_observation.py; validate-preset .../kd-initial-review/preset-early-hfi.kd expected30/0, SHA2562dd3dd2293de262794fc5a2afff5246132c7abaf9c3b752b0dbd3e2f87da831e. remote-early1.sh stage(stateSHA/Valid/Stopped/Start4/noOverride/noArmed), arm(readbackBCD/Start3flush/reboot), cancel,end. NO driver replacement/signing. After service gate and artifact review start run-early1.ps1 -Tag early1-20261118 (Fresh/NoGo→observe600s) BEFORE debugboot. ELISH_SERIAL Androidboot_completed1→temporaryboot-pep12c.sh. First trapHFI10920+w0=497/LR2bec5c+H/requestguards, capture7existinghostblobs, clear12/14, separateg. Counterold0/new1/H196c1 supports firstwaittimeout; otherwiselabel late. EndcancelStart4flush/cleanshutdown→Android. On fail no restartliveKD. No rawDTCM/MMIO added.


EARLY1 correction18.11: oldreviewfolderpreset uses unsupportedMASM&&; DO_NOT_RUN. Future use ROOTpreset-early1.kd fb710e32260264be18936efbb69fe1f689e20134fd8cb2069a3a8d76f5da50b5 (nested.if). Independent python .../kd-initial-review/verify_early1_artifacts.py, validateROOTpreset30/0. Run1live correctedrearm-early1.kdc after read-onlyCOND-FALSE-IDproof; earlycapturefirstSMMU. Documentedemergencyrecoveryaftershutdownhang andStart4flush2x, !stacks/!locksactualACK, .reboot -AllowDanger. Androidreturned. No evidencecleanstability frompausedrun.


HANG1 baselinep1x observer: plan work/tasks/gmu-fwt1-20261117/RUN-HANG1.md. python .../prepare_hang1.py; validate-preset ROOTpreset-hang1.kd expected30/0; capture-hang1.ps1 -Event HANG -Tag offline -ValidateOnly expected1024chars; check-script PS1. Sourceproof buffer-review/EARLY1-SMMU.md: directresident1b798/H=x20, H1378alloc18/H12d8alloc10000, teardownfree; readbackfreshnessnotproven. RAM guards perofficialMASMdocs. Independentartifactreviewrequired beforeARM. Same remote-early1.sh stage/arm/cancel/end; no driverreplacement. run-hang1.ps1 -Tag hang1-20261118 FreshONLYno_debuggee BEFOREdebugboot; firstHANG sixhostRAMblobs thenbc12/15+g; firstSMMUoldstrict3ringslabelledSMMU. Archive/end/Android, noflash/RAWMmio.


HANG2 RAM-only firstHANG/IBwalk: RUN-HANG2.md. python prepare_hang2.py; check-script3PS; broker tests python -m unittest discover -s work/tasks/gmu-fwt1-20261117/buffer-review/HANG2 -p test_capture_ib_ram.py (26PASS). Brokeroptional25s/12pages, PFN/cache/ACK/logepoch guards, sourceepochmetadatafromwrite_capture_epoch.py required. Same remote-early1.sh stage/arm/cancel/end, samep1xsource/signature/Stopped/Start4, Fresh run-hang2.ps1 -Tag hang2-20261118 onlyno_debuggee thenarm+Androidcompleted+temporarye3a1ea06. Independentreviewrequired BEFOREarm. UnknowntransportHOLDneverforceg. No driver/fw/OS/featurechange, noMMIO/unguardedphysicalread.


HANG3 firstANYHANG/SMMU context capture: RUN-HANG3.md. python prepare_hang3.py; validateunchangedpreset-hang1.kd30/0; capture-hang3 -Event SMMU -Tag offline -ValidateOnly expected2088chars;4PScheck-scriptPASS. Sourcebuffer-review/HANG3 node0Event38 guard mandatory, actualderivedHauthority(no staleHOBSfallback); H78DEADBEEF/H7cbit0 andreadable/canonicalchain. Stackfaultinfo50B andlogsrequired; optionalH/gpuring/readback/memstoreC/ring-state10 guarded. SMMUepochStopKind/ContextAddress/PC/H/5hashes; newbroker23mocktests, samePFN/cachegate/25s/12pages, faultTTBR0triplematch; unknownshapeoptionalabort, pendingHold2. HANGdelegatesreviewedHANG2unchanged. IndependentintegrationreviewrequiredbeforeARM; sameknownservice/remote-early1stage/arm/cancel/end, run-hang3.ps1Taghang3-20261118 Freshonlyno_debuggee. No driver/firmware/OSchange/MMIO.


HANG4 initial/wrapped-ring RAM-only IBcapture: RUN-HANG4.md. prepare_hang4.py wiring copiesacceptedHANG2HANG/HANG3SMMU ONLYbroker/delegation/observerpaths;4PScheckPASS. Newbuffer-review/HANG4 selector physicaladjacency/consecutivefence/uniqueactive+prev/rootchain, exacttailNOP+F1E2D3C4bridge, no numeric-sortchronology. 34offline/mocktests; realHANG1/HANG3fixturespositive. PFN/page/cache/time/HOLDengineunchanged, dualqueryonly. Independent reviewbeforeARM. Same p1x/e3a1ea06/USBoff/OS, no driver/registryfeaturechanges. Knownremote-early1stage/arm/cancel/end; run-hang4Taghang4-20261118 Freshonlyno_debuggee→30preset→firsterrorcapture+bounded25s12pagesoptionalwalk→bc12/15+g→endflush/Android. NoMMIO/unknownRAM/oldphysicaladdresses.

HANG5 bounded depth1 nested IB capture: RUN-HANG5.md. python work/tasks/gmu-fwt1-20261117/prepare_hang5.py; four generated PS1 check-script PASS; unchanged preset-hang1.kd validates30/0. Only path substitutions in accepted HANG4 wrappers. Broker HANG5 first2 unique explicit opcode3f/count3 children after full parent PM4 validation; maxdepth1/child0x400DWORD/2pages, total25s/12pages, PFN/cache/epoch/HOLD guards unchanged. Independent broker/integration ACCEPT required before arm. Same remote-early1.sh stage/arm/cancel/end, strict baselinep1x; powershell -NoProfile -ExecutionPolicy Bypass -File work/tasks/gmu-fwt1-20261117/run-hang5.ps1 -Tag hang5-20261118 (Fresh only real no_debuggee, just before arm). Android exactserial completed→temporary boot-pep12c.sh; archive tag; end Start4flush and Android confirmation. No driver/fw/OS/registryfeature change, no MMIO/pointer scans/old addresses.

HANG6 typed wait/prefix + RAM ring progress: RUN-HANG6.md. python work/tasks/gmu-fwt1-20261117/prepare_hang6.py; check-script fivePS1; powershell -NoProfile -ExecutionPolicy Bypass -File work/tasks/gmu-fwt1-20261117/capture-hang6-base.ps1 -Event HANG -Tag offline -ValidateOnly expected1835chars. Unchanged preset-hang1.kd30/0. python -m unittest discover -s work/tasks/gmu-fwt1-20261117/buffer-review/HANG6 -p 'test_*.py' must PASS plus independent exacthashartifactACCEPT before arm. NOHFI extra thisversion. New sourceoptionalRAM memstore-rptr1c/header10 only, sourceCP-POSITION-P1X; SMMUunchanged. Broker afteracceptedH5twochildren only typedWAIT14/eventtail DWORD +START_BIN50 exactprefixslots, no follow/body/resource scan; existing25sec12pagePFN/cache/HOLD/sourceguards. Same remote-early1 stage/arm/cancel/end; powershell -NoProfile -ExecutionPolicy Bypass -File work/tasks/gmu-fwt1-20261117/run-hang6.ps1 -Tag hang6-20261118 FreshONLYrealno_debuggee. Temporarye3a1ea06 afterAndroidcompletion; archiveonce/endflush/Android. No driver/fw/OS/featurechanges/MMIO; no KD commands concurrently with broker.

HANG7 typed bin-size + source-owned HFI + natural driver CP RAM snapshot: RUN-HANG7.md. prepare_hang7.py; fivePS/helper check-script; baseValidateOnly1835+2948+1055, each<=3900 withACKreserve<KD4096limit. HANG7 ordinary21tests, CPhelper11tests; independent producer8/observer4mocks and exacthashHANG7-INTEGRATION-REVIEW ACCEPT. Unchangedpreset-hang1.kd30/0. Strictremote-early1state before Fresh run-hang7.ps1 -Tag hang7-20261118 onlyrealno_debuggee→arm→Androidcompleted1→temporarye3a1ea06. ThreeACKed sourcecommands retaincore/RPTR and guardedQ/owner/profile/data/log spans; extras5s+lock1. Brokerparent/prefix/sixrawsizeDWORDs8pages18calls fixture, unchanged25s12PFN-gatedpages/HOLD. Observer HANG success installs native-wddm-review/driver-cp-snapshot.ps1 -Mode Install -Tag hang7-20261118 -KdDir C:/kd (one-shotbp16/1 at190a4), thenbc12/15+g. Rootwatch<=90s; on standaloneCP-STATE-STOP/sameBoot confirmedbreak use helper -Mode Capture (staysstopped), verifyfiles/ACK thenseparateg. Guardfailure consumesone-shot/noautomaticrearm; timeoutconfirmedbreak→bl→bc16ONLYifpresent→g beforeend; noorphanhook. ArchiveonceafterCPphase, cancel/endStart4flush/Android. CPsnapshotactualdriverRAMread/no .call/newMMIO; callbacktimingrelativeResetunprovenuntilfreshlogs. No driver/fw/OS/featurechange.

HANG8 source-adjacent state IBs + HANG/SMMU CP observer: RUN-HANG8.md. prepare_hang8.py; fivePS+helper8parse; baseValidateOnly1835/2948/1055; preset-hang1.kd30/0. HANG8ordinary27tests/CP8ordinary17tests and independentobserver6tests+exacthashACCEPT. Firstencoded qualifying address-adjacent explicitIBpair (not necessarilyconsecutivecalls), union<=C00/2pages; H5first2fallbackifnopair, samePFN/cache/25s12page/HOLD. HANG epoch writer8 adds explicitStopKindHANG; acceptedSMMUwriterunchanged. SourcebaseH7byteidentical. Fresh run-hang8.ps1 -Tag hang8-20261118 onlyrealno_debuggee afterstrictstage; arm/Androidcompleted/tempbootknownUEFI. Observer Install driver-cp-snapshot8.ps1 -SourceKind $event on either validHANG/SMMUepoch; core-onlynoepoch skips; failureHOLD. CP phase<=90s, helper8 Capture -SourceKind <actualepochKind> on190a4stop, separateg; consume/clear16 beforeend. Archiveonce/endStart4flush/Android. No driver/fw/OS/featurechange/MMIO/FARguess/automaticrearm.

H8r1 controlledsamecode retry afterstartup-onlyGXvote failure: strictstage and unchangedHANG8manifest; Fresh run-hang8.ps1 -Tag hang8r1-20261118 then powershell -NoProfile -ExecutionPolicy Bypass -File work/tasks/gmu-fwt1-20261117/arm-boot-fast.ps1 -Tag hang8r1-20261118. Hostwrapper sourcePSparsePASS: checksrealno_debuggee/noPending/fullUEFIhash then existingremote-early1arm, wait-android55(exactserialboot_completed1), boot-pep12c immediately, rawBootingOKAY verification. Onlyexistingauthorizedtemporaryboot, noflash/slotchange, no driver/registryfeaturechange. This controls transitiondelay, notretentioncausality. NewtagpreservesfailedH8logs. SameH8capture/CP90sec/clear16/end/recoverycontract; anotherinitialGXtimeoutrequiresnewdiagnosticinsteadblindrepetition.


## CP-CONTROL1 — подготовка, без допуска устройства
План: work/tasks/gmu-fwt1-20261117/RUN-CP-CONTROL1.md; новый локальный inventory CP-CONTROL1-MANIFEST.json. Тег cpctrl1-20261118, ровно один будущий debug-прогон. Исправленный helper8 CP_OPCODE52800037, именованные причины preflight. Исторический HANG8 manifest не принимает новые helper bytes.
Локальные проверки: python -m unittest discover -s work/tasks/gmu-fwt1-20261117/native-wddm-review -p "test_driver_cp_snapshot*.py" -v (32PASS); тот же каталог с -p test_cp_binary_fingerprints.py -v (4PASS). Production helper8 -Mode Install -SourceKind HANG|SMMU -Tag cpctrl1-20261118 -KdDir C:/elish-pc/__cpctrl1_absent_kd__ -ValidateOnly: JSON/каталог остаётся отсутствующим/команды+ACK<=3900. Будущий prep preset-hang1.kd обязан дать30accepted/0rejected/ready_no_go; команды arm/run/Capture/end записаны в плане и сейчас не выполняются.
Один координатор, прежняя strictp1x база, новый manifest, без driver/fw/OS changes. Таймер<=90с начинается перед Install и включает capture/подтверждённое снятие или consumption16. Runner после g НЕ сопровождает CP. HOLD при неясном ACK/Boot/epoch; никаких автоматических повторов. Конец: hooks cleared, Start4/flush/noOverride/noarmed, штатный reboot/Android exactserial confirmation. Подготовка не проверяет текущее устройство.

## HFI first-timeout — локальная подготовка после CPCTRL1
План: work/tasks/gmu-fwt1-20261117/RUN-HFI-TIMEOUT-LOCAL.md. Пакет hfi-timeout-local/ генерирует только JSON-предложения capture-команд, без sender/ba/g/подключения. Проверки: python -m unittest discover -s work/tasks/gmu-fwt1-20261117/hfi-timeout-local -p test_generate.py -v. Генерация по README требует явно переданных example module-base/boot-id/tag; они не являются текущим runtime state.
Точка exactp1x2bec5c/90fff468 послеSTATUS_TIMEOUT102 и доcleanup. H=x21/Q=x20/waiter=x19; первыйtimeout безseq3filter, GXpacket только поcaller+stackidentity. Reply pointer не разыменовывать безlifetimeproof. ARM64 аппаратныйSizee1/e4 не подтверждён; статус NOTREADY, автоматическую установку не выполнять. Отчёт HFI-ARM64-BA-VALIDATION.md; локальная подготовка не даёт допуска нового прогона.

## HFI breakpoint lifecycle — локальная проверка engine и обвязка
Пакет work/tasks/gmu-fwt1-20261117/hfi-breakpoint-local/. exactdbgeng10.0.29661.1004 SHAad50a89d...73707b: API GetType DATA/AA64, SetDataParameters(4,DEBUG_BREAK_EXECUTE4) S_OK/readback4; Size1normalizes4, Size8E_INVALIDARG. Статический validatorRVA119390 подтверждает; syntheticdump/API только, no hardware. Frozen evidence engine-evidence/size-evidence.json SHAa2cb35862fc8f76ad21989f2d1d8fdc203831cb4779ecbb36cdd800aa5da3a46. ba parser наdump80040205 — не верификация.
Локальные tests: python -m unittest discover -s work/tasks/gmu-fwt1-20261117/hfi-breakpoint-local -p test_lifecycle.py -v. lifecycle install/cleanup использует только injected transport, без productionadapter/CLI. Предложенный ba17 e4 /1 — INERT, не выполнять. Real adapter ещё требуется: typedreadback/dataSize4/access4/AA64/oneShot/ownership, sameBoot/moduleinstance/epoch/ACK, deadline90sec, safeown17cleanup; автоматическогоg/rearm/bc*нет.

## HFI real KD adapter — только локальная подготовка18.11
Пакет work/tasks/gmu-fwt1-20261117/hfi-kd-adapter/README.md, REVIEW.md и MANIFEST.json. Собран native/hfi_bridge.dll SHA9ba65d6376927c99c8df47fffa0fd38fabcaec3dd2f4da4c9dcbb0bd752f2851.48Python/30nativePASS +privatecallbacks/syntheticDLLrefusal. Реальный sender и typed DbgEng bridge доступны только explicitexecute с провереннымиruntimepins; аппаратных действий в подготовке нет.
Локально: python -m unittest discover -s work/tasks/gmu-fwt1-20261117/hfi-kd-adapter -p "test_*.py" -v; adapter_cli.py validate --manifest .../local-validation.manifest.json проверяет только локальные файлы с вымышленными runtimefacts, KdDirнесоздаётся.
Будущая entry stop — отдельный preset-hfi-entry.kd(3/0), НЕ старый preset-hang1 QCDX-ENTRY сg и НЕ run-hang8. Deadline90s включаетpreconstruction; reserve30s/cleanupT+60, отдельныйgкоординатора допустимприconfirmedinstalled и activecontroller; pendingreadonlywaittocutoff,no competingcommands. CallbackSTATUS_TIMEOUT0x102=258, canonicalAPISize4. Подробныеbootstrap/control/cleanup/ownershipinstructionsвREADME. No repeatedrun/driverchange/deviceauthorization inferred.

13 декабря 2026, a650-hal-probe. По отдельному допуску чтения в этой загрузке проверены .\read-desktop.ps1 -HostAlias 192.0.2.1 и .\read-interfaces.ps1 -HostAlias 192.0.2.1 с текущим адресом EL 192.0.2.1. Вывод второго через Tee-Object -FilePath interfaces-utf8.log, далее python -B check-pnp.py. Оба интерфейса включены. Адрес сверять заново.

13 декабря 2026, work/tasks/a650-hal-probe. Разовый допуск использован. Проверены .\preflight.ps1 -HostAlias 192.0.2.1, powershell.exe -NoProfile -File .\dry.ps1 и после ревью .\launch.ps1. Повтор запуска исключён run.attempt. На ПК разобрано через tracerpt.exe probe.etl -of XML -o trace-live.xml -summary stats-live.txt, python -B validate.py trace-live.xml и python -B verify-live.py. Для сверки verify-live.py использует также сохранённый events.xml от Get-WinEvent -Path (Resolve-Path probe.etl).Path -Oldest с фильтрацией по GUID провайдера и ToXml() внутри Events. Предупреждение tracerpt по схеме не затронуло два события провайдера, проверено по сырым байтам.

13 декабря 2026, work/tasks/a650-mmu-sync. Проверены python -B verify.py, python -B routes.py, .\tests\check-mmu1.ps1, .\tests\check-apss.ps1, .\tests\run-tests.ps1 и .\build-offline.ps1 -RenderOnly. Для повторения нужны исходные INF, LICENSE.qcom, NOTICE.txt и a650_sqe.fw из render-only-arm64. В текущей загрузке по отдельному допуску выполнено .\read-mmu.ps1 -HostAlias 192.0.2.1 через закреплённый SSH, без записи. Результат в mmu-live.log. Учитывать проверку времени загрузки и текущий адрес.

13 декабря 2026. В work/tasks/a650-mmu-sync по отдельному допуску на чтение только четырёх S2CB для текущей загрузки выполнено .\read-routes.ps1 -HostAlias 192.0.2.1 | Tee-Object -FilePath routes-live.log. Повторная проверка на ПК без SSH — python -B routes.py routes-live.log. Нужны сохранённый mmu-live.log и исходный INF. Результаты в routes-check.log.

13 декабря 2026. В work/tasks/a650-mmu-vote на ПК прошли python -B verify-vote.py, .\tests\check-mmu1.ps1, .\tests\check-apss.ps1, .\tests\run-tests.ps1 и .\build-offline.ps1 -RenderOnly. Итоговые журналы board-test.log, apss-run.log, regression.log, build-run.log. В текущей загрузке с отдельным допуском только на чтение SCLCK MMU1 проверена .\read-clock.ps1 -HostAlias 192.0.2.1 через закреплённый SSH, см. clock-live.log.

13 декабря 2026. В work/tasks/a650-gmu-pt на ПК прошли python -B verify-pt.py, .\tests\check-pt.ps1 и .\run.ps1. Проверка двух символов через llvm-nm --defined-only --extern-only render-only-arm64/out/ElishPlatformOwner.lib. См. verify-pt.log, pt-run.log, mmu1-run.log, tests-run.log, build-run.log. Аппаратный владелец имитируется в tests/test_pt.c.
13 декабря 2026. В work/tasks/a650-pt-origin на ПК python -B verify-origin.py и .\run.ps1 прошли. Для повторения нужны четыре файла из ../a650-gmu-pt/render-only-arm64 (SQE, INF, лицензия и NOTICE). См. RESULT.md.
13 декабря 2026. В work/tasks/a650-pt-context на ПК python -B verify-context.py и .\run.ps1 прошли. См. verify-context.log, pt-run.log, mmu1-run.log, tests-run.log, build-run.log.
13 декабря 2026. В work/tasks/a650-pt-life прошли python -B verify-life.py и .\run.ps1. tests/check-pt.ps1 запускает pt.exe и pt.exe direct, см. pt-run.log:15. Только ПК.
13 декабря 2026. В work/tasks/a650-pt-ranges на ПК прошли python -B verify-ranges.py и .\run.ps1. tests/check-pt.ps1 включает pt.exe direct ranges. См. verify-ranges.log, pt-run.log:16, tests-run.log и build-run.log.
13 декабря 2026. В work/tasks/a650-pt-completion на ПК прошли python -B verify-completion.py и .\run.ps1. tests/check-pt.ps1 включает pt.exe direct ranges completion. См. verify-completion.log, pt-run.log:17, tests-run.log и build-run.log.
13 декабря 2026. В work/tasks/a650-pt-admission на ПК прошли python -B inspect-v1.py и .\run.ps1. См. inspect-v1.log, pt-run.log:18, mmu1-run.log, apss-run.log, tests-run.log и build-run.log. Версия grant 5.
13 декабря 2026. В work/tasks/a650-pt-guard на ПК прошли python -B verify-guard.py и .\run.ps1. До исправления .\tests\check-mmu1.ps1 воспроизводит отказ в before-guard.log:10. После исправления см. mmu1-run.log:10 и pt-run.log:20–24.

## a650-gpu0-stack, 2026-12-13, только ПК
В work/tasks/a650-gpu0-stack выполнить .\run.ps1 для базовой сборки и тестов с финальной проверкой пакета. Отдельный повтор после сборки — .\check-stack.ps1 *> stack-run.log. Успех проверки структуры совместим с BLOCKED for hardware. Пакет gpu0-lab-unsigned не устанавливать.

## a650-board-pnp, 13 декабря 2026, ПК
В work/tasks/a650-board-pnp выполнить .\tests\check-pt.ps1 для проверки четырёх режимов PT с PnP либо .\run.ps1 для полного прогона с ARM64. Результаты в pt-run.log, tests-run.log, build-run.log и stack-run.log. Успех не разрешает установку.

## a650-gpu0-extension, 13 декабря 2026, ПК
Из work/tasks/a650-gpu0-extension выполнить .\run.ps1 для полного прогона. После сборки .\check-extension.ps1 *> extension-run.log повторяет проверку отдельного неподписанного Extension INF. Не устанавливать. В gpu0-lab-unsigned остаётся другой вариант с функциональным драйвером.

## A650, 13 декабря 2026, анализ PEP и таблица A003
В work/tasks/a650-pep-matrix выполнить .\run.ps1 *> run.log для сверки локальных образов, KD, DTS и дампа. В work/tasks/a650-host-ddr выполнить .\run.ps1 для модели и ARM64. Проверить tests-run.log и build-run.log. Успех на ПК не подтверждает доступ к APSS.

## A650 ARC на ПК, 13 декабря 2026
В work/tasks/a650-arc команда .\run.ps1 выполняет проверку архивов, модель, WDK ARM64 и пакеты. Отдельно python -B inspect-arc.py сверяет профиль DTS, данные KD и FWT4B с эталоном теста. Проверены arc.log, tests-run.log, build-run.log и stack-run.log. Использовать только комплект runtime v12, не устанавливать.

В work/tasks/a650-board-link команда .\run.ps1 проверяет оба пути выдачи grant, отказ без неблокирующего REMOVE, MMU1, HFI и пакеты WDK ARM64. Проверка символов ElishGpu0Lower.sys и литералов GUID в архиве записана в stack-run.log:46–49. Только ПК.
