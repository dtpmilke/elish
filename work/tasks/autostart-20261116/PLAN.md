# PLAN: разовый автостарт драйвера GPU (qcdx) с загрузки Windows, под kd, со спасательным путём

Дата 2026-11-16. Статус: ЧЕРНОВИК. Устройство не трогалось (ни adb/ssh/fastboot/kd). Все команды ниже — **не проверено на устройстве**. Локально проверено только: синтаксис (`tools/check-script.py` OK на всех .ps1/.sh/.py), разбор пресетов обёрткой kd (`validate-preset.ps1`), разбор PE/первых слов точки входа qcdx p1v. Метки: [факт] — есть файл:строка/адрес; [г] — гипотеза.

Файлы папки: `preset-auto.kd`, `preset-auto-gate.kd`, `preset-rescue.kd`, `gate-block.kdc` (kd); `autostart-snapshot.ps1` (чтение), `autostart-prep.ps1` (-Arm [-Reboot] / -Cancel), `gpu-watchdog2.ps1` (опционально); `prep.sh`, `autostart-cycle.sh`, `break-watch.sh` (хост); локальные тесты без устройства: `break-watch-test.sh`, `autostart-scripts-test.sh`; `fix-start4.py` (офлайн-спасение). .ps1 — UTF-8 с BOM.

## 0. Ворота и допущения
- Каждая загрузка — отдельное «да» пользователя (SUMMARY.md §5); `debug-cycle.sh` пишет ESP (хеш-гейт). Правило CLAUDE.md п.4: одна правка на загрузку — здесь это **Start=3** (kd-пресет только наблюдает). Сторож **v1 не меняем** в первой попытке, p1v не меняем.
- Команды и пресеты в `docs/COMMANDS.md` вносит координатор (я туда не пишу).
- Только `boot-pep12c.sh` (гейт sha1 e3a1ea06, строки 8–10) может грузить Windows, пока Start=3 [факт]: любой другой образ = qcdx на чужих адресах (идея Start=4 «в покое» — gpu-arm.ps1:2–4).

## 1. Что делают gpu-arm.ps1 и fw.ps1 и что из этого нужно при автостарте
Актуальный на планшете gpu-arm — `work/tasks/soid-fix-20261112/gpu-arm.fixed.ps1` sha1 0917b8a8 [факт: nokd-20261115/PLAN.md]; **сверить снимком** (п.2, шаг 0).

| Шаг gpu-arm.fixed.ps1 (строки) | Что делает | При автостарте |
|---|---|---|
| 8 | `$dev` = первый узел `*DEV_253A*` со Status≠Unknown (после SOID-фикса два узла: 011E фантом, 0D1E живой) | узел не должен быть **Disabled** (откат сторожа оставляет его выключенным, watchdog:17): включить заранее, пока Start=4 — `autostart-prep.ps1` |
| 10 | `-Disarm`: Start=4 + удалить `armed` | = «ручной откат»; в спасении использовать (`gpu-arm.ps1 -Disarm` по SSH) |
| 12–13 | лог «arm», файл-отметка `armed` = время | **не писать заранее**: устаревший `armed` без `gpu-ok` ⇒ сторож v1 отключит GPU0 и перезагрузит через ~40 с после старта (watchdog:12–19) |
| 14 | `Start-ScheduledTask elish-gpu-wd` (новый экземпляр сторожа, мог уже выйти) | нужен только если после SSH-up хотим 10-минутную защиту: `armed` + `Start-ScheduledTask` |
| 15 | Start=3 | делает prep **последним**, за одну загрузку до старта; flush + перечитать |
| 16–17 | enable-device, **restart-device** (PnP грузит qcdx синхронно) | не нужен и не делается: qcdx грузит PnP при перечислении |
| 18 | Start=4 сразу назад (в `.fixed` без try/finally; зависание pnputil под bp оставило Start=3 — CHECKPOINT.md:458) | это делает сторож v1 при старте (watchdog:8) |
| 19–21 | пауза 15 с, статус/ProblemCode | снимок после SSH-up |

**fw.ps1** — в репозитории **нет** (MODULES-2026-11-15.md:53), лежит на планшете `C:\Users\user\fw.ps1`. По `work/runs/e1dg-fw.log` [г]: читает firmware-DSDT (GetSystemFirmwareTable), печатает длину и sha1-префикс (436203 / 75F7FFDF), значения SOID/SIDV/SIDT/PLST (0x164 / 0x20001 / 0x0E / 2) и наличие DM0H/XMPC/DM1H в STNX; только чтение. Смысл — убедиться, что грузится нужный UEFI-образ (SOID-фикс, h0on-DSDT). В `arm-once.sh:11–13` код возврата fw только печатается, цикл не останавливает [факт]. **При автостарте fw.ps1 может выполниться лишь после старта qcdx**; единственный ДО-гейт — хеш образа в `boot-pep12c.sh`. fw.ps1 запускается постфактум как свидетельство (`autostart-cycle.sh`); расхождение = немедленный Cancel и стоп.

