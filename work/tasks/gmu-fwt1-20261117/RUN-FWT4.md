# FWT4 control/journal: проверка входа GMU HFI IRQ

Разрешённая работа продолжена по просьбе пользователя «надо завести». Одна переменная на загрузку: pass-through control либо marker logger. Новый произвольный RAM и периодический wakeup не используются. На каждой стороне одинаковый UEFI e3a1ea06, USB-off профиль, DisableExternal4, автозапуск Start3 и исходный preset-fwt3.

## Проверки до железа

`python logger-review/verify_pair.py` и `python logger-review/verify_stub.py`: PASS. Независимый unsigned ACCEPT logger-review/REPORT.md. Подпись sign-fwt4.sh проверена osslsigncode; prepare_fwt4_signed.py подтвердил checksum/security-directory/append-only изменения и записал FWT4-SIGNED.json. Сервисная установка дополнительно требует Authenticode Valid на планшете.

`powershell -NoProfile -ExecutionPolicy Bypass -File work/tasks/nokd-20261115/validate-preset.ps1 -Preset work/tasks/gmu-fwt1-20261117/preset-fwt3.kd`: ожидается TOTAL commands=28 not_ok=0.

Новый локальный prep-кандидат проверен 23 helper +7 изолированных integration cases; в connected разрешает только .echo nonce после свежего nt!DebugService2 и same session, затем требует реальный status break. Неизменённые инструменты в tools не заменены. run-fwt4-observe.ps1 сначала выполняет Fresh/NoGo prep, затем штатный observer на180сек. При отказе prep g не отправляет.

## Аппаратный порядок

1. Сервисный temporary boot e3a1ea06 без GPU-autostart, проверить whoami/состояние p1x. remote-fwt4.sh control stage: копирование подписанного артефакта и p1x для отката, строгая атомарная замена при QCDX Stopped/Start4/noOverride/noArmed. Ожидается SWITCH_OK Apply и APPLY_VERIFIED.
2. Начать run-fwt4-observe.ps1 -Tag fwt4a-20261118 с новым KD и ожиданием initial stop. remote-fwt4.sh control arm: проверенный bcdedit BootSequence debug entry, сверка readback, Start3+flush, штатный reboot. Дождаться Android boot_completed1, temporary boot e3a1ea06. При фактическом live KD его не перезапускать.
3. Автоматический preset и g; на первом HFI/SMMU захват штатным capture-fwt3 с новым тегом, clear соответствующей точки, отдельный g. Сохранить полный KD log и новые bin из C:/kd/log в work/runs. Физическая панель отдельно по наблюдению пользователя; не выводить её состояние из SSH.
4. Cancel+flush и штатный выход в Android. Сервисный boot → control rollback при остановленной QCDX → p1x Valid Start4 flush → штатный Android. Повторить с journal и тегом fwt4b-20261118.

## Ответ эксперимента

Control: старт/первый сбой и HFI очередь. Journal: сначала подтвердить рабочие marker type21/a48464934 с raw INFO, затем сопоставить последние IRQ и RX seq на первом timeout. Один IRQ может читать несколько сообщений. Нет marker само по себе не доказывает потерю IRQ: учитывать отключение logger, кольцо, остановку всего CM3. Диагностическая метка не является fix; исчезновение сбоя может быть эффектом тайминга. Простой новой независимой heartbeat пока нет.

Logger вызывает MMIO timer/ring-head, BASEPRI, возможный scheduler/PendSV; state сохранён stub, но временное вмешательство остаётся. Не смешивать HFI-остановку с приёмкой восстановления панели. При ранней SMMU-регрессии сохранить и откатить, не накладывать следующий патч.
