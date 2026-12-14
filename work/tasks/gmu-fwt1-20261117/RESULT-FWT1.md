# FWT1 — результат повтора (2026-11-17, 22:03–22:34)

## Итог

Ответ на вопрос эксперимента **не получен**: `qcdx` вошёл в DriverEntry, но не дошёл до `[VOTE-D]`/`[H-OBS]`; ловушка `[HFI-TMO-STOP]` не сработала за 900 с. Поэтому дельту счётчика HFI IRQ измерить было нечего, врезку этот прогон не проверяет.

Первый StartAdapter завершился `w0=c0000001` после `[SMMU-FLT]`; последующие StartAdapter вернули `w0=0`, после чего `qcdx` выгрузился. Сохранённое командное кольцо не содержит батчей (`COND_EXEC`: 0), поэтому декодировать исполнение GPU по нему нельзя.

## Ход

- Служебная загрузка `fwt1svc`: CYCLE_READY_FOR_ARM, SSH `192.0.2.1`; Start=4, StartOverride absent, DisableExternal=4, потолков нет.
- SHA1 DriverStore подтверждён: `E6D9CDD2F7D80734D34A5A213F3636D38D368A72` (p1y-fwt1).
- Первый запуск `fwt1` остановлен до обращения к загрузке: autostart-cycle искал пресет в `work/tasks/autostart-20261116/`, а не в папке FWT1. Пресет скопирован в ожидаемое место; повтор с новым тегом `fwt1b`.
- `fwt1b`: пресет отправлен, `[QCDX-ENTRY]` получен; `[VOTE-D]`, `[H-OBS]`, `[ANCHOR-*]`, `[COUNTER*]`, `[HFI-TMO-STOP]` отсутствуют.
- `[SMMU-FLT]`: w10=0x402, x19=0xc000; сырой буфер в `fwt1b-kd-full.log:3929-3937`.
- StartAdapter: `c0000001`, затем `0`, `0`; далее unload qcdx.
- SSH поднялся (t+180 с); cancel подтверждён 22:29:09: Start=4, flush ok, StartOverride absent, маркер AUTOSTART-PENDING снят.
- FW gate: SOID 0x164, DM0H True.
- Сохранены `work/runs/fwt1b-kd-full.log`, `fwt1b-ring-sa.bin`, `fwt1b-ring-decode.txt`, `fwt1b-markers.txt`, логи cycle/prep/fw.
- Чистый shutdown отправлен; Android `sys.boot_completed=1`.

## Состояние после

Планшет: Android. В Windows остаётся p1y-fwt1 `E6D9CDD2…`, Start=4, маркера автостарта нет. Откат на p1x не выполнялся: отказ произошёл до исследуемого HFI-пути и не доказывает вину врезки.

Наблюдение физической панели от пользователя не получено.

## Следующий шаг

Не повторять тот же прогон вслепую. Сначала разобрать ранний SMMU/неуспешный StartAdapter и причину позднего старта qcdx; для FWT1 нужен прогон, где подтверждены `[VOTE-D]` и установка HFI-ловушки.
