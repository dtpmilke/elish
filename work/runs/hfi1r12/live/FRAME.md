# HFI1r12 — один кадр на Adreno 640

Приложение PID 6572 завершило fence 1 и единственный Present с S_OK. В oneframe.log номер принятого кадра вырос с 0 до 1. DXGI вернул для кадра 1 refresh 0x33e8 и sync QPC 0x2b12ca68a.

| Место | Связь с кадром |
|---|---|
| Win32k, событие трассы №9998 | Surface LUID 0x1913ff, BindId 1, PresentCount 1. У приложения SubmitSequence 5. |
| DWM, №10096 | PID 1512, TID 1600 обработал поверхность внутри PROCESS_FRAME №10084–10251. Вложенный SCHEDULE_PRESENT №10126–10244 содержит MPO №10215 и отправку №10228 с SubmitSequence 3647. |
| DxgKrnl, №10271–10272 | Event 386 для sequence 3647 указывает PresentId 0x2b5, слой 0, FlipPresentId 688. Event 259 для той же последовательности указывает allocation 0xffffae0412adc0e0. |
| QCDX, trace.log 8856–8859 | Уникальный запрос с PresentId 0x2b5, той же allocation, source 0 и layer 0. Маршрут ведёт к target 0. Возврат MPO со status 0. |
| QCDX, trace.log 8860–8863 | Вход в MPO IRQ. Один элемент с PresentId 0x2b5 на target 0, layer 0. Вызов dxgkrnl!DxgNotifyInterruptCB с типом 0xa и возврат в драйвер. |
| DxgKrnl, №10283–10284 | Event 17 содержит FrameNumber 13288 и FrameQPCTime 11562428042. Оба значения в точности совпадают с DXGI. Event 273 содержит FlipSubmitSequence 0xe3f00000001 для того же обновления. |

Автоматический frame-result.json оставил разрыв на miniport_plane_for_compositor_output. Связь выше проверена отдельно по SubmitSequence, PresentId, allocation, source и layer и подтверждена номером обновления и QPC. Принадлежность уведомления кадру установлена по элементу уведомления в KD. Поле InterruptTargetPresentId у события 273 равно нулю.

ETL содержит 109928 событий, 508 буферов, EventsLost=0. SHA-256 архивной и зеркальной копий совпадает: 5BFC5E4D5CC49F4CE4F51D95CC2D7BAA11DBB687BF9E042C589D6DF047529FF6. Точки KD меняют тайминги. Результат относится к одной загрузке и одному кадру.
