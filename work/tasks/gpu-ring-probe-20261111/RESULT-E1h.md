# E1h — E1g + ловушки на загрузку qcdx, 2026-11-11 23:52 – 2026-11-12 00:20 (допуск «го»)

ESP fb1a70e3… → b86efa66… (esp-live/fixed-1111-2352; запись выполнил пользователь вручную — авто-режим отказал), ESP_WRITE_VERIFIED. Пресет preset-e1h.kd = E1f + bu dxgkrnl!DpiFdoStartAdapter + `sxe ld:qcdxkm8250.sys`; все rc=0, g 00:00:26.
До arm: QCDX Start=4, DxKMD\VIDEO\DisableVideo=1 сохранился после жёсткого сброса E1g, p1c sha1 52AD1A14.

## Факты
1. gpu-arm ~00:05; kd встал на nt!DebugService2+0x8 (событие загрузки) — имя модуля kd НЕ печатает → onload-watch.sh (ждал «ModLoad»/«load module») не сработал. `lm m qcdx*`: qcdxkm8250 fffff802`903e0000 (deferred) — подтверждено.
2. Первая же команда `ba e4 qcdxkm8250+0x269f30` → «transport connection … seems lost», бесконечные повторы. Ни одна ловушка не встала. Цель зависла в остановке; пользователь сделал жёсткий сброс → Android.
3. kd-обёртка жива (state break, transport lost) — перезапуск только в no_debuggee.

## Вывод
- `ba e4` из остановки на загрузке модуля роняет транспорт kdnet на этом планшете (или совпадение с зависанием цели — не разделено). Больше не использовать ba в этих прогонах.
- Детектор загрузки: искать саму остановку `nt!DebugService2` после оффсета, а не имя модуля.
- E1g→E1h: вопрос FailureReason=15 остаётся открытым.

## Состояние
Android. Реестр Windows: QCDX Start=4, DxKMD\VIDEO\DisableVideo=1.
