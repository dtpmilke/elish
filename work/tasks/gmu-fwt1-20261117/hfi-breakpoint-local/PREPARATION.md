# HFI hardware-breakpoint lifecycle — локальная подготовка

Итог engine-проверки: canonical API Size4 подтверждён. Отчёт и frozen JSON — engine-evidence/engine-size-evidence.md и engine-evidence/size-evidence.json. Size1 нормализуется в4, Size8 отвергается; GetType DATA/AA64. Текстовый ba parser на dump не проверен, аппаратного подключения не было. Упоминание engine-size-evidence.md ниже означает путь в engine-evidence/.

Проверка18.11.2026. В этой задаче нет обращения к планшету/C:/kd, подключения к живому debugger endpoint, driver/firmware change или аппаратного прогона. Новая папка не заменяет исторические HANG/CP manifest.

## Три разных уровня проверки

1. Документация подтверждает ARM64 execution breakpoint и максимум два execution slots; она не задаёт ARM64 Size в ba.
2. Локальная проверка exact debugger engine на синтетическом ARM64 dump либо статический разбор его валидатора может подтвердить допустимый Size для этого engine. Dump/API acceptance не доказывает программирование регистров физического ARM64 CPU или срабатывание в нужной PAGE функции.
3. Установка/hit/readback/очистка на планшете требуют отдельного разрешённого аппаратного шага. Его здесь нет. Итог engine investigation фиксируется в engine-size-evidence.md с хешем DLL, кодами результата и воспроизводимостью.

## Обвязка

`lifecycle.py` использует явно переданный транспорт, без встроенного адаптера к C:/kd и без автоматического выполнения. `test_lifecycle.py` проверяет состояние и отказы на имитаторе. Состояние на локальном диске эксклюзивно резервируется до установки; неопределённый результат сохраняется для cleanup, а не заменяется ложным Armed=false/успехом.

Обязательные условия установки: точная signed p1x identity, новая загрузка и module incarnation, ARM64 engine/kernel identity, module-entry stop1335f0, отсутствие pending transport и collision17, доступность аппаратного execution slot. Предлагается только аппаратный one-shot17 по текущему module+2bec5c; action останавливает выполнение без g, фильтра sequence3 и программного патча PAGE. Проверка возвращённого ID недостаточна: нужны processor type ARM64, hardware/data breakpoint type, execute access, точный Size/offset, enabled/one-shot и идентификатор владельца.

Cleanup применим к installed и install_pending. Он проверяет фактический список и ownership в той же сессии; снимается только собственный17 с теми же параметрами. Чужой17, смена module/boot, неясный ACK или pending transport дают HOLD. Потреблённый one-shot отличать от произвольно отсутствующего breakpoint по source-bound evidence. Никаких bc*, автоматического g/retry/rearm. Дедлайн90с начинается перед установкой; просрочка не запрещает безопасную очистку своего hook, но сохраняет нарушение срока в результате.

## Граница готовности

Локальные тесты и имитатор не заменяют WinDbg adapter. Перед аппаратным использованием требуется адаптер с фактическими typed breakpoint readback, sameBoot/stop/no-resume epoch, текущими symbol/module checks, эксклюзивным sender и точными ACK/END intervals; затем независимое ревью его хешей. В этой папке нет такого production adapter, поэтому её нельзя напрямую подключать к run-hang8/arm-boot-fast.

Генератор capture-команд остаётся в ../hfi-timeout-local. L0 отключён до доказательства allocation/lifetime; reply pointer waiter+28 не разыменовывается. Runtime capture всё ещё обязан валидировать файлы/размеры/SHA и оставаться в break до отдельного решения координатора.

## Финальная локальная проверка
Canonical API Size4 подтверждён exact engine, frozen proof digest a2cb35862fc8f76ad21989f2d1d8fdc203831cb4779ecbb36cdd800aa5da3a46. 30/30 lifecycle-тестов PASS у разработчика и root; 8/8 capture-generator-тестов PASS после обновления metadata Size4. Исправлены найденные ревью случаи: противоречивые слоты, пропущенные typed facts, истечение времени при fsync до dispatch, изменение чужих перехватов при install/clear. Нарушение foreign-preservation обнаруживается после ошибочного ответа адаптера и сохраняет HOLD; это не обещание предотвращения произвольного поведения внешнего адаптера.
Результат остаётся INJECTED_ONLY_NOTLIVE. Real adapter/фактический ARM64 kernel insertion/hit/cleanup и ба-parser не проверены. Работа с устройством не выполнялась.
