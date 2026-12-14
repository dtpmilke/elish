# E1m — E1l + дамп аргументов QueryChildRelations и ветки отказа EnumChild, 2026-11-12 01:26–01:35

ESP f9c624d8… → 573f5e0f… (esp-fixed-1112-0122, пользователь). Пресет preset-e1m.kd; все rc=0. gpu-arm 01:31:04. Сырые: e1m/kd-arm.log, e1m/gpu-arm.txt.

## Факты
1. Цепочка как в E1l: [PATCH] → [IDLE-RET] w0=1 → [SKIP-B3] → [SA-DDI-RET] w0=0 → [QCR] → [QCR-RET] w0=0 → **[ENUM-FAIL] w19=c00000bb, [x22] (код строки WdLog)=0x15EE, [x20+0xa90] (число детей)=3**.
2. Дамп на QCR-RET снят с x1 (это не массив: 0x240, 0x11007 … указатели — структура интерфейса). Массив детей — **x2** (DpiFdoEnumChildDevices: QCR(x0=ctx, x1=[x20+0x30], x2=массив(alloc), w3=count*4)).
3. Разбор uf (e1l2/uf-EnumChild.txt): 0x15EE пишется на +0x574 после WdLogSingleEntry2(ChildUid текущего, ChildUid ранее найденного). Условие входа: запись [x21+0]==1 (видеовыход), [x21+4]=технология выхода tech; IsInternalVideoOutput(tech)==0 && tech==6 (LVDS) и w24 != -1 (уже найдена одна такая запись) → **дублирование «внутренней панели»**. Т.е. qcdx отдаёт ≥2 из 3 детей с технологией LVDS (6).

## Вывод (гипотеза)
Отказ — не железо, а содержимое списка детей: dxgkrnl допускает один внутренний выход LVDS, qcdx отдаёт больше. Нужны сами записи (tech/ChildUid), затем — что qcdx берёт за основу (DSI0/DSI1/DP?). Реестр/ACPI-конфигурация qcdx или правка в памяти (x2 на QCR-RET) — после дампа.
Запись ребёнка: 0x1c байт — [0]=ChildDeviceType, [4]=tech(?), [0x10]=статус/тип, [0x18]=ChildUid.

## Состояние
Windows под kd, qcdx выгружен, Start=4, DxKMD\VIDEO пуст.
E1n: preset-e1n.kd = E1m с дампом x2 (0x16 dwords = 3 записи) на QCR-RET.
