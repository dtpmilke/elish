# P3 (nvtbb-d0fix dfe249fa) — тест сна 2026-11-05 09:43–09:57 (под kd, на питании от ПК)
- Сон: 3 сеанса MS (30 с, 87 с, 684 с), без BSOD/41/WHEA; тач после пробуждения ОК; bad/badrun = 0.
- Парковки нет: строки `d0: poll parked` есть в .sys (NVT_FIX_D0 вкл), но в логе ни одной → D0Exit фильтру ROOT\NVTBB в MS не приходит. Во сне 15 перезапусков прошивки (FD/FE) → опрос шёл.
- sleepstudy 435.5 (684 с): DRIPS 0%, LowPowerStateTime 0; Resiliency 99.1%; TopBlocker: Non-DRIPS Idle Time 57% (394 с), DHCP activator 22% (DHCPv4Init 148 с), CPU C0 non-attributed 19%; Devices/PepPreVetoes/SocSubsystems пусто; **IsDebuggerEnabled=1**.
- Выводы: 1) P3 по D0 не работает в нашем стеке → P3b: парковка по GUID_CONSOLE_DISPLAY_STATE. 2) DRIPS мерить только с debug off (запись по умолчанию после разделения BCD). 3) Пустые PepPreVetoes — PEP не отчитывается о вето; к qcpep/DRIPS вернуться после замера без kd.
Сырьё: sleep-raw.txt, sleepstudy.xml, kd-out.log (здесь же).
