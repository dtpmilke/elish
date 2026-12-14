# E1u — E1t урезан до ≤32 точек, 2026-11-12 03:53–04:10

ESP d495e915… → a229f0b7… (esp-fixed-1112-0352, пользователь), .reboot из kd по «да» пользователя (после 0x124 в E1t). Пресет preset-e1u.kd (26 строк, инлайн-цикл сразу после начальной остановки, rc=0), сообщения о лимите нет. gpu-arm 04:01:02. Сырые: e1u/kd-arm.log.

## Факты (всё пройдено до дисплейного ядра)
[PATCH] → [IDLE-RET] w0=1 → [SKIP-B3] (блок 3 погашен) → [SA-DDI-RET] 0 → [QCR]/[QCR-RET] 0 → [ENUM-RET] 0 (источники 2→1) → [CA]/[INIT] → [CDC] → [TIM]/[TIM-RET]=1 → [ADI] → [DSI-RET]=0 → [MON-RET]=0 → [CVM] (+VIDPN-CHK 1/1) [CVM-RET]=0 → [COD-RET]=0 → [HASH-RET] → [ADI-RET]=0 → **[CDC-RET]=0** → [TIM]/[TIM-RET]=1 (второй, Initialize+0x2258) → **[INIT-RET]=c01e0305** (маркер 0x121b — не информативен).
Т.е. ADAPTER_DISPLAY::CreateDisplayCore и весь VidPN/Monitor-стек созданы; отказ — в хвосте DXGADAPTER::Initialize после второго SetTimings.

## Хвост Initialize (uf: e1p/uf-Initialize.txt, от +0x2258)
IsDxgmms2 → IsFullWDDMAdapter → IsBddFallbackDriver → DXGGLOBAL::SetWarpAdapter → DXGADAPTER::InitializePowerManagement → MOCKDRIVERSTATE::Initialize → DXGADAPTER::InitializeVSyncPhaseState → GetCabcOptionFromRegistry.

## Следующее (E1v)
Зонды возвратов на SetWarpAdapter, InitializePowerManagement, MOCKDRIVERSTATE::Initialize, InitializeVSyncPhaseState (preset-e1v.kd, 25 статических bu).
