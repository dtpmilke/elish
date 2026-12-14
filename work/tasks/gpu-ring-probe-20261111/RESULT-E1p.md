# E1p — зонды в DXGGLOBAL::CreateAdapter, 2026-11-12 02:23–02:45

ESP 79ceba69… → 2f2eff8b… (esp-fixed-1112-0219, пользователь). Пресет preset-e1p.kd (28 строк, отправлены вручную — initial-stop снова rc=1; ранняя точка DDI-REMOVE обёрнута в .catch — загрузка не встала). gpu-arm 02:30:40. Сырые: e1p/kd-arm.log, e1p/uf-Initialize.txt; dxgk/bin/dxgkrnl.sys (копия с планшета, sha1 f19cbdfb…), dxgk/bin/dxgkrnl.disasm.txt.

## Факты
1. [CA] → [INIT] → 14 вызовов DdiQueryAdapterInfo (типы 1, 0xf, **0x2f→c000000d**, 0xd, 0xe×3, 0x1a, 0x1b, 0xb×2, 0xa, 0x10; остальные w0=0) → **[INIT-RET] w0=c01e0326** — `DXGADAPTER::Initialize` возвращает c01e0326.
2. Единственное место в dxgkrnl, где строится c01e0326 — **VIDPN_MGR::VIDPN_MGR** (dxgkrnl+0x214420, литерал на +0x214fb8, использование +0x21497c). Путь: +0x214944 `cmp x8,x9` (x9=[[x19+0x70]+0x28], x8=[[x19+0x78]+0x28]); при x8<x9 → WdLog(x8-значение, x9-значение), маркер 0x185, возврат c01e0326. x19 — this VIDPN_MGR; два объекта [x19+0x70/0x78] — вероятно число источников/целей VidPN.
3. Глобальный маркер последней отказной строки dxgkrnl = dxgkrnl!DpiFdoEnumChildDevices-0x12dda8+0x398; после отказа читалось 0x594 (перезаписан очисткой).

## Следующее (E1q)
Точка bu dxgkrnl+0x214944: x8/x9/x19 + [x19+0x70..0x78]; на DRIVERCAPS (тип 1) дамп выходных данных qcdx.
