# HFI1r2, 18 ноября 2026

Одна отладочная загрузка. Preset принят 3/0. Исправленный bootstrap подтвердил EXTENSION_LOADED на entry QCDX. На первом inspect DLL вернула ReadVirtual failed/unmapped, HRESULT 0x8007001e, mutation=none. ID17 не устанавливался. Попаданий и файлов захвата нет.

При дополнительном чтении в том же break первый DWORD заголовка модуля был доступен (00905a4d), а DWORD инструкции module+0x2bec5c по адресу fffff8002022ec5c дал ????????. Конкретный адрес отказавшего внутреннего ReadVirtual DLL не записала. Список точек bl пуст. Сохранены native-inspect.json, final-breakpoints.json и entry-to-return.log.

На хосте первоначальное ожидание wrapper прервалось при замене status.json. Позднее скрипт прочитал промежуточный prep-report до ready_no_go. Обе проверки восстановлены в этой же попытке. Arm и отладочная загрузка выполнены по одному разу.

Возврат подтверждён. Start=4, flush ok, StartOverride и armed отсутствуют. Перед завершением QCDX Running. Штатный shutdown в 22:25:31 по Дубаю. KD no_debuggee BootId 2, HeldRequest false. Для Android ELISH_SERIAL получено sys.boot_completed=1.
