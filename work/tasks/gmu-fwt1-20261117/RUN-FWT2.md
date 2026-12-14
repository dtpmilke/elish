# FWT2 A/B — корректный повтор FWT1

Вопрос: воспроизводится ли ранний SMMU на исходном p1x или появляется только на p1y-fwt1; если старт проходит, какой ответ даёт счётчик HFI IRQ.

Одна переменная между загрузками: подписанный драйвер p1x `1E2BEA09…` ↔ p1y-fwt1 `E6D9CDD2…`. Автостарт Start=3, UEFI, DisableExternal=4 и пресет одинаковые. Откат p1y→p1x и обратный apply имеют SHA1-гейты.

Проверки перед загрузкой:
- `python C:/elish-pc/tools/check-script.py C:/elish-pc/work/tasks/gmu-fwt1-20261117/preset-fwt2.kd C:/elish-pc/work/tasks/gmu-fwt1-20261117/fwt2-watch.sh C:/elish-pc/work/tasks/gmu-fwt1-20261117/fwt2-smmu-capture.kdc C:/elish-pc/work/tasks/gmu-fwt1-20261117/fwt2-hfi-capture.kdc` → exit 0.
- `powershell ... validate-preset.ps1 -Preset .../preset-fwt2.kd` → `TOTAL commands=27 not_ok=0`.
- Перед каждым arm: DriverStore SHA1 соответствует стороне A/B, Start=4→3, StartOverride absent, DisableExternal=4, потолков нет, AUTOSTART-PENDING корректно взведён.

Наблюдения:
- Контроль старта: QCDX-ENTRY, SA-DDI-RET, POLL-OK, VOTE-D, H-OBS.
- При SMMU-FLT-STOP: автоматический съём полного буфера 0x50, регистров, стека и колец; снять только bu12 и продолжить.
- При HFI-TMO-STOP: штатный съём FWT2 и COUNTER; снять только ba и продолжить.
- Если qcdx выгружен до ловушки: сторож завершается сразу, без ожидания 900 с.

Порядок: служебная загрузка → rollback на p1x → arm → fwt2a; затем служебная загрузка → apply p1y → arm → fwt2b. После каждого: cancel+flush, сохранение артефактов, shutdown→Android. Физическая панель: стол/касание/чёрный экран, если пользователь наблюдает.

Решение: ранний SMMU на обеих сторонах = базовая нестабильность; только на p1y = регрессия FWT1 n=1; HFI на p1y = разбор C1−C0 по исходной таблице FWT1.
