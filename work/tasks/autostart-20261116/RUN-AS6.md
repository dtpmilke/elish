# RUN-AS6 — первый таймаут HFI ДО первого сброса: ловушка + съём (p1x, 2026-11-17)

Вопрос Codex (AS5-HFI-RECHECK.md §Следующее действие): какая команда RSC/TCS GMU не завершается — непрочитанный запрос, `F2H_MSG_ERR` после приёма или ACK, до которого не дошёл хост. Поздний дамп AS5 этого не различает (первый таймаут `0x2f` перезаписан). AS6 снимает ПЕРВЫЙ таймаут до первого сброса: watchpoint на счётчике `[H+0x196c]` + съём ОЗУ по шаблону e1dg-hfi.kdc.

## База и одна переменная
- Планшет (15:55): Android; в Windows **p1x 1E2BEA09**, Start=4, потолков нет (только DISPLAY\DisableExternal=4), маркера AUTOSTART-PENDING нет.
- Драйвер и реестр НЕ меняются. Одна переменная против AS5 — пресет: `preset-as6.kd` (= preset-auto.kd + ловушка) вместо preset-auto.kd.
- Исходы в единицах AS1/AS5: «таймауты HFI / старты GMU», плюс разбор снятого первого таймаута.

## Офлайн-верификация (выполнена 17.11, Qwen вместо упавшего Claude)
- `validate-preset.ps1 preset-as6.kd` → **27/0**; diff с preset-auto.kd = только заявленные отличия (bu11 ловушка, путь кольца as6-ring-sa.bin).
- `verify-as6.py` (рядом) → **OK** по p1x 1e2bea09…: entry 0x1335f0; все bu RVA в .text (0x2000..0x149dfc); венир 0x21e18..0x21e24 (`mov w3,w2; mov w2,#0; mov w4,#0; b 0x2bd950`) не пишет x0; 0x2b86e0 = `ldr w9,[x0,#0x1874]`; **единственный caller венира — 0x2b8728** (PAGE, путь голоса, x0=H) ⇒ x0=H на каждом срабатывании bu11; .text p1x == p1w.
- Единственная запись `[H+0x196c]` во всём драйвере — инкремент счётчика таймаутов PAGE **0x2bec38** `str w9,[x21,#0x196c]` (w9=старое+1, под w23==0x102), x21=H; STP, покрывающих адрес, нет. До первого сброса ловушка срабатывает только на реальном таймауте. Стоп PC=0x2bec38, x21=H, x19=ожидающий запрос (как AS1).
- `as6-hfi-capture.kdc` ≡ боевой `as1-hfi-capture.kdc` (work/runs), отличия: регистр H `$t19→$t18` (в as6 $t19 занят счётчиком [QCDX-ENTRY], конфликта нет) и qdata `0x4000→0x3000`. 0x3000 = ровно три очереди Q0(H2F)+0x0 / Q1(F2H)+0x1000 / Q2(err)+0x2000 (HFI_QUEUE_SIZE=4K; Q2 с `GmuPwrGxBwVote` подтверждён в as5-hfi-qdata.bin) — «все три очереди» Codex; 4-я (dispatch) не снимается.
- Офсеты H сверены с живыми дампами: as1-H.bin [0x196c]=0x19, [0x15c8]=0x20, [0x1a30..38]=5/0/2, [0x1970]=0x3d — совпали с задокументированными фактами AS1; заголовки очередей as1-hfi-q118.bin: read/write 0x240/0x244 (H2F), 0x3e4/0x3e4 (F2H) — совпали.
- `validate-preset.ps1 as6-hfi-capture.kdc` → 7 BAD = `.writemem` (запись файлов на цели), **нужен -AllowDanger** — штатно, как e1dg/as1; остальные 18 строк ok.
- `autostart-cycle.sh`: preset-as6.kd добавлен в whitelist автостартных (маркер ARMED обязателен), break-watch запускается и для as6 (остановку [HFI-TMO-STOP] НЕ отпускает: это watchpoint, не «Break instruction exception»), маркеры H-OBS/HFI-TMO-STOP добавлены в grep. check-script OK; autostart-scripts-test.sh **21/21 PASS**; DRYRUN as6: ARMED→CHECKS_OK, STARTED→отказ, без маркера→отказ.

