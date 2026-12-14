# E1o — E1n + тип ребёнка #0 3→2 на возврате QueryChildRelations, 2026-11-12 02:01–02:20

ESP 6e7cfa18… → 02f02b8d… (esp-fixed-1112-0146, пользователь). Пресет preset-e1o.kd. initial-stop снова отдал rc=1 (обёртка держала запрос) — строки отправлены вручную (все rc=0), g. Ранняя точка [DDI-REMOVE] на загрузке остановила цель (dd poi(qcdxkm8250+…) — символ не разрешён, действие оборвалось) — продолжено ручным g. gpu-arm 02:13:13. Сырые: e1o/kd-arm.log.

## Факты
1. [SA-DDI-RET] w0=0 → [QCR] → [QCR-RET] w0=0; массив тот же (#0 тип 3 → записано 2) → **[ENUM-RET] w0=0 — перечисление детей пройдено**, 0x15EE больше нет.
2. [SA-TELEM] x2=**c01e0326**, x3=**3**: FailureReason 3 ставится в DpiFdoStartAdapter сразу после `bl DxgkAddAdapter` с отрицательным статусом (uf: e1k/uf-DpiFdoStartAdapter.txt, +0xb10: WdLog 0x3B87). Т.е. **DxgkAddAdapter(…) вернул c01e0326**.
3. `!error c01e0326` в kd текст не дал (пустая строка). Расшифровка кода — по ntstatus/символам dxgkrnl.
4. QCS/QDD (QueryChildStatus/DeviceDescriptor) не вызывались — адаптер не успел добавиться.

## Состояние
Windows под kd (running), qcdx выгружен, Start=4, DxKMD\VIDEO пуст.

## Следующее
Офлайн: что внутри DxgkAddAdapter возвращает c01e0326 (dxgkrnl.pdb D03842A9…, `uf dxgkrnl!DxgkAddAdapter` в kd; стек к LogAdapterStartTelemetry). Точка bu на DxgkAddAdapter + bp /1 на lr с r w0, затем разбор вложенных вызовов.
