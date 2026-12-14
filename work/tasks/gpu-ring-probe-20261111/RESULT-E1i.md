# E1i — E1g + программные точки dxgkrnl (без ba), 2026-11-12 00:11–00:30 (допуск: ESP записан пользователем)

ESP 665568d2… → 9b7493e4… (esp-live/fixed-1112-0011), ESP_WRITE_VERIFIED. Пресет preset-e1i.kd: E1f + bu DpiDxgkDdiAddDevice / DpiDxgkDdiStartDevice / DpiFdoStartAdapterFailed / LogAdapterStartTelemetry / DpiDxgkDdiRemoveDevice (символы dxgkrnl.pdb D03842A9…). Все rc=0. До arm: DisableVideo=1, Start=4. gpu-arm 00:21:53.
Сырые: e1i/kd-arm.log, e1i/e1i-ring.bin (уровень 0, .writemem из действия сработал), e1i/ring.txt (декод, база fffff803cfc90000).

## Факты
1. Точки dxgkrnl работают (на загрузке BasicDisplay: ADD/START/SA-DDI-RET ×3, TELEM ×1). kd не терял связь.
2. При arm: [DDI-ADD] → [DDI-START] → [SA-DDI-RET] **w0=c0000001** → [SA-TELEM] x2=c0000001 x3=1 (FailureReason 1), стек LogAdapterStartTelemetry ← DpiFdoStartAdapter ← DpiFdoStartNonLdaAdapter ← DpiFdoStartAdapterThreadImpl. [DDI-REMOVE] — кольца уже пустые (dd poi ничего). [PATCH] НЕ сработал → hw-init не дошёл до 0x2b4578.
3. Кольцо (новое против E1d): seq78 2bec5c ID 497 — ожидание (blr [0x14a370], объект x19) вернуло 0x102 TIMEOUT, [x19+0x24]=3; seq79 2bdcd0 ID c88 — 0x2be938 (отправка сообщения) неуспех; seq80 2b4e34 ID e91 — **0x2bc680 (старт GMU: регистры +0x1e000/+0x3e000, флаг [ctx+0x1080] бит 0xb) вернул 0** → ветка 0x2b54c8; далее очистка: 188b8 15af×4 (неверный дескриптор), 2b6144 1574, 2b63c4 15da, 9498 27f (код 9c412408, статус e0008000), 2b9664 3452 (e0008000), 2b9ac0 3635; seq93 2acc4c 3e8 (hw-init = 0) → 4bf → 86d c0000001.
4. В E1d тот же участок проходил (после 13d5 сразу 2b558c 1183 → ожидание простоя CP → 446…). Т.е. теперь GMU не отвечает на сообщение.

## Вывод (гипотеза)
Отказ раньше стены E1c: GMU-старт (HFI-сообщение без ответа). Отличия от E1d: DxKMD\VIDEO\DisableVideo=1 и серия жёстких сбросов. E1g (reason 15) тоже с DisableVideo. Контроль: удалить DisableVideo и повторить E1i.

## Состояние
DisableVideo удалён (e1i/reg-remove.txt) 00:3x. Планшет в Windows под kd, qcdx выгружен, Start=4.
