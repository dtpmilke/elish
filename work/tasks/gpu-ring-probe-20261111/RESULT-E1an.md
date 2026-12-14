# E1an (2026-11-12 14:30–14:55) — повтор E1al (preset-e1al.kd) через tools/boot/debug-cycle.sh (цикл с гейтами прошёл целиком)
- Все точки взвелись ([PATCH], [IDLE-RET], [SKIP-B3], FIX-IDX 182, FIXED), StartDevice штатно, perf-BSOD нет.
- Итог: **BSOD 0x116 VIDEO_TDR_FAILURE** (Arg1 TDR_RECOVERY_CONTEXT ffff838cdf7da010; Arg2 = qcdxkm8250+0x154d0 — «ответственный модуль», начало функции qcdx (prologue stp x19..); Arg3 0; Arg4 0xd). Модуль qcdxkm8250 база fffff801ca140000. Нет deadlock win32k (в E1al он был — недетерминированно).
- Значение: dxgkrnl сам обнаружил зависание GPU-движка (TDR) — т.е. дошли до отправки работы на GPU/опроса движка, и fence не продвинулся. Это следующая стена №10: исполнение команд GPU (CP/ringbuffer/fence/прерывание GFX SPI 300 GSIV 0x14C).
- Нужно: разобрать qcdx 0x154d0 (какой DDI: ResetFromTimeout/QueryEngineStatus/…), состояние колец GPU и CP после старта (ring dump), доходит ли GFX_INTERRUPT.