Прошивки GPU ни gpu-arm, ни fw.ps1 не проверяют (fw = ACPI-таблица прошивки платформы, не микрокод GPU): SQE/GMU вшиты в .data/.rdata самого qcdx, ZAP читается из `qcdxkmsuc*.mbn` рядом с драйвером в DriverStore (audit-20261116/B-firmware.md §3) — при автостарте нужны те же файлы, что при arm, и они не зависят от пользовательской сессии [г].

Что ещё делал цикл «arm» вокруг gpu-arm и куда это переезжает: (а) смещение `out.log` — `autostart-cycle.sh` берёт хвост с последнего «connection established»; (б) `apply-pXX`, реестр DxKMD (`dxkmd-reg.sh`), TDR — **всё в предыдущей загрузке до prep** (apply-pXX сам ставит Start=4 в начале и в конце — prep идёт после них); (в) IP — `wait-ssh.sh`.

## 2. Процедура «разовый автостарт»

### 2.1 Шаги (команды — черновики)
0. **Снимок (обычная загрузка, Start=4, SSH жив; только чтение):** `bash work/tasks/autostart-20261116/prep.sh a0 snapshot`. Ожидание: Start=4; `driver_sha1`=3E7E8100…(p1v); `watchdog_sha1`=E0ACD585… (иначе стоп, свериться); задача `elish-gpu-wd` State=Ready, trigger AtStartup (Delay пусто); `armed`/`gpu-ok` — осознанно; **нет строки !!! V1_TRAP**; GPU0 problem=32 (DISABLED_SERVICE; CHECKPOINT.md:395); `StartOverride: absent` (это ПОДКЛЮЧ службы QCDX — как в `data/xe/elish-ssh/startoverride-fix.ps1`; если PRESENT, он перекрывает Start: arm откажет, cancel вернёт rc=3); CrashControl AutoReboot/DisplayParameters записать (nokd/PLAN.md: «состояние неизвестно»). Этот шаг — расширение CODEX-WATCHDOG.md.
1. **Репетиции R1 и R2 спасения (п.3.6) — до настоящего автостарта.**
2. **Взвод:** `AUTOSTART_CONFIRM=yes bash work/tasks/autostart-20261116/prep.sh a1 arm`. Порядок в prep.sh: scp + снимок (при отказе ничего не взведено) → хостовый маркер `work/runs/AUTOSTART-PENDING` (`state=ARMED`, п.2.6) → `autostart-prep.ps1 -Arm -Reboot`. В ps1: gate Start==4, **нет подключа StartOverride**, sha1 p1v, задача и sha1 сторожа v1, удаляет устаревшие `armed`/`gpu-ok`, включает GPU0 если problem=22; затем **Start=3 последним внутри try/catch: любое исключение после записи (Start≠3 при перечитывании, сбой `shutdown`, ошибка внутри ps1) = откат на Start=4 + flush + перечитать + `shutdown /a`, exit 1**; запись в `log.txt` никогда не роняет скрипт (файл может держать сторож). Перезагрузка — **внутри ps1**: после успешного перечитывания Start=3 → `shutdown /r /t 3` (чистое, не `.reboot`: реестр должен дойти до диска — win-readback RESULT.md); строки для хоста `READY` и `REBOOT_SCHEDULED`. Хост печатает `REBOOT_SENT` только при rc=0 и обеих строках; иначе (нет строк — откат или обрыв) сам запускает cancel, если SSH жив (`ARM_FAILED`/`ARM_UNCERTAIN`); если SSH не отвечает — маркер остаётся. Отдельной команды shutdown с хоста больше нет (обрыв SSH не оставляет Start=3 при живой Windows, кроме случая потери сети — его покрывает маркер).
3. **Планшет садится в Android ИЛИ в fastboot** (COMMANDS §3c / nokd-PLAN: «в Android»; §3a:95: «в fastboot»; при BSOD на экране — ни туда ни туда). `autostart-cycle.sh` ждёт до 4 мин: Android → продолжает; fastboot → останавливается с подсказкой, а при `AUTOSTART_FB_REBOOT=yes` делает `fastboot -s ELISH_SERIAL reboot` (перезагрузка в Android, не прошивка) и ждёт Android (`debug-cycle` требует Android); ни то ни другое → стоп (кнопка питания, п.3.0).
4. **Цикл:** `AUTOSTART_OBSERVE_SEC=1200 bash work/tasks/autostart-20261116/autostart-cycle.sh a1 preset-auto.kd` (запускать в фоне; первый раз — `preset-auto-gate.kd`, п.4; тег новый, иначе отказ). Внутри: проверка маркера (п.2.6) → validate-preset → `debug-cycle.sh` (ESP по допуску, kd-start, fastboot boot `boot-pep12c.sh`, начальная остановка, пресет, `g`) → в фоне `break-watch.sh` (офсет out.log на момент `g`; снимает ТОЛЬКО свежие известные случайные остановки qci2c8250/Wdf01000; **убирается по выходу из цикла**, замок на тег) → **сразу после SSH-up во всех режимах `prep.sh <tag> cancel` — cancel ПЕРВЫМ, снимок после** (`Start=4` + flush + перечитать; подтверждение = rc=0 и строки `CANCEL: Start=4`, `FLUSH: ok`, `STARTOVERRIDE: absent`; только оно снимает маркер), затем fw.ps1 (кроме rescue), затем окно наблюдения (`AUTOSTART_OBSERVE_SEC`). Ветка «STOP без CYCLE_READY»: если SSH жив — тоже cancel (чистый shutdown после него — только при `AUTOSTART_SHUTDOWN=yes`). **Не** запускать `arm-once.sh` и `gpu-arm.ps1` в этой загрузке.
5. Наблюдение ≥ 19 мин (длительность E1df) без вмешательства; осмотр панели — п.2.5.
6. **Финиш:** Start=4 записан и сброшен на диск уже шагом 4 (cancel — сразу после SSH-up, а не «в конце»: прогон может кончиться зависанием дисплея и `.reboot`, как E1df — NEXT.md). Если SSH так и не поднялся, Start=3 мог остаться на диске. Правило **обеспечено хостовым маркером** (п.2.6): каждая следующая загрузка Windows — только с `preset-rescue.kd`, пока `prep.sh <tag> cancel` не подтвердил Start=4 после явного flush (простое чтение Start в снимке не считается: сторож v1 пишет Start=4 без flush). Завершать только чистым `shutdown /r /t 0`.

