# CPCTRL1 — ранний отказ startup, Android восстановлен

18.11.2026, Asia/Dubai. Выполнен ровно один контрольный debug-прогон cpctrl1-20261118. Драйвер/firmware/UEFI/функциональные настройки не менялись. Исправленный host helper8 b8c0f1fbd3f89d16cf7bdcc85a220b0136289d8d4246f687540479a24aebef38; независимая локальная проверка всех45 хешей manifest без расхождений. Субагент читал только локально скопированные артефакты, root единолично вёл устройство/KD.

## Наблюдения

- Служебная временная загрузка20:27:31, strict gate: p1x1E2BEA090AA2BFAA3925CDAAE9D50B048A19B931/Valid/Stopped/Start4, noOverride/noarmed/Guard0, Windows26100.4349. Пользователь подтвердил рабочий стол Windows в служебной загрузке.
- Arm20:31:13 Start3/flush и BCD readback; Android boot_completed1, temporary boot20:32:06 (53с). Preset30accepted/0rejected/ready_no_go, отдельный g20:32:33, Boot1.
- QCDX entry достигнут; первый SA-DDI-RET C0000001, qcdx выгрузился. HANG/SMMU source epoch не возник; CP Install НЕ вызывался, bp16 никогда не устанавливался, CP snapshot отсутствует. Это недостигнутая стадия контроля, не отказ исправленного CP fingerprint.
- Сохранённый L0 содержит46 записей seq6..124 с монотонными timestamps. seq76 ID497/LR2bec5c/waiter3 → c88 → e91 →3299(slot0) →86d/998 C0000001. Сравнение с прошлым H8 подтверждает тот же startup GX-vote wait rejection; успешный H7 совпадает по первым18 записям, затем расходится.
- Между entry interrupt-time06230886 и failed-SA1f605996 около42.345с. Внутренний helper HFI вернул STATUS_TIMEOUT102; reply/queue перед cleanup не сняты, missing ACK и late/error ACK не различены.

## Замечание о таймерах и триггерах

Пользователь отметил, что Windows долго грузится, а затем виден timeout/reboot. Observer действительно отсчитывает600с от initial g, включая загрузку Windows; это отдельный недостаток организации окна наблюдения. В этом прогоне observer не достиг своего timeout: CPU продолжал загрузку, а QCDX уже вернул собственную ошибку и выгрузился. CP90с не запускался, поскольку Install не достигнут.

Observer сам не вызывает reboot. Здесь root завершил контроль через remote-early1.sh end после подтверждённого unload, без повторного прогона. Существующий watchdog по локальному исходнику связывает rollback с armed возрастом>10мин; arm удаляет старые armed/gpu-ok и не создаёт armed. Живой watchdog log не собран, поэтому фактический запуск его кода не утверждается. Сохранённая 42-секундная startup-ошибка не является доказательством срабатывания его десятиминутного условия. Следующую диагностику следует планировать на первый failed HFI wait до cleanup, а окно observer отделить от времени загрузки; в этой задаче новых probes/правок/прогонов нет.

## Завершение

Первый cancel SSH timeout при продолжающейся загрузке. Root дождался SSH той же загрузки. Break подтверждён20:38; bl до очистки не содержит16; bc * с ACK20:38:38, затем отдельный g20:38:53. End подтвердил CANCEL Start4 20:40:13, FLUSHok/noOverride20:40:14 и штатный shutdown. Raw KD фиксирует Shutdown occurred20:40:25, target_lost→Boot2. Android ELISH_SERIAL boot_completed1 подтверждён20:40:54; финальный KDno_debuggee Boot2, no blocked-request. Аварийный reset не применялся. Runner завершился с исключением target_lost/no_debuggee после намеренного штатного окончания — это не новый сбой GPU и не timeout capture.

Итог: контроль ограничен ранним startup failure; исправленный CP observer на устройстве по-прежнему не проверен. Планшет возвращён в Android, новых прогонов не разрешалось и не выполнялось.

Артефакты: work/runs/cpctrl1-20261118-* (service/state/arm/boot/prep, startup L0/KD, clear/continue, end/Android/final KD/status). Независимый decode: native-wddm-review/cpctrl1-start-failed-analysis.json. Startup L0 SHA256 e33cf0af8f467db16914e7a13de793b059b79a4607461980d662bc170d9448f3.
