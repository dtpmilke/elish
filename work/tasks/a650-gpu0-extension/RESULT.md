# GPU0 — отдельный фильтр для Windows ARM64

В extension-unsigned находятся только ElishGpu0Lower.sys, ElishGpu0Extension.inf и каталог. Это неподписанная сборка на ПК. Не устанавливать. Вариант gpu0-lab-unsigned по-прежнему заменяет основной драйвер и для этой проверки не подходит.

Новый INF задаёт нижний фильтр без функциональной службы согласно [Microsoft Extension INF](https://learn.microsoft.com/en-us/windows-hardware/drivers/install/using-an-extension-inf-file) и [AddFilter](https://learn.microsoft.com/en-us/windows-hardware/drivers/install/inf-addfilter-directive). ID получен из ../a650-hal-probe/pnp.txt:5. Совпадение списка Hardware IDs, реальный порядок фильтров и работа BasicDisplay на устройстве не проверены. ROOT-минипорт отдельно от этого стека. Новая сборка не выдаёт ему доступ к GPU0.

1. S1. Повторный START с другим IRQ после STOP при отсутствии пользователей должен сохранить основной драйвер. В первом варианте неиспользуемый прежний grant приводил к отказу. Теперь ElishGpu0OptionalStartStatus освобождает его через ElishGpu0Drain перед переходом в неактивное состояние. Ошибки нижнего START, активная ссылка, незавершённая транзакция и попытка повторного запуска с живым владельцем сохраняют отказ. См. tests/mock_platform_owner.h и tests-run.log:588.
2. S2. При ошибке создания или подключения фильтра возможен отказ устройства. AddDevice возвращает реальный статус, см. [контракт WDK](https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/content/wdm/nc-wdm-driver_add_device). Риск остаётся.
3. S2. Проверка MMU1 раньше принимала корректный размер заголовка без проверки сигнатуры и наличия vote. В src/elish_mmu1_query.h добавлена проверка до обращения к питанию. mmu1-run.log:9 подтверждает отказ обоих вариантов с освобождением ссылки и без вызова vote.

## Что блокирует запуск
В ../gpu0-trial-20261213/end-to-end/windows-pep-icb/RESULT.md:5 описано чтение маршрутов PEP0. В ../a650-pep-ddr30/verified.log:4 нет экспортированного подтверждения завершения. Архив не подтверждает доступ к общей очереди APSS. У фильтра нет источника ElishBoardResources. Обработчик платы остаётся в библиотеке, а фильтр запрашивает grant v5 в нижнем стеке. Воспроизведение на ПК не доказывает работу DMA, питания или Adreno на устройстве.

## Итог
Полный повтор .\run.ps1 завершился с кодом 0. Независимое ревью подтвердило закрытие S1. Журналы build-run.log, extension-run.log, tests-run.log, mmu1-run.log и pt-run.log. Сверены хеши копий, проверены символы в карте линковки, InfVerif /w и /h и Inf2Cat. Шесть ошибочных вариантов INF отклонены.

## SHA256
elishgpu0extension.cat 6684C638F06051FCFC141EF49F59C43A4EAD7AB7A310E7A3D7EBA61689B24369
ElishGpu0Extension.inf B80705494ED572B2CBFFE219CD8C15986C8C78B342AE0DD36AC359C8CB8E28D2
ElishGpu0Lower.sys E24FAB31825B53B220E79EE5B92A3EAB9F6B85367CBD2F901E868B488AEC3628