### 2.2 Порядок событий: PnP против планировщика [г]
При Start=3 PnP грузит qcdx при перечислении устройства (ранняя фаза ядра, до запуска служб); сторож — задача `AtStartup`, стартует вместе со службой Schedule (после services.exe), на практике через 10–40 с (SSH под kd поднимается за ~36 с, без kd ~88 с — nokd/PLAN.md, win-readback RESULT.md). Вероятнее всего PnP первым, но **гарантии нет** (зависимости GPU0, медленная загрузка под kd). План корректен при любом исходе — различители:

| `[QCDX-ENTRY]` в kd | Problem GPU0 в снимке | Вывод |
|---|---|---|
| есть, uptime < времени строки «boot: QCDX Start=4» в log.txt | 0 / 10 / 43 | PnP был первым: автостарт состоялся |
| нет | 32 | сторож v1 успел раньше PnP: опыт «пустой» (безопасно). Дальше — сторож v2 отдельной загрузкой |
| нет | 0/10/43 | qcdx стартовал, точка потеряна — **не повторять вслепую**, разобрать |
| нет | 22 / иное | GPU0 был выключен/иная причина |

Время: `[QCDX-ENTRY]` печатает InterruptTime (KUSER_SHARED_DATA+0x8, 100 нс от старта ядра) и SystemTime (KUSER+0x14, офсет проверить на цели) — сопоставить с `log.txt` и `up_s` в снимке.

### 2.3 Как гарантировать «разовость»
- **v1 уже даёт разовость при исходе «PnP первым»:** при каждом запуске сторож пишет Start=4 (watchdog:8); загруженный драйвер это не выгружает. [г] если Windows выгрузит qcdx (останов адаптера; «Unload module qcdxkm8250.sys» уже видели — CHECKPOINT.md:359) и PnP захочет загрузить его снова, при Start=4 это не удастся — так же, как сейчас после gpu-arm.
- **Не гарантируется** при зависании до запуска Schedule, сбросе до flush (запись «boot» может не дойти до диска — win-readback RESULT.md:8) и при `.reboot`. Страховка — правило п.2.1.6 (rescue-режим снимается лишь после read-back с явным flush) и спасение п.3. Отметка-файл не поможет (тот же диск, та же потеря записи).
- **Сторож v2 (`gpu-watchdog2.ps1`) — опция, не для первой попытки.** Нужен, только если таблица 2.2 покажет «v1 раньше PnP». Отличия: пока есть `autostart.once`, Start не трогается до RUNNING qcdx (или 240 с); Start=4 → flush → перечитать → только потом отметка переименовывается; `gpu-ok` считается только новее загрузки. Установка — отдельная загрузка (одна правка на загрузку), prep с `-Marker -ExpectWatchdogSha1 <sha1 v2>`.

