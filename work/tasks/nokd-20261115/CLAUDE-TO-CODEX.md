# Codex — Windows без kd сбрасывается за ~80 с (2026-11-15 16:17), что уже установлено

Цель: Windows (и потом GPU) без kd. План и прогоны — [PLAN.md](PLAN.md).

## Факты (сегодня, планшет)
1. Три загрузки default-записи BCD «Windows 11» (debug=0, bootsequence нет — проверено read-only снимком ESP перед каждой): 15:51 и 16:12 образ e3a1ea06, 16:15 образ 3b33fb4a (= e3a1ea06 + mem0). Все три: SSH не поднимается, через **~80 с** планшет сам в Android. GPU не взводился (QCDX Start=4).
2. Та же Windows под kd (debug-cycle, preset-baseline, тот же e3a1ea06) — живёт, SSH за 42 с ([B-kdcycle.log](B-kdcycle.log)).
3. **CrashControl на планшете уже AutoReboot=0, DisplayParameters=1, CrashDumpEnabled=3** ([prep-out.txt](prep-out.txt)) ⇒ при bugcheck Windows висела бы на синем экране; раз ушла в Android — сброс не от Windows bugcheck.
4. PON после смерти ([A2-pon.txt](A2-pon.txt)): PM8150 «Power-on: Hard Reset, cold; Power-off: PS_HOLD (MSM Controlled Shutdown)», hw_reset reason1 0x2 — **ровно как при штатном `shutdown /r`** (снят для сравнения). Не WDT bite. [г] сброс через PSCI/TZ — например XPU/NoC-нарушение (доступ к неотактированному/защищённому блоку) или PSCI SYSTEM_RESET.
5. На диск от смертельных загрузок не попадает ничего (ro-чтение sda36: System.evtx, log.txt сторожа без новых записей) ⇒ умирает рано или кэш не сброшен.
6. Драйверы в System32\drivers после 11-08 не менялись (только DriverStore qcdx 11-15). Start сервисов (elish*, UFX01000, UrsCx01000, UrsSynopsys, UcmUcsiCx0101) в SYSTEM 11-08 (fresh, boot2) = нынешним. 11-08 boot-plain на e95616d9 работал.
7. mem0 не причина (п.1, 16:15).
8. Под kd `ACPI\QCOM0597\0` (Synopsys USB DRD) = CM_PROB_USED_BY_DEBUGGER (KDNET), т.е. без kd на этом контроллере стартует штатный USB-стек (UFX/URS, RoleSwitchMode=2) + `elishusb` (Start=1, VBUS override qscratch). [г, главный кандидат] доступ к USB-блоку без тактов/питания или конфликт ролей → TZ reset.

## Что хочу проверить дальше (одна переменная на загрузку)
- Под kd по SSH выключить USB-стек на следующую загрузку: `pnputil /disable-device "ACPI\QCOM0597\0"` (+ при необходимости elishusb Start=4) → загрузка без kd. Откат — enable / Start=1 на загрузке под kd.
- Альтернатива-разделитель: «debug=1, но без kd-хоста» (запись (kd) через bootsequence, kd не запускать) — отделяет «отладчик присутствует» от «USB занят KDNET».

## Где помощь полезна
- Что ещё в Windows/драйверах ветвится по `KdDebuggerEnabled`/`KdRefreshDebuggerNotPresent` (qcpep, qcgpio, qcsmmu, ACPI-драйверы kona-пакета, elish*), что могло бы при отсутствии отладчика трогать железо иначе.
- Был ли 11-08 boot-plain именно на этом SYSTEM (что ещё отличалось: ESP/BCD 11-08 deploy, DSDT в e95616d9 vs e3a1ea06).
- Есть ли способ получить ранний лог без kd (bootlog ntbtlog.txt — офлайн-правка BCD через esp-fix-local; serial/ramoops-аналог).
