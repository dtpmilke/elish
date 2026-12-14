# Аппаратный прогон r11

Одна отправка из PID 5696, TID 4408, swapchain 0x176f41f1520. Проба выбрала аппаратный Qualcomm Adreno. Дисковая запись frame.etl содержит 22 135 событий в 116 буферах. tracerpt сообщил 0 потерянных событий и предупреждение о несовпадении части схем. Запись оборвалась при аварии. SHA-256 исходного ETL — DCF28B0CEF821C0449A3C380BAB03AC62B50C4CCF3E940015C873A8F1031F1AC.

| Стадия | Наблюдение |
| --- | --- |
| Завершение очистки back buffer | После Signal и Flush приложение прочитало у ID3D11Fence значение 1 до вызова Present. |
| Отправка | DXGI 42 и 43, записи 5085 и 5097 в disk-frame.xml. PID, swapchain и S_OK совпадают с oneframe.log. GetLastPresentCount вырос с 0 до 1. |
| Пакет present | Записи 5088, 5090 и 5092. Контекст 0xffff8b832c5afde0, SubmitSequence 5, тип 7. Начало и завершение относятся к pQueuePacket 0xffffb0022a83d010. При завершении bTimeouted=false и bPreempted=false. |
| Подтверждение показа | После первого DXGI_ERROR_FRAME_STATISTICS_DISJOINT статистика вернула S_OK с PresentCount=0. За восемь секунд приложение не получило статистику с PresentCount=1. Связанных с этим кадром событий MMIOFlip или sync DPC декодер не обнаружил. |

До запуска пробы поток cdd!PresentWorkerThread ждал освобождения DMA-буфера. Проба завершилась с кодом 2. При последующем 0x116 планировщик находился в VidSchiCheckHwProgress. Стек не связывает аварию с пакетом 5. Для локализации остаётся участок от завершения обработки present-пакета до подтверждения показа.
