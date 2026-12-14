# E1w — зонды внутри DXGADAPTER::InitializePowerManagement, 2026-11-12 04:21–04:35

ESP 3caf630b… → 16a93704… (esp-fixed-1112-0418, пользователь). Пресет preset-e1w.kd (21 строка, инлайн). gpu-arm 04:25:02. Сырые: e1w/kd-arm.log, e1w/uf-DispPM.txt.

## Факты
- В InitializePowerManagement: DdiQueryAdapterInfo тип 6 (NUMPOWERCOMPONENTS)=0; тип 7 (POWERCOMPONENTINFO) ×12 = 0 (12 компонентов); тип 9 (POWERCOMPONENTPSTATEINFO) = **c0000002** (допустимо); [RPM-RET]=0; **[DPM-RET]=c01e0305** (ADAPTER_DISPLAY::InitializePowerManagement); [PWR-RET]=[INIT-RET]=c01e0305.
- uf ADAPTER_DISPLAY::InitializePowerManagement (91 строка): для i<[адаптер+0xD88] (число компонентов): если [массив(+0xCF8)+i*0x208+0xD0]==1 (компонент-видеоцель) → VIDPN_MGR::SetTargetPowerComponentIndex(vidpn, w1=[comp+0xD4], w2=i), при <0 — возврат кода. Затем при [this+0x18] бит 6: DmmAreAllVidpnTargetsPowerComponents==0 → маркер 0x114A, возврат литерала. Маркер 0x114A не наблюдали → отказ в цикле.
## Гипотеза
Компонент питания указывает на VidPN-цель, которой нет в нашей урезанной топологии (правки: тип ребёнка 3→2, источников 2→1). Проверка — E1x: дамп таблицы + аргументы/возвраты SetTargetPowerComponentIndex.
