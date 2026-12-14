# E1av (2026-11-13 ~11:07): p1g (e0fd1bdd: p1c + 0x2b42a4 CP_CHICKEN_DBG=0) + preset-e1au (урезанный) + образ pep12c; один gpu-arm
- Цикл: debug-cycle.sh (гейты ОК, SSH_UP 192.0.2.1 t+144s), fw.ps1: SOID=0x164, STNX DM0H True/XMPC False. Лог: E1av-arm.log, цикл work/runs/debug-cycle-e1av.log, ssh work/runs/gpu-arm-e1av-ssh.log.
- **НАБЛЮДАЛИ:** [AUTH-ZAP..B518] как в E1au; единственный [IDLE-RET] w0=00000001 (в E1au было 0 → зависание SET_SECURE_MODE 0); [SA-DDI-RET] w0=0 → qcdx StartDevice = 0 БЕЗ [RING]. Выход CP из secure-режима с p1g ПРОШЁЛ (первое за все прогоны с mode 0). Затем [DDI-REMOVE], BSOD нет, Windows жив.
- Итог на планшете: GPU0 Status=Error, CM_PROB_FAILED_POST_START (код 43), ProblemStatus 0; QCDX Start=4 (gpu-arm вернул), armed-файл есть.
- Причина Code 43 (ГИПОТЕЗА): preset-e1au урезан — в нём нет QCR-правки (ed child-type 1/5 в QueryChildRelations), ENUM-RET, FIX-IDX и RPM-зондов, которые были в e1aq; пост-старт dxgkrnl (дети/топология) без них падает. Не доказано: сначала повторить с полным пресетом.
- Вывод по CP_CHICKEN_DBG: IDLE-RET 0→1 вызван p1g (единственная разница драйвера; пресет e1au не менял 0x2b4584). Одна загрузка — повтор желателен, но направление подтверждено.
- Следующее: preset-e1av.kd (= e1aq без SECURE_MODE 1, 19 точек) на p1g, один gpu-arm: ждём [IDLE-RET]=1, StartDevice=0, пост-старт до D3D11, затем рендер → HANG_DETECT или успех.
