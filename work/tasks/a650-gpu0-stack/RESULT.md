# GPU0 на elish, только ПК

Устанавливать нельзя. Новый ElishGpu0Lab.inf задаёт один стек для минипорта и нижнего фильтра. Прежняя сборка render-only-arm64/package осталась ROOT. Версия обоих INF 0.7.48.0. Код C не менялся.

В src/a650_resource.c:13–54 запрос идёт в стек PDO адаптера. В src/a650_runtime_publisher.c:52–73 проверяется принадлежность PDO. Прежний ROOT и ACPI GPU0 разделены. Для нового INF взят идентификатор из ../a650-hal-probe/pnp.txt:5–11 без суффикса экземпляра. Совпадение Hardware IDs и выбор драйвера PnP на устройстве не проверялись. Использованы [AddFilter](https://learn.microsoft.com/en-us/windows-hardware/drivers/install/inf-addfilter-directive) и [IRP_MN_QUERY_INTERFACE](https://learn.microsoft.com/en-us/windows-hardware/drivers/kernel/irp-mn-query-interface).

S1. При выборе этого пакета вместо BasicDisplay возможна потеря изображения. В src/wddm_render.c:498–499 ноль источников и дочерних устройств.
S2. src/elish_gpu0_filter.c:60–66 запрашивает grant v5 ниже фильтра. В src есть определения ElishAnswerBoardGrant и ElishInitPtBoardLocked без вызовов, в публичной карте нижнего SYS обе функции отсутствуют. Проверенный по ARM64 SYS GUID 0b26c96d-eb29-47b6-92f5-9c5f9f6e1437 не найден как литерал в 84 SYS из ../clean-install-20261206/driver-backup. Это ограниченная архивная выборка. Запуск питания и таблиц страниц не подтверждён.

tests-run.log:560,750 и pt-run.log:23 подтверждают модель, включая 84 отказа, и проверку версии. build-run.log:177 подтверждает базовую сборку. После исправлений синтаксиса и чтения GUID из заголовка повторно выполнен отдельный этап check-stack.ps1. В stack-run.log прошли InfVerif /w и /h, Inf2Cat, сверка ARM64 и четыре отрицательных варианта INF. Каталог не подписан.

Дальше нужен источник ресурсов платы с проверенным доступом к управлению питанием и MMU1. Критерий на ПК — вызовы обеих функций через реальный обработчик PnP с освобождением ресурсов при STOP и отказе. Для испытаний требуется сохранить вывод BasicDisplay. Сырые адреса APSS не подставлять, см. ../gpu0-trial-20261213/end-to-end/host-rpmh/RESULT.md.

## SHA256
ElishA650Render.sys 43752F72E1281B902431CAAF3AFDA31C032540FF02DDF912864D0B0273295940
elishgpu0lab.cat F2888C82B6A1DA3F69A54C348E222797F86840FBF0E5E66D8827E32773CB3A2D
ElishGpu0Lab.inf 1D7CB23418C8B054F0E53127D03E90D18BDB60AE887151079DAF8A6358674094
ElishGpu0Lower.sys BC37B1D61E3A6A78CABE0940782F7EAB09DA5491FD69DE479E85BD9FD74B5E76
