# GPU после прогона 5: независимый разбор и исправления

Пользователь поручил комплексный разбор и делегирование недорогим агентам.
Три агента gpt-6-luna отдельно проверили GMU, cleanup/платформу и транспорт kd;
координатор проверил байты, собрал текущую конфигурацию и исправил размещение ZAP.

## Что установлено

| Вопрос | Результат и границы |
|---|---|
| Прогон 5 | Один restart v2j; FAILED_POST_START/exit31 без наблюдаемого BSOD. До f16 ли дошёл — неизвестно, точка осталась unresolved. |
| Cleanup v2j | Независимо проверен существующий zero allocator, одна инструкция + checksum, signed/unsigned секции совпали. Отсутствие BSOD не доказывает полный cleanup. |
| Семейство/окно GMU | Adapter family57 выбирает 1 MiB, принудительный GMU family71 выбирает образ с VA100000/200000. Первый запрос несовместим с окном base0/extent100000. Live extent не снят. |
| Предлагаемая GMU-правка | Две инструкции размеров на базе **v2j**, без нового глобального family override. Checksum, diff, disasm и наследование cleanup проверены. Равенство суммы размеров не доказывает сохранение фактической базы следующего региона: provider вызывается отдельно. Пока не устанавливать. |
| Подмена прошивки/идентификации | A650 против выбранного A690/A660-пути остаётся реальным вопросом совместимости GMU/SQE/HFI. Название Adreno640 в INF не является измерением чипа. |
| Другой готовый BSP | В проверенном публичном Kona/MTP8250 BSP и совпадающем локальном checkout нативный A650 DXKM не найден: основной OriginalFilename8180; legacy TI/RS3 — OriginalFilename8150 и другие Windows target builds. Это не доказывает отсутствие других драйверов вообще. |
| Конфигурация | GPU SSDT44da2fb9… совпал с resi14; активный PEP по секциям совпал с st1-gpud-adsponly; правильный PnP/service/oem23; DisableVideo/ForceSeamlessBootTransition/DisableDCVS=1 на классе0002. Полный boot image и raw chipid не подтверждены. |
| Размещение ZAP | Доказана файловая ошибка: модель690 выбирает8280, путь строится через IoQueryFullDriverPath рядом с DXKM в DriverStore. До исправления8280 там отсутствовал; копия в System32 не заменяет этот sibling path. |
| Порядок ошибок | GMU/e91 идёт **раньше** ZAP. Поэтому исправление имени ZAP не объявляется причиной или решением f16/run5. |
| kd | Строка >>> означает отправку, не выполнение; unresolved bp не является рабочей точкой. Shared in.txt без ACK позволял терять/очередить команды. |

## Выполненные изменения

1. `tools/gpu-inventory.ps1`: запрос текущих служб/хэшей/PE metadata, ACPI-хэшей,
   GPU registry flags и ZAP-файлов без старта GPU/MMIO. Снимок до файлового исправления:
   `data/xe/elish-gpu/work/v2j-20261103/post-run5-inventory.json`.
   Отказ чтения защищённой ветки класса записан в JSON; основные числовые ключи прочитаны.
2. `tools/gpu-zap8280-stage.ps1`: проверка Stopped/Start4/unarmed, точного хэша
   источника, CreateNew без перезаписи и проверка результата. В DriverStore добавлен
   **только** `qcdxkmsuc8280.mbn`, SHA256
   `f6051bc3858d712fe1d707cd919b99ab363fb8512c5218384b129a3f2786405f`.
   Каталог разрешает запись SYSTEM; использована временная задача SYSTEM,
   удалённая после выполнения. ACL/владелец каталога не изменялись.
   Доказательства: `zap8280-stage.json`, `after-zap-repair.json` рядом со снимком.
   Для отката файлового исправления удалить только созданный sibling8280 после
   проверки его хэша, при Stopped/Start4/unarmed; остальные firmware не менять.
3. Генератор пакета v2j получил отдельный `BackupName` для диагностического прогона6,
   чтобы не перезаписать backup прогона5. Драйвер в новом пакете — тот же signed v2j.
4. Подготовлен sender kd с atomic publish, single-writer lock, request IDs,
   ACK из фактического вывода, блокировкой после timeout и отдельным `g`.
   Все28 fake-тестов прошли, включая shared writer и исключение после публикации.
   При живой проверке исправлено
   чтение лога с FileShare.ReadWrite и добавлена блокировка при исключении
   после публикации. Старый echo-запрос сверён по точному ACK; затем новый
   sender получил ACK на vertarget, bc*, sxd ld/iml/ud и пустой bl.
   `g` отправлен отдельно. Фактический wrapper остаётся прежним; отсутствие
   вмешательства старых producer-ов обязательно.

После ZAP-исправления проверены v2a425bf182…e6f2, Valid, QCDX Stopped, Start4,
armed=False, отсутствие временной задачи. Нового запуска GPU не было.

## Следующий проверяемый шаг

Диагностический прогон6: тот же v2j, **без** GMU-size/firmware/chipid патчей;
единственное исправление окружения — проверенный sibling ZAP. Сначала подтвердить
работу sender на живом остановленном kd, затем остановку на загрузке точного DXKM,
свежую базу, байты v2j и абсолютную resolved точку на267a04. Снять регион/регистры
и ring до unload. Результат отличит фактический GMU bounds failure от более раннего
отказа и даст основания для выбора между размером окна и platform/firmware-путём.
После одного запуска — штатный откат v2a и проверка Start4/armedFalse.

Подробная последовательность: [план диагностики6](GPU-RUN6-DIAGNOSTIC-PLAN.md).
Согласие на прогон5 не переносится автоматически на прогон6: в основном плане
указано «на каждый прогон — явное „да“ пользователя».

## Отчёты и внешняя проверка

- `data/xe/elish-gpu/work/gmu-audit-run5/README.md`, patcher/verifier и
  `coordinator-verification.json`: результат размера окна вычислен в памяти,
  SHA256 `e5cafd4542d90adca957008e5b9c7486b4e09390d69058f86b056c99697083f7`;
  deployable candidate не выпускался.
- `data/xe/elish-gpu/work/cleanup-audit-run5/REPORT.md`, `ALTERNATIVE-BSP.md`.
- `data/xe/elish-gpu/work/kd-audit-run5/run5-audit.md`, `next-run-module-gate.md`.
- Первичный публичный источник: [Kona DXKM INF](https://github.com/WOA-Project/windows_silicon_qcom_kona/blob/22221a09e02cb7054792427af60299b1c34d3c3e/Drivers/Graphics/DXKM/qcdx8250.inf)
  и [MTP BSP mapping](https://github.com/WOA-Project/windows_qcom_platforms/blob/main/.gitmodules).

Аппаратный GPU/DXGI остаётся неподтверждённым; работа не объявляется завершённой.
