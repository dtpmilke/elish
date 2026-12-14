# E1q — снятие счётчиков VIDPN_MGR и DRIVERCAPS, 2026-11-12 02:38–02:55

ESP 7da62d4e… → efbbbc98… (esp-fixed-1112-0236, пользователь). Пресет preset-e1q.kd (29 строк вручную). gpu-arm 02:47:56. Сырые: e1q/kd-arm.log.
Пользователь: слышен звук Windows, картинка на спиннере (дисплей без qcdx не отрисовывается; система жива, SSH работал).

## Факты
1. [VIDPN-CHK] (dxgkrnl+0x214944, VIDPN_MGR::VIDPN_MGR): **x8=1, x9=2** → x8<x9 → c01e0326, [INIT-RET]/[CA-RET] c01e0326. Объекты: [x19+0x70] — набор источников (alloc 0x70), [x19+0x78] — набор целей (alloc 0x80); проверка «целей ≥ источников».
2. Источники = NumberOfVideoPresentSources из qcdx StartDevice (=2, хранится в fdo+0xA94 после DpiFdoStartAdapter), цели = видеовыходы из списка детей. После правки E1o (тип #0 3→2) целей стало 1.
3. DRIVERCAPS qcdx снят (e1q/kd-arm.log), нулевой в основном, VidPnSourceCount в нём нет.

## Следующее (E1r)
ENUM-RET: при w0==0 записать [x19+0xA94]=1 (источников 1 при 1 цели). preset-e1r.kd.
