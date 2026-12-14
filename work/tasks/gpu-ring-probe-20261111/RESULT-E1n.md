# E1n — дамп массива детей QueryChildRelations (x2), 2026-11-12 01:35–01:47

ESP e304843b… → d4a3d7b4… (esp-fixed-1112-0133, пользователь). Пресет preset-e1n.kd, все rc=0. gpu-arm 01:43:27. Сырые: e1n/kd-arm.log.

## Факты
Массив детей на возврате QCR (3 записи по 0x1c, [0]=тип, [4]=tech, [0x10]=HPD, [0x18]=ChildUid):
- #0: тип **3** (IndirectDisplayDevice), tech 0x80000000 (INTERNAL), [0x10]=4, ChildUid **0**
- #1: тип **1** (VideoOutput), tech 0x80000000 (INTERNAL), [0x10]=4, ChildUid **1**
- #2: тип 2 (Other), tech 0, [0x10]=1, ChildUid **0x8000**
[ENUM-FAIL] w19=c00000bb, код строки 0x15EE, детей 3.

## Разбор (uf EnumChild, e1l2/uf-EnumChild.txt)
- Тип 3 → +0x39c → … +0x4a4: при [x21+0x10]∈{4,1} и w24==-1 → w24=индекс (запомнена «внутренняя панель»). Это #0.
- Тип 1 + IsInternalVideoOutput(tech) → +0x2a0: `cmn w24,#1; bne +0x574` → w24≠-1 (после #0) → WdLog(ChildUid #1, ChildUid #0) → **0x15EE, c00000bb**.
- Тип 2 пропускается (+0x4bc cmp #2 → +0x508).
Итог: dxgkrnl не допускает одновременно внутренние indirect-панель (тип 3) и video-output (тип 1).

## Следующее
E1o: на возврате QCR менять тип #0 с 3 на 2 (dxgkrnl пропустит) — диагностическая правка в памяти; плюс точки QueryChildStatus/QueryDeviceDescriptor. Причину, почему qcdx отдаёт тип 3, найти офлайн (qcdx 0x50d0 → 0x5350 / 0x88e8).
