# E1ap (2026-11-12 ~21:05): p1d в DriverStore (sha1 8e7efe4d…, подпись Valid), образ pep12c, preset-e1ap (без ed 0x2b4588), один gpu-arm
- Установка: work/dev/p1d/apply-p1d.ps1 (бэкап p1c на планшете C:\elish\gpu\backup\p1d-20261112210331\). Подписанный файл work/dev/signed/qcdxkm8250-s4a-p1d.sys, скрипт sign-p1d.sh.
- Подтверждено: [PATCH] показал 0x2b4588 = aa0103e0 (из драйвера, не из kd). Cave исполняется: IDLE-RET #1 w0=1 lr=qcdx+0x355734 (ожидание ME_INIT внутри cave — ок), IDLE-RET #2 w0=0 lr=qcdx+0x3557a4 — ТАЙМАУТ ожидания после SET_SECURE_MODE(0) (2 слова, без WFI).
- Итог: StartDevice = c0000001 (SA-DDI-RET), Code 43 как до p1c-правок; BSOD нет, цель жива под kd (running). Лог E1ap-p1d-arm.log, кольцо /c/kd/log/e1ad-ring.bin.
- Вывод [факт]: CP исполняет ME_INIT, но НЕ забирает SET_SECURE_MODE(0) (RPTR не доходит до WPTR) даже без WFI ⇒ дело не в WFI. [гипотеза] CP в иной стадии secure/ZAP: порядок ZAP (в qcdx ДО старта CP; kgsl — ПОСЛЕ ME_INIT при работающем CP) или SECURE_MODE вообще не должен идти этим путём/не нужен до рендера.
- Предыдущий прогон pep12c (без SECURE_MODE) дошёл до рендера и HANG_DETECT; теперь старт валится раньше. Откат p1d → p1c: apply с обратными хешами (backup в C:\elish\gpu\backup\p1d-20261112210331\qcdxkm8250.prev.52AD1A14.sys).

## Уточнение по кольцу (после совета Fable)
- Кольцо сохранено: work/tasks/gpu-ring-probe-20261111/E1ap-ring.bin. Единственная запись таймаута ожидания: seq=83 callerRVA=qcdx+0x1d19c ERR=0x1e72 args=0x800005 → RBBM_STATUS=0x00800005 — ТА ЖЕ подпись, что в прогоне p1c с WFI (RESULT.md 11.11). IDLE-RET в логе 2 (не 3).
- Корректировка: «CP не забирает пакет» НЕ измерено. Измерено: RBBM_STATUS одинаков (0x800005) с WFI и без ⇒ WFI ни при чём; различить «RPTR не сдвинулся» / «CP встал внутри SET_SECURE_MODE» кольцо не позволяет (RPTR/WPTR на таймауте не логируются).
- Идёт офлайн-разбор ZAP/биты 13-14/Linux a6xx_hw_init: work/tasks/gpu-zap-secure-20261112/SCOUT.md.
