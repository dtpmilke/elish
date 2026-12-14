# r20 — один контроль

19.11.2026, Asia/Dubai. Единственный debug-старт BOOT_SENT 23:30:34. Preset 13/0, текущий подписанный r16. Служебные загрузки использованы для подготовки и возврата r9.

## Результат

Поздний DMA_COMPLETED создан программной обработкой восстановления Windows. В этом запуске первый незавершённый fence равен 16, следующий 17. В событии 540 completed=15/submitted=17. Номера r19 были 17/18.

До ResetEngine коллектор показал аппаратные RPTR=WPTR=0x453, START=16, DONE=15. На входе ResetEngine RAM DONE оставался 15. R20_PRIVATE_RETURN уже дал scratch=16 при неизменном DONE=15. Метка RECOVERY_ADVANCE не возникла, поэтому повышение в этой ветви здесь не наблюдалось. Затем точка сразу после CPU store 2ad514 показала SOURCE=16 и DONE=16. ResetEngine вернул STATUS=0, LastAbortedFenceId=16. Счётчики native completed и notify оставались 15.

Далее R20_SCHED_NOTIFY в том же потоке зафиксировал программный type2, preemption token=1, LastCompletedFenceId=16, node/engine0. Стек ведёт через VidSchiResetEngine и VidSchiCompletePendingCommandInNodeHwQueue. Стек события 177 COMPLETED(16), sequence32, проходит через VidSchiProcessIsrCompletedPacket, VidSchDdiNotifyInterruptWorker, VidSchiCallNotifyInterruptAtISR, KeSynchronizeExecution, DpSynchronizeExecution и тот же CompletePending/ResetEngine. Следующая строка 177 PREEMPTED(17), sequence35, проходит через VidSchiProcessIsrPreemptedPacket из того же синтетического уведомления.

Закрытый ETL разобран с events_lost=0. Сверка event540 и колец выполнена compare.py. Исходные стеки и значения находятся в kd-01/full-kd.log, строки 12412–12461. Доказанное программное завершение относится к r20. Для r19 тот же механизм объясняет сохранённые факты, но прямого стека того прогона нет. Причина первоначального stall и судьба GPU-записи timestamp остаются открытыми.

## Завершение

ETL забран до окончания Windows. Start4/FLUSH/noOverride подтверждены, bl пуст. При завершении debug-загрузки возник 0x116, fatal-съём KD завершён. Выполнен аварийный .reboot, KD перешёл no_debuggee Boot2. После Android выполнена служебная загрузка, QCDX Stopped/Start4/noOverride/noarmed/Guard0 и r16 Valid подтверждены. Задания ETW сняты.

Откат подтвердил SWITCH_OK Mode=Rollback, r9 SHA1 22A1410B97C2FB70F659A4B1CAF1EB24D6A53472, Valid, START=4, FLUSH=ok, затем штатный reboot. Квитанция rollback.txt. Конечное подтверждение Android сохраняется в final-android.txt.

Перед запуском исправлены перепутанные смещения sequence/type в исходном фильтре 177. Исправленный kd-01 проверен CDB. Повторного debug-прогона не было.
`nКонечная проверка 23:43 Dubai: ELISH_SERIAL ANDROID_BOOT_COMPLETED=1, KD no_debuggee Boot2/HeldRequest=false/blocked-request отсутствует.
