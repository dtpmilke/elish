# Сон (DRIPS) и GPU — сводка и план, 2026-11-07

Читать вместе с `SLEEP-DRIPS-2026-11-06.md` и концом `CHECKPOINT.md`. Статусы: ФАКТ — измерено/прочитано в коде; ГИПОТЕЗА — вывод агента, ещё не проверен на планшете.

## 1. Где мы по сну

**Измерено.**
- Ночью 6,8 ч (02:43–09:32): 28 463 → 18 354 мВт·ч = **1,48 Вт**; ядро почти весь сон считало DRIPS разрешённым (idx=2, engaged=1, pdc=1 ≈90 %, mask=0).
- Короткие сны: Wi-Fi off — 1,58 Вт; Wi-Fi + звук + тач + USB-контроллер off — **1,41 Вт** (ADSP не отключился). Ни один из них не главный потребитель.
- Счётчики AOP/AOSS (aosd/cxsd/ddr) — нули; DRIPS был бы <0,3 Вт.

**Из разборов агентов (DeepSeek; проверяются).**
1. Путь `0x25 PRE_EXECUTE → qcpep+0x80750 → 0x26A88 → 0x15DB0` в `qcpep` по смыслу — телеметрия: `0x15DB0/0x30B10` не пишут в TCS/RPMh/AOP (запись TCS — `0x110B20`, вызывается из других мест). ФАКТ по декомпиляции, ждёт перепроверки.
2. Android входит в «системный сон» как `llcc-off` (PSCI `0xC24`, `notify-rpm`); перед этим делает `rpmh_flush` (sleep/wake-наборы в TCS) и взводит PDC-таймер. На Windows этого шага нет → AOSS нечего исполнять. ФАКТ по ядру Xiaomi.
3. Дисплей: в Android при гашении снимается всё (панель, DSI, PLL, GDSC, голоса); в Windows гаснет только подсветка, панель/DSI/MDSS и скан DDR продолжают работать. Гипотеза сильная, проверяется чтением (GDSC `0xAF03000` бит 31, INTF frame count, KTZ8866).
4. ADSP — не держатель `platform.DRIPS` (`DripsRequiredState=0xFFFFFFFF`); звук ≈0,15 Вт; вклад самого ADSP не измерен.
5. Держатель №1 `platform.DRIPS` — UR18 ← Bluetooth (раньше установлено); сейчас Bluetooth отключён.

## 2. План по сну (по убыванию пользы)

| № | Шаг | Тип | Критерий |
|---|---|---|---|
| 1 | В `elishnt` добавить чтение `qcpep`: `[ctx+0x630]`, `[mode+0x40]`, `[ctx+0x98]`, кольцо статистики `ctx+0x8F0` (ctx = qcpep+0x1C7780). Подпись, установка. | чтение | видно, вызывается ли 0x25/0x80750 и пуст ли набор |
| 2 | Сон 5–10 мин на батарее, разбор `exp/pidle/menu/vb/svb/acct` из `elishnt.log` | замер | `exp` ≥ 9500 мкс? выбирается ли C4/D4/DRIPS |
| 3 | Дисплей, этап D (чтение): GDSC `0xAF03000`, INTF frame count, DSI enable; дамп KTZ8866 `0x00–0x15` до/после сна | чтение | скан идёт всю ночь? |
| 4 | SMEM 606/613 в `elishsleepst` — спит ли ADSP | чтение | |
| 5 | Если 0x25 не вызывается: почему ядро не выбирает C4 (прогноз простоя, QoS-латентность, BreakEven C4 3934 мкс); если вызывается — программа sleep-наборов RPMh/PDC (аналог `rpmh_flush`) | разработка | |
| 6 | Ключи `qcpep`: `DisableCCI/DisableCpuVdd/DisableBWMonBusDCVS` = 1 — менять только под kd, по одному | эксперимент | |
| 7 | Постоянное решение для Bluetooth (DoNotEnterD3 для qcbtfmuart) | разработка | |

Не делать: менять `_LPI`/DSDT и `qcpep` без бэкапа; ставить `EnableProcessorManagement=1`; мерить DRIPS под kd; отключать ADSP/qcsubsys (отключение через pnputil не удаётся).

## 3. GPU (Adreno 650)

**Состояние.** CX GDSC включён; GX GDSC выкл; такт GMU (CBCR `0x03D91098`) выключен; этап C (запись) заблокирован gate: `bit0==1 && bit31==0`. В ACPI у MMU1 `_STA=0`.

**Порядок включения (22 шага, `20261106-215507-g-gpu-merge`).** Шаги 2–4 (D0, CX GDSC, такты GMU и шин) в Windows должен делать PEP/qcpep; шаги 5–22 — драйвер `qcdx` (+SMMU, прошивка GMU, TZ). Без шагов 2–4 `qcdx` не стартует.

**Открытые вопросы (идут три разбора):** кто включает GPU_CC клоки в Windows и почему не включает (`task-gpu-clk-owner`); что `qcdx8250` ждёт от платформы и где падает (`task-gpu-qcdx-start`); безопасная запись этапа C (`task-gpu-stagec-design`).

## 4. Связь сна и GPU

Обе задачи упираются в управление питанием на стороне Windows: голоса и состояния (`cx/ddr/xo`, GDSC, клоки), которые на Android делают rpmh/lpm-levels/gdsc, а у нас делает только `qcpep` и то частично. Сделанное для сна (наблюдатели, понимание RPMh/AOP/PDC) переиспользуется для GPU: DDR-голос от GMU, PDC для GPU RSC, ARC-голоса `gfx.lvl/cx.lvl`.

## 5. Процедуры (напоминание)

- Сон мерить без kd; кабели вынуть; экран гасить кнопкой питания; результат — `powercfg /sleepstudy` + `C:\Windows\elishnt.log`.
- `bisect`-задания планировщика во сне не выполняются; устройства не отключать без возврата: отключение живёт в реестре. Аварийный возврат: recovery → `fsck.ntfs -d` → `mount.ntfs` → правка SYSTEM (бэкап `work\runs\hive-bak-20261107`).
- После `ntfsfix -d` Windows просит `chkdsk /spotfix`: `echo Y| chkdsk C: /spotfix` и перезагрузка.
- Gemini (Antigravity) 2026-11-07: `PROTOCOL_DRIFT` 400 — не работает, запасной вариант.

## 6. Файлы замеров

`work\runs\sleep-night-20261107\` (elishnt.log, ss-night/ss2/ss3/ss4.html, bat-night.html); разборы: `work\deepseek\20261107-1021*-sleep-{qcpep-path,adsp,android-lpm,display}.answer.md`; GPU: `task-gpu-*.txt` и ответы `*-gpu-{clk-owner,qcdx-start,stagec-design}.answer.md`.
