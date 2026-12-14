# Сон / гибернация / USB-C PD — план, 2026-11-04

> **Статус 2026-11-17 (Qwen): документ — история на базе zf0-resi14 (04–05.11), не текущий план.** Текущая база — e3a1ea06/pep12c (docs/MODULES-2026-11-15.md); порядок P1–P7 на ней автоматически НЕ выполнять (одна правка на загрузку, отдельный допуск, сверка хешей). Выполнено на старой базе: P1 (elishusb 8658c529, 05.11), PD-1/PD-2 (=P6/P7: PTCC/UCP0, 04.11); замеры P4 дали DRIPS=0, 1,4–1,5 Вт (06–07.11). Не выполнено: P2 (elishbat-pwr — ветка PWR/A1 не влита в ctl6), P3 (nvtbb-d0 — текущий тач nvtbb-disp), P5 (elishlink без `/h off` — установленный хеш неизвестен). elishbl-disp (afe6b221) — тест неудачен 05.11, откачен (файловый I/O под FAST_MUTEX). Актуальные цели сна — PLAN-FINAL-BRINGUP-2026-11-15.md §2 и PLAN-2026-11-08.md. Основание: work/tasks/qwen-review-20261117/QWEN-SUBSYSTEMS-AUDIT.md §9 п.7.

