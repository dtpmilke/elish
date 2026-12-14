# Где остановилась работа QCDX при событии DxgKrnl 540

Наиболее поздний подтверждённый этап в захвате `kd-dwm-save-20261205d` — адрес первого IB токена `0x1DE8` отражён в снимке CP, при этом его записей CCU timestamp и completion ещё нет в соответствующих слотах памяти. Точная команда внутри IB и факт исполнения до его конца остаются неизвестны. Повторение этой причины в A650 v0.6 не подтверждено.

## Прямые данные старого QCDX

| Источник | Наблюдение |
|---|---|
| [KD, строки 147–158](../../gpu-stabilize-followup-20261204/kd-dwm-save-20261205d/kd-session/out.log#L147) | RAM при запросе preemption. Последний submitted `0x1DE9` (7657), started `0x1DE8` (7656), completed `0x1DE7` (7655). Отдельный слот CCU timestamp `+0x30` тоже `0x1DE7`. CPU cached RPTR `0x3118`, shadow slot `+0x18` содержит `0x3134`. |
| [KD, строки 178–196](../../gpu-stabilize-followup-20261204/kd-dwm-save-20261205d/kd-session/out.log#L178) | В кольце для `0x1DE8` есть запись start на `0x3106`, TLB wait на `0x3113` и первый IB с индексом `0x3133`. Четыре слова IB-описателя `70bf8003 00230000 00000029 000003cf` дают GPU VA `0x2900230000` и 975 DWORD. После него записаны два `CP_EVENT_WRITE` для CCU (`0x313B`, `0x3140`, значения событий `0x1C` и `0x1D`) и `CP_EVENT_WRITE` на `0x3149` со значением события `0x80000004`, адресом completion-слота и ожидаемым токеном `0x1DE8`. |
| [KD, строки 226–229](../../gpu-stabilize-followup-20261204/kd-dwm-save-20261205d/kd-session/out.log#L226) и [QDI binary](../../gpu-stabilize-followup-20261204/kd-dwm-save-20261205d/qdi-ring.bin) | Из двоичного QDI при cursor `0xD6748` для токена `0x1DE8` извлечён один кандидат subtype 3 с context CPU VA `0xffff820f68c63aa0`. Он совпадает с контекстом, использованным при захвате SAVE. |
| [KD, строки 249–273](../../gpu-stabilize-followup-20261204/kd-dwm-save-20261205d/kd-session/out.log#L249) | В позднем CP-снимке при `qcdxkm8250+0x190a4` `RB_RPTR=RB_WPTR=0x31C0`, ring base `0x8000008000`, capacity `0x4000`, control `0x0800010D`. `IB1_BASE=0x2900230000` совпадает с первым IB, `IB2_BASE=0x2902371040`, оба remaining raw равны нулю. Повторное чтение RAM в том же блоке даёт те же `started/completed/submitted`. Равные указатели кольца и нулевой remaining в этом снимке не доказывают завершение IB или видимую запись fence. |
| [KD, строки 235–239 и 274–278](../../gpu-stabilize-followup-20261204/kd-dwm-save-20261205d/kd-session/out.log#L235), [before](../../gpu-stabilize-followup-20261204/kd-dwm-save-20261205d/ib1-save-before.bin), [after](../../gpu-stabilize-followup-20261204/kd-dwm-save-20261205d/ib1-save-after.bin) | Две области одного CPU VA `0xffffd8f848000000` и GPU record `0x80004DA000` по `0xB88` байт побайтно совпадают. SHA-256 обеих `7df491c5f0816aef0995196ae8751c2ab26c50a6104f2e05bd243876187d68b3`. Слова указателя и длины IB1-секции на `+0x32C` и `+0x330` нулевые, как и первые шесть DWORD на `+0xA08`. Декодер отказал `IB1 section pointer does not match the supplied GPU record`. Свежий SAVE для расчёта позиции в оригинальном IB отсутствует. |

Эта цепочка подтверждает видимый результат start и появление адреса IB1 в CP, а также отсутствие ожидаемых post-IB значений в RAM на наблюдавшемся этапе. Она оставляет открытыми исполнение внутри IB, возврат из вложенного IB, запуск post-IB пакетов и видимость их записи. Отдельный CP-снимок снят на пути QCDX после диагностического вызова, его регистры и shadow-слот из более раннего снимка нельзя трактовать как одну атомарную выборку.

## Сопоставление с двумя сырыми ETL

Исходные ETL повторно прочитаны локальным `read-fence-window-20261204.py`. `540` — десятичный EventID `Microsoft-Windows-DxgKrnl`, а номер IB в этом событии отсутствует. Эти захваты подтверждают видимый планировщику симптом отдельно от KD-захвата выше, без общей привязки токена и времени.

| ETL | Отправлено после последнего завершённого | Состояние на EventID 540 и после него |
|---|---|---|
| [Desktop](../../gpu-nfsu-plan-20261125/elish-REDACTED-185547.etl), [XML](../../gpu-nfsu-plan-20261125/elish-REDACTED-185547-timeout.xml#L1) | Два 175 для 4855 и 4856, один контекст. | `2026-12-04 19:00:08.723263 +04:00`, node 0 / engine 0, completed 4854 / submitted 4856. В интервале от первой из двух отправок до 540 нет события 177. После 547/548 есть уведомления 177 для обоих fence. |
| [NFSU](../../gpu-nfsu-plan-20261125/elish-nfsu-gpu-20261204.etl) | Два 175 для 2954 и 2955, один контекст. | `2026-12-04 19:21:00.964505 +04:00`, node 0 / engine 0, completed 2953 / submitted 2955. В интервале от первой из двух отправок до 540 нет события 177. После 547/548 есть уведомления 177 для обоих fence. |

Уведомления после начала восстановления не доказывают штатный hardware retirement до таймаута.

## Сопоставление с A650 v0.6

- `a650_render_submit` проверяет выравнивание, границы апертуры и наличие map. Он строит четырёхсловный `CP_INDIRECT_BUFFER` с тем же типом заголовка `0x70BF8003`. Исходный VA `0x2900230000` за пределами апертуры нового драйвера `0x100000000`–`0x103FFFFFF`, поэтому буквальная отправка старого описателя отклонится до публикации. Байтов точного старого IB для переноса в новую апертуру нет в использованных захватах. [Формирование IB](../../a650-v06/src/a650_render.c#L92) · [Границы апертуры](../../a650-v06/src/a650_render.h#L6)
- `engine_kick` принимает один pending sequence и проверяет `RB_RPTR` перед отправкой. Он добавляет сразу после IB один `CP_EVENT_WRITE` с `0x80000004`, публикует кольцо, сохраняет pending и пишет `RB_WPTR`. Старый поток в этом кольце также содержит `0x80000004`, но перед ним имеются отдельные CCU timestamps, TLB wait и context-record packets. Совпадение двух PM4 форматов само по себе не связывает цепочки исполнения. [engine_kick](../../a650-v06/src/a650_engine.c#L167) · [Старый поток](../../gpu-stabilize-followup-20261204/kd-dwm-save-20261205d/kd-session/out.log#L181)
- `engine_interrupt` проверяет CP error либо timestamp IRQ и matching fence. Равенство `RB_RPTR` и `RB_WPTR` не используется для завершения DMA. Тест аппаратного мока явно записывает fence и выставляет IRQ, поэтому он проверяет доставку результата при этих входах, а не аппаратное выполнение старого IB. В используемой копии реальный `ElishAcquireA650Port` заканчивается `STATUS_NOT_SUPPORTED` на `platform-power-and-gmu-domain`, до выполнения клиентского IB. [ISR](../../a650-v06/src/a650_engine.c#L218) · [Мок](../../a650-v06/tests/mock_a650_hardware.h#L504) · [Реальный порт](../../a650-v06/src/a650_resource.c#L45)

Доказанной ошибки из старого захвата, воспроизводимой в новом коде, нет. Осталась диагностическая граница между появлением первого IB в CP и видимым post-IB fence. Для различения причин нужны точный payload и наблюдения продвижения/ошибок CP, фактического значения fence и статуса/маски GFX IRQ в одной отправке. Общие сборки и устройство в этом срезе не запускались.

## Офлайн-повтор

Из `C:\elish-pc`:

```powershell
$kd = 'work/tasks/gpu-stabilize-followup-20261204'
$save = "$kd/kd-dwm-save-20261205d"
$etl = 'work/tasks/gpu-nfsu-plan-20261125'
python -B "$kd/read_preempt_capture.py" "$save/kd-session/out.log"
python -B "$kd/read_qdi_context.py" "$save/qdi-ring.bin" --cursor 0xd6748 --token 0x1de8
python -B "$kd/read_preempt_save.py" "$save/ib1-save-before.bin" "$save/ib1-save-after.bin" --gpu-record 0x80004da000 --binding "$save/first-ib-binding.json"
python -B "$etl/read-fence-window-20261204.py" "$etl/elish-REDACTED-185547.etl" '2026-12-04T19:00:08.723263+04:00'
python -B "$etl/read-fence-window-20261204.py" "$etl/elish-nfsu-gpu-20261204.etl" '2026-12-04T19:21:00.964505+04:00'
```
