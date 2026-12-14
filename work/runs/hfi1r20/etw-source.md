# Источник поздних DMA-событий r19

На первой остановке завершённый fence равен 16 в QCDX и в событии 540 Windows. Последний вернувшийся до остановки вызов DxgkCbNotifyInterrupt также сообщил 16. В двух снимках кольца QCDX учтены все 35 записей notify. После первой остановки идут завершения 19–36 и уведомление о вытеснении fence 2 с last_completed=36, а уведомлений о завершении 17 и вытеснении 18 в этом окне нет.

Windows записала DMA_COMPLETED 17 / SubmitSequence 31 через 382,2675 мс и DMA_PREEMPTED 18 / SubmitSequence 34 через 382,2715 мс. Оба события пришли из того же потока TID 1000, что и TDR, после VidSchMarkDeviceAsError и 19 переходов объектов синхронизации в постоянно сигнальное состояние. Это согласуется с внутренним завершением при восстановлении. Точная ветка для этих двух записей требует стека.

| Точка в dxgmms2 | Наблюдение |
| --- | --- |
| 0x11678 | Выход #177 версии 1 в EtwWriteTransfer. EVENT_DESCRIPTOR лежит на 0x57df8, w3=10, x4=sp+0x20. Контекст poi(sp+0x10), fence poi(sp+0x18), queue dwo(sp+4), тип прерывания dwo(sp+8). |
| 0x2054c | Единственная прямая ссылка на эту обёртку в проверенном образе. Вызов из VidSchiProfilePerformanceTick. |
| 0x4a710–0x4a718, 0x4a76c–0x4a770 | VidSchiCompletePendingCommandInNodeHwQueue формирует синтетический пакет уведомления о вытеснении или завершении на стеке. |
| 0x4a7f0 → 0x4a160 → 0x4a1e4 | DpSynchronizeExecution вызывает VidSchiCallNotifyInterruptAtISR, который передаёт синтетический пакет в VidSchDdiNotifyInterruptWorker. |
| 0x3ec30, 0x4a510 | Вызовы заполнения этого пакета из VidSchiResetEngine и VidSchiCompleteAllPendingCommand. Последний вызывается из VidSchiReportHwHang на 0x3301c. |

[Воспроизводимая сверка ETW и колец](etw_replay.py) · [Результат и сигнатуры образа](etw-r19.json)
