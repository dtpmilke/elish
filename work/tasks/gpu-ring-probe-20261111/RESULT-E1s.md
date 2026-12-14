# E1s — зонды шагов VIDPN_MGR ctor + маркер, 2026-11-12 03:06–03:25

ESP 9964f320… → f423bc83… (esp-fixed-1112-0303, пользователь). Пресет preset-e1s.kd (32 строки). gpu-arm 03:20:06. Сырые: e1s/kd-arm.log.
Грабли отправки пресета: initial-stop.sh и скрипт e1r/send-preset.sh (как фоновая задача) дают rc=1 на всех строках; одиночные вызовы и инлайн-цикл прямо в вызове Bash (`</dev/null`, без probe) работают. `$$><файл` обёртка блокирует (rejected before sending) — не обходил.

## Факты
1. V1/V2/V3 (шаги ctor VIDPN_MGR после проверки) → 0, [VIDPN-CHK] 1/1 пройдена.
2. [INIT-RET] w0=**c01e0305** (тот же), маркер последней отказной строки = 0x121b (три места в dxgkrnl: реестр +0x00e2f40 и два в PAGE 0x2218d0/0x2836d0; нефатально/неоднозначно).
3. DXGADAPTER::Initialize → вызывает ADAPTER_DISPLAY::CreateDisplayCore (uf: e1s/uf-CreateDisplayCore.txt) → ADAPTER_DISPLAY::Initialize (uf: e1s/uf-AdDispInit.txt; callees: CreateVidPnMgr, MonitorCreateMonitorManager, DxgkpCreateDodPresent, DISPLAY_SOURCE::Initialize, CreateOutputDuplManager×2, DXGADAPTERSOURCEHASH::AddEntry) и DriverSupportSetTimingsFromVidPn.

## Следующее (E1t)
Зонды возвратов на перечисленных функциях (preset-e1t.kd).
