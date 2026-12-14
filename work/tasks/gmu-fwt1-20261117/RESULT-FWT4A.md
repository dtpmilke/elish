# FWT4 A: control, 18.11.2026

Контрольная версия AA747AF83599B2ABF66911606A315A477BC0BDF0 прошла ранний запуск до H-OBS/VOTE-D/POLL-OK и воспроизвела HFI-таймаут. Сняты полные H/очереди/GMU log/кольца; capture ACK и размеры подтверждены. Marker IRQ отсутствует по дизайну.

На съёме H+196c=8, H+1970=4, ожидающий запрос seq4f. Q0 read304/write30c: два непрочитанных GX votes seq4e (BW3/perfff), seq4f (perf9/BWff). Q1 read=write11c, Q2 read=write0. Это поздний захват; называть его первым таймаутом нельзя. Журнал GMU заполнен всеми1024 записями; без producer metadata порядок физического хвоста не объявляется хронологией. Декодеры fwt4a-snapshot.json / fwt4a-journal-decoded.json.

Перед запуском независимые verify_pair/verify_stub PASS, подпись osslsigncode и signature-only diff PASS, на планшете Authenticode Valid; установка при QCDX Stopped/Start4 с резервом p1x. UEFI e3a1ea06, прежний USB-off профиль и DisableExternal4. BootSequence verified, Arm Start3+flush. Preset28/0.

Новый initial-stop кандидат отказал до команд из-за CRLF regex connection. Свежий KD не перезапускали. Ручной recovery проверил текущий wrapper banner/PID и untouched stop, отправил nonce (единственная Force-команда), потребовал ACK+real break; все28 preset-команд подтверждены безForce. Затем отдельный g. Отказ исправлен в изолированном кандидате; regression27helper+8integration PASS.

В процессе загрузки дополнительный BRK на qcdx+78d0: bl подтвердил bp8 disabled и исходную инструкцию stp, сохранён стек FST, затем ContinueAfter. Пауза примерно40сек до первого HFI-съёма является вмешательством, поэтому этот прогон не даёт чистой оценки времени до отказа. Короткое180сек окно закончилось до входа qcdx; наблюдение продолжено с сохранённого cursor той же загрузки без повторногоg. После capture сняты обе остановочные точки12/14, отдельныйg.

Штатный end подтвердил Cancel Start4, FLUSHok, StartOverride absent и shutdown. Выход KD target_lost, Android boot_completed1 подтверждён. Запущена следующая служебная загрузка для rollbackcontrol→p1x и установки journal; это ещё не результат стороныB.

Сырые артефакты: work/runs/fwt4a-20261118-*; полный log и7bin сохранены. Наблюдение физической панели пользователем пока не получено. Новая диагностика пока не измерялась.