Снимки: `data\xe\elish-power\snap\` (PnP+события, sleepstudy). Разведка — 2 агента, ключевые факты перепроверены.

## Факты (проверено)
- Гибернацию выключает наша служба: `share\src\elishlink\elishlink.c:632` `powercfg /h off` в `Diag()` (вызов :656) при каждом старте.
- 04.11 01:39:46 вход в MS по кнопке → сброс без bugcheck (Kernel-Power 41: BugcheckCode=0, ConnectedStandbyInProgress=true).
- DRIPS = 0 во всех сеансах MS (sleepstudy), debug on.
- `elishusb`: поток читает MMIO DWC3/qscratch каждые 200 мс (`elishusb.c:171-200`) без учёта питания — гипотеза причины сброса в MS.
- `nvtbb`: только PrepareHardware, без D0Entry/D0Exit; `ExSetTimerResolution(10000,TRUE)` (`nvtbb-diag\nvtbb.c:748`).
- PD на SM8250 — HLOS через PM8150B (dts: SMB5, typec@1500, pdphy@1700), без pmic_glink. В DSDT v8d: PTCC QCOM2582 (:871), UCP0 QCOM257D `_DEP {PEP0, PTCC}` (:94570); UCSI/GLINK нет.
- В паке есть `qcpmictcc8250.sys` (sha1 2670f9ae); `qcusbctcpm8250.sys` нет (только .inf, sparse-checkout).
- `elishbat.c:136` весь I2C-обмен на DISPATCH_LEVEL с ожиданием SCL — риск долгих зависаний.

## План (одна правка на загрузку, всё — после бэкапа и под kd)
### Сон / гибернация
1. Воспроизвести сброс MS под kd (кнопка питания), поймать момент.
2. elishusb: останавливать опрос в MS (power setting callback / флаг), пересобрать, подписать.
3. nvtbb: D0Entry/D0Exit, снимать ExSetTimerResolution в D0Exit.
4. elishlink: убрать `/h off`; затем один раз `powercfg /h on` + `shutdown /h` под kd, resume тем же образом.
   Риск: dump/hiber-путь storufs не проверен (BSOD-дампы на UFS не пишутся).
### USB-C / PD
0. Без правок: выяснить, было ли зависание потерей KDNET (единственный порт) — SSH по Wi-Fi при подключении зарядки.
1. Переподписать и поставить qcpmictcc8250 → PTCC OK, ждём появления UCP0. Зарядку не подключать. Откат: pnputil /delete-driver.
2. Докачать `Drivers/USB/TypeCPortManager` (qcusbctcpm8250.sys), поставить на UCP0.
3. ACPI — только если UCP0 не появится.
4. elishbat: I2C на PASSIVE/лимит; elishusb: VbusOverride=0 (реестр) — отдельными загрузками.
Быстрая зарядка Xiaomi (bq25970 PPS) — вне kona, не ожидать.

## Следующие шаги (ждут «да» пользователя)
1. Без устройства (агент): докачать `Drivers/USB/TypeCPortManager` в `share\drv\kona` (sparse-checkout),
   переподписать qcpmictcc8250 + qcusbctcpm8250 тестовым сертификатом (`share\src\resign.sh` в WSL), сверить sha1.
   Ставить на планшет — отдельной загрузкой, по пункту PD-1.
2. Под kd: повторить вход в MS кнопкой питания, поймать сброс (сон/гибернация п.1).
   Сейчас на планшете идёт GPU-работа (kd подключён) — не смешивать с GPU-прогоном.

## Открытые вопросы к пользователю
- Под «гибернацией» имеется в виду S4 (на диск) или падение при засыпании по кнопке?
- Зависание при зарядке: какой зарядник/кабель; был ли отключён кабель к ПК (KDNET) и зарядка в том же единственном порту;
  был ли жив SSH по Wi-Fi и горел ли экран.

## 2026-11-04 ~10:00 — офлайн-сборки готовы (агенты, перепроверено основным: diff + sha1)
Выход: `data\xe\elish-power\out\`, `data\xe\elish-power\pd\`. Оригиналы исходников: `*.pre-ms`, `*.pre-hiber`, `*.pre-pwr`, `*.pre-d0`.
| Файл | Что | sha1 |
|---|---|---|
| out\elishusb.sys | опрос MMIO стоит при дисплее off (GUID_CONSOLE_DISPLAY_STATE/MONITOR_POWER_ON) и вне S0 (\Callback\PowerState); лог `pwr callbacks:` | 8658c529 |
| out\elishlink.exe | убран `powercfg /h off` (остальные powercfg timeout 0 оставлены); на планшете нужен разово `powercfg /h on` | 7d5d0502 |
| out\elishbat-pwr.sys | I2C на PASSIVE (без KeRaiseIrql), лимит SCL 1 мс, мёртвая шина без ретраев; дисплей off → таймер стоп, IOCTL из кэша | 40c08746 |
| out\nvtbb-d0.sys | `-DNVT_RELEASE -DNVT_FIX_D0`: D0Exit паркует поток опроса + ExSetTimerResolution(0); D0Entry возвращает | 8c7bb7a5 |
| out\nvtbb-d0-atomic.sys | D0 + ATOMIC | 547c0942 |
| pd\qcpmictcc8250\ | ACPI\QCOM2582, resign (cat 48dc0ed2), sys 2670f9ae без изменений | |
| pd\qcusbctcpm8250\ | ACPI\QCOM257D, докачан sparse `Drivers/USB/TypeCPortManager` (+UCSI), resign (cat 8d67306f), sys b07ddc13 | |
Известное: elishbat при дисплее off не видит подключение зарядки до включения экрана (при необходимости — редкий опрос 60 с).
nvtbb — фильтр без политики питания: D0Exit может не прийти, проверять по `d0: poll parked`.

Порядок загрузок (каждая — отдельное «да», под kd, база v8d):
P1 elishusb.sys + воспроизвести MS кнопкой → P2 elishbat-pwr.sys + зарядка (SSH по Wi-Fi) → P3 nvtbb-d0.sys →
P4 sleepstudy/DRIPS → P5 elishlink.exe + `powercfg /h on` + `shutdown /h` → P6 qcpmictcc8250 → P7 qcusbctcpm8250.

## 2026-11-04 — наблюдение пользователя: по кнопке питания дисплей НЕ гаснет
Панелью никто не управляет (вывод — GOP-фреймбуфер UEFI, MDP продолжает сканировать DDR). ГИПОТЕЗА №1 сброса в MS: PEP/DRIPS
снимает голоса шины/DDR/MDSS, пока MDP читает фреймбуфер → NoC-ошибка → сброс без bugcheck. Проверка: под kd войти в MS;
вариант обхода — запретить MS-переход питания MDSS/MMCX в PEP или гасить MDP (элемент дисплея) до входа в MS; полноценно — после qcdx/дисплея.

## PD-1 — ПРИМЕНЕНО 2026-11-04 ~16:40 (без перезагрузки, загрузка 15:15 zf0-resi14, kd подключён)
- `pnputil /add-driver C:\elish\pd\qcpmictcc8250\qcpmictcc8250.inf /install` (cat 48dc0ed2, inf dd706746, sys 2670f9ae) → oem24.inf.
- ACPI\QCOM2582 (PTCC): OK, svc=qcpmictcc, ver 1.0.1680.0. kd без сообщений, SSH жив.
- ACPI\QCOM257D (UCP0): OK, но svc=**GenPass** (genpass.inf, заглушка), детей нет → дальше PD-2 (qcusbctcpm8250).
- Откат: `pnputil /delete-driver oem24.inf /uninstall`.
- Заметка: Get-PnpDevice по всем устройствам на планшете очень медленный (>90 с) — запрашивать по InstanceId.

- **2026-11-04 16:40:52–16:43:30: вход/выход MS (Kernel-Power 506/507) по блокировке экрана пользователем — БЕЗ сброса** (раньше 01:39 — сброс). Отличия этой загрузки: PTCC qcpmictcc установлен (PD-1, 16:40), qcdx в Code 43, qcpep icb3+GEM+QoS ret+B2 в памяти, zf0-resi14, kd подключён. Во время MS запросы по SSH шли >90 с. Причина отличия не установлена.

## PD-2 — ПРИМЕНЕНО 2026-11-04 ~16:50 (без перезагрузки)
- `pnputil /add-driver C:\elish\pd\qcusbctcpm8250\qcusbctcpm8250.inf /install` (cat 8d67306f, inf 0d27a9aa, sys b07ddc13) → oem25.inf.
- ACPI\QCOM257D (UCP0): OK, svc=qcusbctcpm. Службы Running: qcpmictcc, qcusbctcpm, UcmCx0101, UcmTcpciCx0101. Устройств класса UCM {e6f1aa1c…} нет. Ошибок System за 5 мин нет, kd молчит.
- Батарея (elishbat): Win32_Battery status=2, 83%, PowerLineStatus=Online (кабель к ПК).
- Откат: `pnputil /delete-driver oem25.inf /uninstall`, затем oem24.inf.
- Дальше (не делалось): реальная зарядка/PD-контракт — единственный порт занят KDNET; проверять по SSH Wi-Fi с зарядником вместо ПК.

## 2026-11-04 17:15–17:17 — отключение USB-кабеля ПК при работающем KDNET → BSOD
- Пользователь отключил кабель (~17:15, break-in 17:15:46 уже без ответа), затем подключил обратно → BSOD. kd не было — дампа нет.
- Kernel-Power 41 (17:17:14): **BugcheckCode 0x101 CLOCK_WATCHDOG_TIMEOUT**, P1=0x18, P3=ffff870109600980 (PRCB), **P4=4 (CPU 4)**.
- Восстановление: Android → свежий kd → zf0-resi14 без патчей. Guard=0, elishbat/PTCC/UCP0/ADSP OK, QCDX Start=4, armed=False.
- ГИПОТЕЗА: зависание CPU в KDNET-транспорте (USB EEM на том же порту) при пропадании/возврате порта — согласуется с прежним «зависание при зарядке». Альтернатива: обработка detach/attach в PD-стеке (qcpmictcc/qcusbctcpm) — первый такой случай.
- Как различить: проверку зарядника/PD делать в загрузке с `bcdedit /debug off` (без kd) — если с debug off отключение/зарядник без BSOD → виноват KDNET.

## P1 — ПРИМЕНЕНО 2026-11-05 ~00:22 (загрузка ~00:22, zf0-resi14 без патчей, kd подключён)
- C:\Windows\System32\drivers\elishusb.sys 075266c6 → **8658c529** (out\elishusb.sys, Authenticode Valid). Бэкап: планшет `C:\elish\pwr\elishusb.orig-075266c6.sys`, старый файл переименован в `elishusb.sys.p1old`. Перед перезагрузкой Write-VolumeCache C.
- Перезагрузка: break-in kd не работал (связь деградировала после 7 ч простоя) → `shutdown /r /t 0` по SSH → Android → свежий kd → fastboot boot.
- После загрузки: elishusb Running (8658c529), Guard=0, elishbat/PTCC/UCP0/ADSP/PIL OK, ошибок драйверов в System нет.
- Откат: rename `elishusb.sys` → `.p1`, copy `C:\elish\pwr\elishusb.orig-075266c6.sys` на место, Write-VolumeCache, перезагрузка.
- Дальше: вход в MS кнопкой питания под kd (проверка сброса).
- P1 тест MS 2026-11-05: вход 00:25:33 (506) → выход 00:26:13 (507), сон ~34 с, экран off ~6 с, **без сброса**, kd молчит. DripsResidency=0, DripsTransitions=0 (глубокого простоя нет — ожидаемо до P2/P3). Вывод о сбросе MS пока слабый (и на старом elishusb 16:40 04.11 MS прошёл) — нужен длинный сон.
- P1 длинный сон 2026-11-05: 506 00:27:30 → 507 00:32:23, сон 293 с, **без сброса**, ScreenOff=0 (экран не гаснет — дисплеем никто не управляет), DRIPS 0. Память: commit ~3,0 ГБ (MsMpEng ~300 МБ, оболочка ~0,9 ГБ, Edge/WebView/Phone/OneDrive/Taskmgr ~0,7 ГБ, пулы 214+172 МБ), standby ~1,6 ГБ, free ~1,0 ГБ, видно 5,76 ГБ из 6. Идея: elishbl гасит подсветку KTZ8866 по GUID_CONSOLE_DISPLAY_STATE.

## 2026-11-05 ~01:25 — собраны и подписаны mimo elish-dev (перепроверено Haiku, подписал координатор)
| Файл | sha1 | Что |
|---|---|---|
| `data\xe\elish-power\out\elishbl-disp.sys` | afe6b221 (unsigned 81d71af1) | elishbl + PoRegisterPowerSettingCallback (CONSOLE_DISPLAY_STATE/MONITOR_POWER_ON): display off → яркость 0, on → восстановление; FAST_MUTEX против Ramp. Отчёт `elishbl-disp.REPORT.md` |
| `data\xe\elish-gpu\pep\icb3-file\qcpep8250.icb3-b2.signed.sys` | acb46d6f (unsigned 1ef5962e) | qcpep 1216d3ca + в файле: icb3 (9 имён BCM), GEM 0x9100000, QoS ret (0x1315b8), B2 (0x12f0b0 b 0x12f120). Дифф ровно 26 байт + checksum/security. `patch_qcpep.py`, `REPORT.md` рядом |
Проверка elishbl — без перезагрузки (не-PnP, выгружаемый): rename+grant, sc stop/start, лог %SystemRoot%\elishbl.log, сон кнопкой.
qcpep — загрузочный: отдельная загрузка под kd, на начальном break проверить байты без live-патча. Известно: с icb3+B2 elishbat Code 10 (RUN15).

## elishbl-disp — ТЕСТ НЕУДАЧЕН, откат (2026-11-05 01:19–01:25)
- 01:19:47 поставлен afe6b221 (sc stop/start). 01:20:02 лог `display off -> подсветка 0 (было 1063)` — гашение сработало.
- `display on` НЕ пришло (пробуждения 01:20:09, 01:20:50, 01:23:00) — экран остался тёмным. `sc stop elishbl` завис с 01:21:01 (DriverUnload не завершается).
- ГИПОТЕЗА (сильная): ULog (файловый ввод-вывод Zw*) вызывается внутри FAST_MUTEX (IRQL=APC_LEVEL) в PwrSettingCb → файловый I/O на APC_LEVEL виснет → callback «off» не вернулся → «on» не доставлен, PoUnregister в DriverUnload ждёт callback.
- Откат: rename `elishbl.sys` → `.dispbad`, вернул `C:\elish\pwr\elishbl.orig-c4945f7a.sys`, Write-VolumeCache, `shutdown /r` → zf0-resi14. После: elishbl c4945f7a Running, яркость 72%, Guard=0, PD/ADSP OK.
- Исправление: никакого ULog/файлового I/O под мьютексом (логировать после ReleaseFastMutex) или замок на KEVENT (PASSIVE); проверить Ramp (ULog в цикле под мьютексом — та же проблема); запасной канал «экран включён» по 507/\Callback\PowerState.