## Процедура (запуск — только с «да» пользователя)
1. Допуск: пользователь подтверждает загрузку с автостартом GPU и **смотрит панель с момента arm** (feedback-live-run-panel). GUI планшета до arm не трогать (OD3: Диспетчер задач запустил qcdx по требованию при Start=4).
2. Служебная загрузка Windows (планшет в Android, prep работает только с живой Windows): `AUTOSTART_SHUTDOWN=no bash work/tasks/autostart-20261116/autostart-cycle.sh as6svc preset-rescue.kd` → CYCLE_READY_FOR_ARM, SSH жив, qcdx заблокирован ([QCDX-BLOCK], BasicDisplay). Сверка базы на цели: слова пещеры p1x `dd qcdxkm8250+0x3557a0` = 52880a48 b900b528 52800028 b903c128 (если модуль загружен — в rescue не загружен, сверять по файлу DriverStore sha1 1E2BEA09…), Start=4, DisableExternal=4, потолков нет (GRAPHICS_FREQ_CONTROL/GRAPHICS_BW_CONTROL MinClampPstate отсутствуют).
3. Взвод: `AUTOSTART_CONFIRM=yes bash work/tasks/autostart-20261116/prep.sh as6 arm` → REBOOT_SENT (Start=3 + shutdown /r /t 3 внутри ps1; откат при любом исключении).
4. Цикл (фон): `AUTOSTART_OBSERVE_SEC=1200 bash work/tasks/autostart-20261116/autostart-cycle.sh as6 preset-as6.kd`.
5. **Стоп ожидается ДО SSH** (первый 497 ~55 с от загрузки qcdx, SSH ~168 с; debug-cycle ждёт SSH 420 с). Цель стоит на watchpoint — загрузка заморожена. Мониторить `C:/kd/out.log` на `[HFI-TMO-STOP]` (маркер [H-OBS] = ловушка взведена на первом голосе).
6. На остановке — СРАЗУ съём (только ОЗУ, ~25 команд):
   `powershell -NoProfile -ExecutionPolicy Bypass -File C:/elish-pc/tools/kd-v3/kd-send.ps1 -CommandFile C:/elish-pc/work/tasks/autostart-20261116/as6-hfi-capture.kdc -AllowDanger -Force -KdDir C:/kd`
   Проверить `[HFI-CAPTURE-END]` и отсутствие ошибок чтения в ответе.
7. Отпустить ловушку: `kd-send.ps1 -Command 'bl'` → номер ba (ожидаемо 1, первый свободный; bu занимают 0,2..9,11..13) → `kd-send.ps1 -Command 'bc <N>'` (**только ловушку, не bc \*** — иначе снять все точки) → `kd-send.ps1 -Continue -Force`. Долго не держать: остановка на живом GPU = новые таймауты/TDR.
8. Дальше штатно: SSH-up → `prep.sh as6 cancel` ПЕРВЫМ (Start=4 + flush, маркер снимается) → снимок. Окно наблюдения — по решению координатора; после успешного съёма прогон можно завершать (цель достигнута), не дожидаясь дедлока.
9. Файлы съёма — на ХОСТЕ `C:\kd\log\as6-*.bin` (`.writemem` пишет на машину отладчика, не на планшет; проверено AS6): скопировать в `work/runs/`. Конец — shutdown /r /t 0 по SSH → Android (adb); результат — RESULT-AS6.md + блок NEXT.md.

## Разбор снятого (офлайн, после прогона)
- Привязка по exact sequence: `[x19+0x20]` = {flag, seq, reply} ожидающего запроса; Q0 read/write — непрочитанное; Q1 — ACK с эхом заголовка; Q2 — `F2H_MSG_ERR` (код/имя); журнал GMU — приём/обработка/трасса `0x3ec`/`S+0x28`.
- Различить три случая Codex: (а) запрос не прочитан GMU (read<write, приёма в логе нет); (б) принят, но `F2H_MSG_ERR` вместо ACK (как 0x5a в AS5, `GmuPwrGxBwVote`, S+0x28=0x100); (в) ACK отправлен, хост не дочитал.
- Для (б) — статусы RSC/TCS `0x440e2214`/`0x440e0d04` из kd НЕ читать (MMIO GMU на остановке = зависание SoC, PATCH.md p1x); только по дампу и кольцу.

## Безопасность / откат
- Драйвер не меняется; откат пресета не нужен. Cancel подтверждённый = Start=4, следующая загрузка без qcdx.
- Если стоп не случился до SSH (таймаутов нет — маловероятно по AS1/AS5): штатный cancel + наблюдение, зафиксировать «n=1 без сбоя», кольцо SA уже снято (as6-ring-sa.bin).
- Если SSH умер после continue (дедлок, как OD3/AS4): маркер остаётся до подтверждённого cancel; конец через kd `.reboot` (-AllowDanger) с фиксацией в RESULT; следующая загрузка Windows — холостая не будет (Start=4 подтверждён cancel'ом либо решать по PLAN.md п.3.0).
- Ложные остановки [FST] 0x78d0 (AS5) отпускаются вручную `-Continue` **СРАЗУ** (AS6: задержка события монитора ~5,5 мин заморозки съела SSH-окно 420 с → cycle rc=1; спасение: цель running → g → SSH → ручной cancel). break-watch сам отпускает только известные qci2c8250/Wdf01000; qcdx-brk намеренно не трогает.
