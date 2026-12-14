# Справочник по WDM-драйверам (ARM64, Win11 26100) — оглавление

Основа: официальная документация Microsoft Learn. Где в документации ничего нет — явно помечено "не найдено"/"вывод".

- 00-MUST.md — жёсткие правила (вставлять в промпты целиком)
- 01-irql.md — IRQL, таблица, 0xA/0xD1
- 02-pnp.md — Start/Stop/Remove/Surprise, restart-device
- 03-threads.md — системные потоки, остановка, 0xCE/0x7E
- 04-wait-sync.md — ожидания, мьютексы, dead lock
- 05-registry-file-io.md — реестр, Zw*File, журнал, sleep
- 06-power.md — power-setting callback, Modern Standby, power IRP
- 07-memory.md — пул, MmIsAddressValid, MmMapIoSpaceEx
- 08-seh.md — SEH, что не ловится (0x50, SError/SEA)
- 09-verifier.md — Driver Verifier, SDV/CodeQL, проверка без железа
- 10-diagnostics.md — bugcheck коды, Kernel-Power 41
- 11-checklist.md — чек-лист 28 пунктов

Как использовать:
1. В любой промпт, где агент пишет/меняет драйвер, вставляй 00-MUST.md целиком.
2. Для темы (Start, поток, журнал, MMIO) добавляй соответствующий файл 01–08.
3. После правки прогоняй 11-checklist.md и 09-verifier.md (restart-device циклы).
4. При BSOD сначала открой 10-diagnostics.md, затем файл темы.
5. Проверяй пометки "вывод" и "не найдено": это не цитаты MS, их надо подтверждать экспериментом.
