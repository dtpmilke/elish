# Почему r9 не завершил запрос питания D3

Снимок снят с остановленной Windows после 0x9F/3, BootId 1. Владелец подтверждён тремя значениями на одной остановке. Указатель DXGADAPTER+0x90 равен ffff9402f1b74080, тот же ETHREAD записан в +0xca0, а !locks для ресурса [DXGADAPTER+0xa8] указывает этот поток как единственного эксклюзивного владельца. Адрес DXGADAPTER ffff9402f1798000, адрес ERESOURCE ffff9402ef7a6f90.

| Поток | Ожидание при bugcheck | Причина |
|---|---|---|
| ffff9402f1b74080, System, TdrResetFromTimeoutWorkItem | Timer2SynchronizationObject ffff9402f26dd610 | В DdiResetFromTimeout драйвер QCDX повторно опрашивает DSI1. В кадре +0x105818 указаны порт 1, маска 1 и интервал 16 мс. Переход к задержке выполняется после неуспешной проверки класса DMA_DONE. В кадре +0xf4154 handle 0x10101, локальный счётчик по fffff2099f4e8a58 равен 0xfffff123, флаги запуска 0x10. |
| ffff9402f161f080, DpiPowerArbiterThread | NotificationEvent ffff9402f1798030, SignalState 0 | DXGADAPTER::AcquireCoreSync ждёт событие адаптера +0x30 до захвата ресурса. DXGADAPTER::Reset сбрасывает событие и в нормальном ходе выставляет его вновь после возврата из минипорта и освобождения ресурса. Во время снимка Reset остаётся в PrepareToReset. |
| ffff9402f5f9a080, PopIrpWorker | SynchronizationEvent fffff2099ffde9e0, SignalState 0 | DpiRequestIoPowerState поставил работу в очередь арбитра и ждёт завершения. Со стека QCDX остался незавершённым IRP_MN_SET_POWER ffff9402f147fba0. Этот же адрес указан в четвёртом аргументе bugcheck. |

Первоначальный дисплейный поток ffff9402f1436080 до этой аварии покинул ожидание драйверного KEVENT; запись счётчика тогда относилась к адресу fffff2099c807dc8. Счётчик потока TDR находится в другом кадре. Большое значение согласуется с переходом 32-битного счётчика через ноль в известной ветви проверки старого значения. По аварийному снимку виден результат, а момент перехода и история бита DONE при исходном запуске отсутствуют.

Основные исходные данные: locks-ffff9402ef7a6f90-d3b4e9.txt, thread-ffff9402f1b74080-16-146f22.txt, frame-r-4-809d58.txt, frame-r-5-84c861.txt, frame-r-6-04eb58.txt, dq-fffff2099f4e8a50-L12-bf3b3f.txt, thread-ffff9402f161f080-16-8f1616.txt, thread-ffff9402f5f9a080-16-1dfa4e.txt, irp-ffff9402f147fba0-38e0b3.txt, bugcheck-ecce44.txt и DXG-RESET-CODE.md. Команды и квитанции сохранены рядом с полными ответами. Ядро оставлено на исходной аварийной остановке.