### 2.4 «Нет gpu-ok через 10 мин»
[факт] v1: если `armed` существует, `gpu-ok` НЕ существует (проверка только наличия, возраст не смотрится) и `armed` старше 10 мин ⇒ `pnputil /disable-device` для ВСЕХ `*DEV_253A*` (отключение сохраняется), `armed` удаляется, `shutdown /r /t 30`, exit 1 (watchdog:12–19). Последствия: Windows уходит в Android за ~40 с, kd-сессия рвётся, GPU0 остаётся Disabled (prep включает заново). Две ловушки: устаревший `armed` (убирает prep) и устаревший `gpu-ok` (молча выключает защиту; возможное объяснение 19-минутного E1df без срабатывания — [г], проверить снимком).
Решение для автостарта: в загрузке `armed` никто не пишет ⇒ правило неактивно, наблюдение длится сколько нужно (координатор у kd и экрана). Хочется защиту (уйдёшь от планшета) — после SSH-up: `armed` + `Start-ScheduledTask elish-gpu-wd` (одной командой по SSH) и создать `gpu-ok` (`New-Item C:\elish\gpu\gpu-ok`), увидев здоровую картину; иначе через 10 мин будет откат. Откат сторожа — штатный исход, а не сбой: после него перед следующей попыткой prep включит GPU0.

### 2.5 Что отвечает на вопрос эксперимента и осмотр панели
Вопрос: стартует ли qcdx сам при Start=3 в ранней фазе под kd на p1v, и отличается ли его поведение от позднего arm (E1df: 15 сбросов за 19 мин, GMU-молчание на GX_BW_PERF_VOTE) — это проверка гипотезы «виноват порядок/окружение, а не qcdx». Наблюдения: (1) `[QCDX-ENTRY]` + время относительно SSH-up и «boot:» в log.txt; (2) `[SA-DDI-RET] w0`, `[ENUM-RET]`, `[POLL-1E3B0]`/`[POLL-OK]`/`[POLL-TIMEOUT-F4E]` (старт GMU), `[CP-ERR]`, `[SMMU-FLT]`, `[VOTE-D]` (голоса) — сравнить с E1df; (3) Problem GPU0 и Win32_VideoController в снимке; (4) счётчик TDR/сбросов GPU за 19 мин; (5) Start=4 после загрузки. **Осмотр физической панели (только пользователь) — отдельный пункт, записать в RESULT:** [ ] картинка на панели без gpu-arm / [ ] картинка после SSH-up / [ ] чёрный экран / [ ] мерцание; время наблюдения.

### 2.6 Хостовый маркер AUTOSTART-PENDING и ворота скриптов
- Файл `work/runs/AUTOSTART-PENDING` (`state=ARMED|STARTED tag=… time=… ip=…`). Создаёт `prep.sh arm` ДО взвода; снимает **только** подтверждённый `prep.sh cancel` (rc=0, `CANCEL: Start=4`, `FLUSH: ok`, `STARTOVERRIDE: absent`). Любой неполный cancel (rc=3 подключ StartOverride, rc=4 flush, не найден SSH, ps1 упал → запасной `gpu-arm.ps1 -Disarm` без подтверждения flush) маркер оставляет.
- `autostart-cycle.sh`: при маркере разрешены только `preset-rescue.kd` и `preset-auto*.kd`; `preset-auto*.kd` — только при `state=ARMED` (без маркера отказ: arm не выполнялся); после отправки `g` состояние `STARTED` (прошлая автостартная загрузка не подтверждена cancel'ом ⇒ дальше только rescue); цикл, упавший до `g`, остаётся ARMED (повтор допустим). Тег должен быть новым.
- `prep.sh arm` при существующем маркере отказывается. Снять маркер вручную — только после прочтения Start=4 по SSH после flush либо офлайн-правки (п.3.2).
- StartOverride — подключ службы: snapshot его печатает; arm отказывает, если он есть (`-IgnoreStartOverride` — только осознанно); cancel сообщает, `-RemoveStartOverride` удаляет.

## 3. СПАСАТЕЛЬНЫЙ ПУТЬ (загрузка с автостартом встала: чёрный экран, SSH нет)
### 3.0 Дерево решений
1. kd **не убивать**. `bash tools/kd-v3/kd-cmd.sh status` + хвост `C:/kd/out.log`: running / break / target_fatal. break в чужой точке — `kd-send -Continue -Force -ClearBlock`; target_fatal — `.reboot` (COMMANDS §7: допуск есть для зависшей цели); running+чёрный+нет SSH ≥ 7 мин (цикл ждал 420 с) — break-in (`echo x > /c/kd/break`, ждать «Break instruction exception») затем `.reboot`, либо долгое нажатие питания.
2. Планшет в Android (`adb -s ELISH_SERIAL get-state`). Считать, что **Start=3 на диске**. 
3. **Следующая загрузка — только `AUTOSTART_SHUTDOWN=yes bash work/tasks/autostart-20261116/autostart-cycle.sh <tag> preset-rescue.kd`** (путь (а); хостовый маркер другого и не позволит). По SSH скрипт делает **cancel первым** (`autostart-prep.ps1 -Cancel`: Start=4, flush, перечитать, проверка StartOverride), затем снимок; при подтверждённом cancel — чистый `shutdown /r /t 0` (для rescue это поведение по умолчанию; `AUTOSTART_SHUTDOWN=no` — когда нужна живая система, напр. R1). Маркер снимается только подтверждённым cancel.
4. Если путь (а) не сработал (нет начальной остановки kd, нет SSH) — (б1) или (б2); дальше не повторять вслепую.
5. **Если `debug-cycle` вышел с «пресет отклонён, цель оставлена на остановке KD»** (или rescue/R2 остановился иначе до `g`) при Start=3 на диске: **Continue НЕ слать** — иначе qcdx стартует без блока. Либо послать единственную строку `bu13` из `preset-rescue.kd` и подтвердить `bl` (виден `qcdxkm8250+0x1335f0`), затем `-Continue`; либо `.reboot` (state=break допускает) обратно в Android и повторить цикл. Маркер при этом остаётся.

### 3.1 (а) kd-пресет: qcdx не стартует в этой загрузке — `preset-rescue.kd`
Точка `bu qcdxkm8250+0x1335f0` (вход драйвера: PE AddressOfEntryPoint p1v = 0x1335f0, .text 0x2000–0x149dfc, файл +0x131bf0 [факт: разбор PE]; первые слова `d503237f pacibsp`, `a9bf53f3 stp x19,x20`, `a9bf7bfd stp x29,x30`, `910003fd mov x29,sp`, затем cookie-bl и bl на DriverEntry — GsDriverEntry; разобрано вручную, **сверить arm64-reviewer'ом до использования**). Тело: `.echo [QCDX-BLOCK]; …; r w0=0xc0000001; r $ip=@lr; g`. Вход ещё до пролога ⇒ lr = вызывающий `IopLoadDriver`, стек не тронут; драйвер возвращает STATUS_UNSUCCESSFUL, образ выгружается, GPU0 остаётся в Error (ожидаю problem 37 [г]), Windows грузится на BasicDisplay, SSH поднимается, watchdog v1 сам пишет Start=4 (watchdog:8), prep -Cancel добивает с flush.
- Запись регистров цели нужна (`w0`, `$ip`): синтаксис **доказан** в e1aa–e1ag (`r x0=0; r $ip=@lr; g`, `r w0=0xc00000bb; r $ip=@lr; g`) [факт, preset-e1af.kd:37 и 39]. Обёртка в **теле bu** такую запись пропускает без -AllowDanger — `validate-preset.ps1`: preset-rescue.kd = `TOTAL commands=6 not_ok=0` [факт, прогон локально]; прямой посыл тех же строк требует -AllowDanger (`gate-block.kdc`: not_ok=2 без него — так и задумано).
- Точка отложенная (`sxd ld` оставляет разрешение отложенных bu; доказано E1df: bu по qcdx+RVA срабатывали после позднего load). Вход в .text, не в PAGE.
- Надёжность [г]: высокая, если начальная остановка kd получена. **Если начальная остановка пропущена** (`debug-cycle`: «нет начальной остановки kd»), цель уже грузится без пресета ⇒ это обычный автостарт без наблюдения: так и считать (п.3.0.1). Блокировка срабатывает до касания железа; брать `g` отдельно после правки `$ip` не нужно — `g` последний в теле.
- Вариант с остановкой: `sxe ld:qcdxkm8250` (стоп на загрузку модуля) даёт то же решение вручную, но требует присутствия и держит цель; не нужен — для ручного решения есть `preset-auto-gate.kd` (п.4).

### 3.2 (б1) Офлайн из Android: Start=4 в кусте SYSTEM
Конвейер **доказан дважды** 08.11 (fix3, fix4) [факт, wifi-touch-restore-20261108/RESULT.md; COMMANDS §6i]: `pull-fresh.sh` (ro-монтирование sda36) → правка копии куста через hivex → rw-монтирование (первый раз даёт ro: `fsck.ntfs -d` опустошает журнал) → бэкап SYSTEM+LOG1+LOG2 → подмена → `rm LOG1/LOG2` → read-back ro (`push-fix4.sh` — образец: заменить EXPECT и имя файла). Черновик правки: `fix-start4.py <копия> --apply` (ControlSet из `Select\Current`, по модели `fix-cfg.py`). Оговорки: **запись раздела Windows — только по явному допуску**; потеря LOG1/LOG2 = потеря не дошедших до основного куста записей реестра; fix-start4.py на живом кусте не пробовался. Надёжность: средне-высокая, радиус поражения большой. Легче (и рекомендую как второй вариант): **переименовать `qcdxkm8250.sys`** в DriverStore (`qcdx8250.inf_arm64_a5505ccbf9897acf`) из rw-монтирования — Start=3 тогда даёт ошибку загрузки, Windows грузится без qcdx; по SSH вернуть файл и Start=4 ([г]: ImagePath службы указывает в DriverStore — apply-p1v.ps1 правит именно там).

### 3.3 (б2) Загрузка UEFI-образа со скрытым GPU0
Ни записей, ни kd. Есть `Mu-elish-v8g-gpuoff-pepoff.img` (03.11) — старая база 03.11 (до pep12c/SOID; [г] иная карта адресов GPU0): грузить старый образ в текущую Windows опасно (COMMANDS §4: после чужого образа — startoverride-fix) — **не использовать**. Нужна сборка «pep12c-soid3 + GPU0 _STA=0» (агент собирает; без подписи), собственная репетиция; тогда Start=3 можно держать постоянно, а решение «может ли qcdx стартовать» — выбором образа на загрузку (inherently one-shot: `fastboot boot` не персистентен). Кандидат на будущее, не для первой попытки.

### 3.4 Прочее
Безопасный режим — низкая надёжность: BCD правится только офлайн (`fix-bootseq.py`-класс), sshd и платформенные драйверы в safe mode под вопросом, а без SSH Start не вернуть. Кнопки/долгое нажатие питания Start не меняют.

### 3.5 Сводка
| Путь | Надёжность | Нужно проверить заранее |
|---|---|---|
| (а) kd-блок на входе | высокая [г] | R1 + R2 (3.6); сверка arm64-reviewer; начальная остановка kd (debug-cycle) |
| (б1) офлайн hive / rename .sys | средне-высокая; проверена 08.11 для другого значения | допуск на запись раздела; fix-start4.py на копии свежего куста с read-back локально (hivex) |
| (б2) образ без GPU0 | не оценена (нет образа на текущей базе) | сборка и репетиция |
| safe mode | низкая | — |

### 3.6 Репетиции (до автостарта; на обычных загрузках)
- **R1 (блок на входе):** `AUTOSTART_SHUTDOWN=no bash work/tasks/autostart-20261116/autostart-cycle.sh r1 preset-rescue.kd` (Start=4) → `bash work/tasks/gpu-ring-probe-20261111/tools/arm-once.sh r1` (fw-гейт + ОДИН gpu-arm; `armed` появится — **в течение 10 мин** `gpu-arm.ps1 -Disarm`). `AUTOSTART_SHUTDOWN=no` обязателен (нужна живая система для arm-once). Затем `prep.sh r1 snapshot`. Ожидание (все пункты проверяемы): в kd `[QCDX-BLOCK]` и `[QCDX-BLOCK-DONE]`; `sc query QCDX` в снимке не RUNNING; GPU0 Status=Error, Problem≠0 (37 [г]); SSH жив ≥ 5 мин; без BSOD; Start=4. Провал любого пункта = путь (а) не годится, автостарт не начинать.
  - **Ветка провала R1: тело точки оборвалось до `g`** (цель стоит в `[QCDX-BLOCK]`, видно по `kd>` в `out.log`; kdwrap State=break не выставляет — CHECKPOINT.md:459). Тело печатает `r x0; r x1; r lr` ДО правок. Смотреть `r $ip`: если он уже равен `lr` — тело дошло до возврата, слать `kd-send -Continue -Force`. Если `$ip` ещё на `0x1335f0`, а `w0` уже затёрт — сначала вернуть `x0` из напечатанного (`-AllowDanger`), иначе DriverEntry получит испорченный DriverObject; затем `-Continue -Force`. Потом (в течение 10 мин от `armed`) `gpu-arm.ps1 -Disarm` и `prep.sh r1 cancel`. **`.reboot` не использовать, пока Start=4 не подтверждён** (прочитан после flush). Это обычный gpu-arm-прогон без блока — путь (а) считать непройденным.
- **R2 (сухой автостарт с блоком):** `AUTOSTART_CONFIRM=yes bash work/tasks/autostart-20261116/prep.sh r2 arm` (по п.2.1.2; перезагрузка внутри ps1) → `AUTOSTART_SHUTDOWN=yes bash work/tasks/autostart-20261116/autostart-cycle.sh r2 preset-rescue.kd` (Android/fastboot — п.2.1.3). Ожидание: `[QCDX-BLOCK]` **в загрузке** до SSH, uptime известен; снимок (до Cancel) показывает, кто первым — PnP или сторож (таблица 2.2) и Start на момент SSH-up; Problem GPU0 как в R1; затем Cancel. Это проверка всей цепочки (prep → чистый reboot → debug-cycle → блок → Cancel) без риска GPU, плюс эмпирический ответ про гонку. Если R2 покажет «сторож раньше PnP» — до настоящего автостарта нужен v2.

## 4. kd-точки автостартной загрузки (`preset-auto.kd`, основа preset-e1df.kd)
Правила: bu по `qcdxkm8250+RVA` — только .text (RVA < 0x149dfc); PAGE (0x25e000–0x355800) теряет точки молча; все точки отложенные до load; `sxd ld/ud/iml` как в e1df. Все тела заканчиваются `g`; остановки в загрузке дороги — счётчики урезаны.

| Точка | Решение | Зачем |
|---|---|---|
| bu13 `+0x1335f0` [QCDX-ENTRY] | **новая**, без остановки | момент PnP-загрузки qcdx, uptime+SystemTime |
| bu0 dxgkrnl `DpiFdoStartAdapter+0x900` [SA-DDI-RET] | оставлена; **путь кольца исправлен** → `auto1-ring-sa.bin` (в e1df заголовок говорил e1df, команда писала e1db) | возврат DDI StartDevice, дамп внутреннего журнала ошибок |
| bu2 `+0xac8` [ENUM-RET], bu3 [QCR] | оставлены | итог старта адаптера, дети дисплея |
| bu4 `+0x1cd10` [SLEEP-OBS] (лимит 2), bu5/6/7 `+0x22040/0x22080/0x22060` [POLL-*] | оставлены | preempt-op (не рестарт GMU, аудит H); старт GMU |
| bu9 `+0x1b6b4` [CP-ERR] (2), bu12 `+0x3bac` [SMMU-FLT] (3, без стопа) | оставлены | сбой CP/SMMU |
| bu8 [FST] 0n60→0n8, bu11 [VOTE-D] 0n60→0n12 | **урезаны** | остановки в ранней загрузке |
| bu1 [ARM-OBS] + bp20 в PAGE 0x29c608 | **убрана** | к автостарту не относится, PAGE |

Итого 12 bu (< лимита 32). Команда проверки: `powershell -NoProfile -ExecutionPolicy Bypass -File C:/elish-pc/work/tasks/nokd-20261115/validate-preset.ps1 -Preset C:/elish-pc/work/tasks/autostart-20261116/preset-auto.kd` → ожидание `TOTAL commands=27 not_ok=0` (auto-gate: 27/0; rescue: 6/0) [факт: получено локально]. Offset dxgkrnl `+0x900/+0xac8` — как в e1df (та же сборка dxgkrnl).
**preset-auto-gate.kd** — то же, но bu13 `[QCDX-GATE]` **без g**: цель стоит до касания железа, координатор решает: `-Continue` (пустить) или `gate-block.kdc` строками с `-AllowDanger` и затем `-Continue`. Рекомендую для самой первой попытки (остановка ранняя, TDR не грозит; `break-watch.sh` не использовать). kdwrap не помечает остановку по bp как State=break (CHECKPOINT.md:459): ждать `[QCDX-GATE]` и приглашение `kd>` в `C:/kd/out.log` и слать `kd-send -Continue -Force`. Отпустить цель надо в пределах ~5 мин: `debug-cycle` ждёт SSH 420 с и иначе печатает STOP (цель при этом остаётся остановленной — отпустить и снять снимок вручную: `prep.sh <tag> snapshot`). Остальное — `preset-auto.kd`.
Время/KUSER: чтение KUSER_SHARED_DATA+0x8 (InterruptTime) — как в существующих пресетах; +0x14 (SystemTime) на цели не проверялось.

## 5. Риски и условия остановки
Риски:
1. **Start=3 протёк** (зависание до сторожа, сброс до flush, `.reboot`) — последующая загрузка стартует qcdx сама. Мера: правило п.2.1.6; prep gate «Start==4»; read-back обязателен.
2. **Чужой UEFI-образ при Start=3** — qcdx на неверных адресах. Мера: только `boot-pep12c.sh` (хеш), Start=3 живёт одну загрузку.
3. **Ранний старт ≠ поздний arm** [г]: GPU стартует до окончания инициализации платформы; qcdx читает `HKLM\SOFTWARE\QCOM\Drivers\DxKMD\…` (куст SOFTWARE мог быть ещё не загружен ⇒ умолчания), порядок qcpep/SMMU/рельс, взаимодействие с BasicDisplay/логоном. Результат — **новая переменная**: не сравнивать «как с gpu-arm». На стопе gate проверить, что нужное загружено (`lm`, список кустов — расширение на ARM64 не проверено).
4. **Случайная остановка** (qci2c8250/Wdf01000) теперь попадает на живой GMU: долгий break ⇒ HFI-таймауты/TDR (NEXT.md: kd-грабли). Мера: `break-watch.sh`: учитываются только строки out.log ПОСЛЕ офсета (число строк на момент `g`, обновляется после каждого Continue); State=break без свежей «Break instruction exception» (bp-hit, gate) не продолжается; классификация только по строке-местоположению сразу после свежей «Break instruction exception» (маркеры `qcdxkm8250+0x…` в хвосте лога постоянны и в счёт не идут). Фикстуры `break-watch-test.sh` (BW_DRY, 10/10 PASS): `qci2c8250+0x3f68:` и `Wdf01000!FxPoxInterface::InitializeComponents+0xc4:` → Continue; brk qcdx, баннер `****`, устаревшая «известная» остановка до офсета + новая остановка другого типа (bp-hit или brk qcdx) → не продолжает; устаревшая + новая известная → ровно один Continue; повторный запуск под тем же тегом отказывается. Скрипт убирается при выходе `autostart-cycle.sh`. Режим gate — вручную.
5. **brk qcdx при незапуске GMU** (SUMMARY.md §2: qcdx не возвращает ошибку ОС, а делает brk/KeBugCheckEx): под kd — остановка (не продолжать вслепую), без kd — BSOD.
6. **Окно prep→reboot:** Start=3 на живой системе; [г] PnP может повторить старт «проблемных» устройств по событию. Мера: reboot сразу тем же вызовом.
7. **Откат сторожа** (п.2.4) оставляет GPU0 Disabled — prep это ловит (problem 22).
8. **Потеря записи реестра** при жёстком сбросе — см. 1; для Cancel всегда flush + read-back; финиш только чистым shutdown.
9. **Начальная остановка kd не получена** — цель грузится без пресета (автостарт без наблюдения/без блока).
10. **Двойная смена** (p1v + Start=3 + новый пресет): пресет только наблюдает; сторож и драйвер не меняются.
Стоп-условия (не повторять попытку вслепую): нет начальной остановки kd; SSH не поднялся за 420 с; Start≠4 после загрузки (⇒ rescue-режим на все следующие); в снимке строка V1_TRAP или сторож v1 другой sha1; fw.ps1 постфактум не SOID=0x164/DM0H=True (немедленно Cancel и стоп); [QCDX-ENTRY] без [SA-DDI-RET] и без SSH; BSOD/brk; R1 или R2 не прошли; `debug-cycle` оставил цель на остановке при Start=3 (п.3.0.5: без Continue); cancel не подтверждён (маркер остаётся ⇒ только rescue); два подряд неудачных спасения (в офлайн, с допуском).

## 6. Для координатора
Внести в COMMANDS: `prep.sh`, `autostart-cycle.sh`, пресеты (после R1/R2). Локально (без устройства) проверено: `check-script.py` OK на всех .sh/.ps1/.py; `validate-preset.ps1` — auto 27/0, auto-gate 27/0, rescue 6/0, gate-block.kdc 2 BAD без -AllowDanger (так и задумано); `break-watch-test.sh` 10/10 PASS; `autostart-scripts-test.sh` на поддельных ssh/scp 21/21 PASS (cancel/arm/маркер/отказы cycle). Устройство, ESP, подпись, запись раздела — по допуску. Не проверено на устройстве: всё, кроме локальных разборов; `autostart-prep.ps1` и `autostart-snapshot.ps1` — первый запуск на планшете (чтение/Start=4 штатно), `gpu-watchdog2.ps1` и `fix-start4.py` — не запускались нигде.
