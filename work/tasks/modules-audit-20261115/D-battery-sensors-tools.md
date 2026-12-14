# Этап 2, группа «батарея / датчики / кнопки / камеры / наблюдатели / инструменты»

Конвенция: утверждение без пометки = факт по указанному артефакту (путь:строка или sha1); **[гипотеза]** — моё предположение; «было (дата)» = история на другом образе, не доказательство текущей работы. Серийник, MAC, IP, имена и e-mail в отчёте не воспроизводятся (отчёт может уйти в docs/) — только путь, строка, тип данных.

## Короткий вывод
- Последний chg-ctl* = **chg-ctl6** (собран, подписан, 08.11 лежал на диске Windows). У elishbat две расходящиеся ветки исходника; ctl6 НЕ содержит правок «pwr» и A1 (см. 1.1).
- Из моих модулей после 08.11 есть один артефакт: `work/tasks/baseline-audit-20261112/full-soid3.txt` (12.11 17:06). В списке Error (если строки 2–70 — он, см. «Расхождение» в разд. 2): elishsleepst, elishtsens, elishgpu, elishdod; elishbat/nvtbb/elishnt там нет. Живых проверок питания, датчиков, чехла на текущей сборке нет.
- elishnt = наблюдатель nt-глобалов (PPM/PDC/сон), **не тач** (тач = nvtbb, Novatek NT36523).
- Ключи/сертификаты лежат вне secrets/; в `.git` подпроекта elish-windows — ФИО и e-mail автора (раздел 1.3).

## 1. Три прямых ответа
### 1.1 Какой chg-ctl* последний, установлен, что делает
- Собран: `work/dev/chg-ctl6/out/elishbat-chgctl6.unsigned.sys` sha1 1208e38f… (26624 Б); подписан: `work/dev/signed/elishbat-chgctl6.sys` ff55a0a9… (28928 Б), SIGNED.md:18.
- Установлен на диск 06.11 10:34 (CHECKPOINT.md:258); проверен 06.11: ПК (SDP) ICL 0x0A = 500 мА, настенный (DCP) 0x1E = 1,5 А, ChgTempCtl=0 (CHECKPOINT.md:262,264) — история.
- На разделе Windows 08.11: `work/tasks/wifi-touch-restore-20261108/drv/elishbat.sys` sha1 ff55a0a9aacf291f… = ctl6. Там же `elishdiag.txt:45`: ROOT\ELISHBAT\0000 CM_PROB_FAILED_START (причина не записана). **[гипотеза]** сработал Guard=1 после BSOD; поддержка: RESULT.md того же каталога, факт 5 — службы отличаются от бэкапа только `Gpu_Err`, `Guard`, `Sleep_T` (не сказано, чей Guard). 12.11: ROOT\ELISHBAT нет в списке Error (full-soid3.txt:2-70) — факт; «значит запущен» — гипотеза.
- Что делает: WDM battery miniclass Windows (battc.lib), две ячейки bq27z561 по программному I2C; запись в SMB5 PM8150B (SPMI SID2): ICL по типу APSD (SDP 0x0A / DCP 0x1E), pet watchdog, Guard, Stop без Zw*, KMUTEX, SetIclSafe перед восстановлением. Ключи реестра ChgCtl, ChgTempCtl, ChgIclForce, ChgDump. ChgTempCtl=1 не проверялся («НЕТ», SIGNED.md:18). `pnputil /restart-device` для драйвера запрещён (COMMANDS.md:150).
- Исходник: `work/dev/chg-ctl6/src/elishbat.c` sha1 7b285cb7… (73 КБ, 1390 строк) + `build-chgctl6.sh/.ps1` (clang+lld-link ARM64, WDK 10.0.28000 из `~/winsdk`, без подписи); `out/sha1` совпадает.
- **Две ветки elishbat (важно):**
  - Ветка CHG (установленная): `data/share/src/elishbat/elishbat.c.pre-pwr` 24fffe5f = установленный 438e1532 (CHECKPOINT.md:211) -> chg-probe2/3 -> ctl -> ctl2…ctl6 (по «База:» в шапках REPORT). В ctl6 нет `DispOff`, `PwrCb`, `B->Err` (grep = 0), `ReadCell` возвращает VOID, Guard снимается безусловно (`elishbat.c:993`).
  - Ветка PWR (не влита): `data/share/src/elishbat/elishbat.c` 761916e6 (04.11: остановка опроса при погашенном экране, обрыв зависшей шины, I2C на PASSIVE) -> `work/dev/fixes/elishbat/elishbat.c` 56bf42c0 (A1: Guard после 3 ПОДРЯД успешных опросов) -> `signed/elishbat-a1.sys` 07102a60 (SIGNED.md:4). Записи об установке не нашёл **[гипотеза: не ставилась]**.
  - Следствие: `data/share/src/elishbat` не «устарел», а боковая ветка; решить до релиза, что влить в ctl6 (pwr-часть про выключенный экран важна для сна — **[гипотеза]**).
- Прочие копии (старее): `data/xe/elish-wifi/elishbat/elishbat.c`, `data/xe/elish-windows/drivers/elishbat/elishbat.c`, `elish-release/elish-drivers-1.1/src/elishbat/elishbat.c` (все = pre-pwr 24fffe5f), `data/xe/elish-release/elish-drivers-1.1/battery/elishbat.sys` 438e1532; `data/xe/elish-power/out/elishbat-pwr.sys` 40c08746 — по имени сборка ветки PWR **[гипотеза]**.

### 1.2 Каталоги work/dev «не в релиз» (только пометка; удалять нельзя, KNOWLEDGE.md:26)
**(а) Итерации, заменённые следующей** (доказательство — «База:» в REPORT, diff между версиями, SIGNED.md, хеш на диске 08.11):
| каталог | чем заменён |
|---|---|
| chg-probe, chg-probe2, chg-probe3 | пробы; probe2 повесила BattC (CHECKPOINT.md:214), probe3 исправила, база chg-ctl = probe3 (chg-ctl/REPORT.md:3) |
| chg-ctl, ctl2, ctl3, ctl4, ctl5 | каждая база следующей (REPORT, `chg-ctl5/*.diff`, `chg-ctl6/*.diff`); подписаны только ctl2 (стояла 05–06.11) и ctl6 |
| backlight | `backlight2/diff-vs-prev.txt` — вероятно diff v1->v2 **[гипотеза]**; bl2 = `backlight2/out` CC78B706 -> signed a7e4951e = на диске 08.11 |
| thermal-ctl (tc1), thermal-ctl2 (tc2), d4-tsens | tc3 берёт исходник tc2 (thermal-ctl3/REPORT.md); на диске tc3 7b4fd8ec; tc1 не подписывался |
| elishnt, elishnt-r7, team-elishnt-r8, r8c, r8d, r8e, r9 | r10 = r9 + raw ring records (SIGNED.md:54); на диске r10 451a03d3 (= `signed/elishnt-r10.sys`). r8 (из r8e) давал WHEA 0x124, «DO NOT INSTALL» (SIGNED.md:51). r8, r8c, r8d — промежуточные **[гипотеза]** |

**(б) Не итерации, но не в релиз:** `pack1` (06.11, пакетная установка + 73 разовых скрипта; из него брать идею `pack-install/rollback`), `pack2` (07.11, ответ на падения), `towin` и `towin-uefi.zf0-resi14.img.bak` (APK пишет UEFI в boot_b, `MainActivity.java:30`; противоречит «boot_b не закреплять»), `slotb` (DESIGN.md, правка GPT, не реализовано), `_dstest` (t.txt 16 Б), `kd-harness-bug`, `kd-harness-v3` (песочницы; результат — `tools/kd-v3`), `elishpep-lab` (не подписан, «второй PEP не поддерживается»), `elishobs` (не запускался).

**(в) Не определено:** `sleep-ready` (06.11: скрипты питания/задач сна) — делает иное, чем `sleep-measure` (07.11, замер); заменой не считать.

**Не мёртвые:** `fixes/elishusb` (A6, подпись 3bbcc047, не ставился) и `fixes/elishlink` (A4/A5, подпись 17a9b6d5, не ставился) — их правок нет в data/share/src; `fixes/elishbat` — ветка PWR+A1 (см. 1.1).

**Обратные ссылки на «мёртвые»:** `work/dev/signed/sign*.sh` ссылаются на chg-ctl2, chg-probe2/3, thermal-ctl2/3, elishnt, elishnt-r7, team-elishnt-r8e/r9/r10, aoss-stats (путь к unsigned-входу). Не ссылаются (только по шаблону `work/dev/<имя>`; ранние `sign*.sh` могут задавать путь иначе — `fixes`, `backlight2`, `d4-tsens` тем же grep не найдены, хотя их выходы подписаны): chg-probe, chg-ctl, ctl3–5, thermal-ctl, team-elishnt-r8/r8c/r8d.

### 1.3 Находки, мешающие публикации (путь: что)
**Ключи/сертификаты вне secrets/ (не открывал):**
- `data/xe/elish-wifi/elish-sign.pfx`, `leaf.cer`, `root.cer` — тест-подпись проекта.
- `data/xe/elish-gpu/work/v2j-20261103/elish-test-root-2015.{cer,pem}`, `signing-chain.pem`.
[redacted]
- `data/xe/elish-ssh/admin_key.pub` — ed25519, комментарий без имени, но это ваш публичный ключ.
- Чужое: `work/dev/elishpcie-gpio20/winsdk/…` (848 МБ WDK/SDK Microsoft, внутри Microsoft-овские тест-.pfx), `work/dev/chg-ctl5|6/.toolchain` (по 76 МБ), `data/xe/elish-ssh/OpenSSH-ARM64.zip` (Win32-OpenSSH).
- Пути на закрытый ключ/сертификат подписи: `~/nvtbb-cert2` в `work/dev/signed/sign*.sh`, `build.sh` у `data/share/src/{elishbat,elishipcc,elishlink,elishbl,elishusb}`, `data/xe/elish-epss/build.sh`, `work/dev/fixes/*/build.sh`, `d4-tsens`, `backlight*`; `secrets/elish_ed25519` в `tools/remote-ps.ps1`, `tools/boot/wait-ssh.sh`, `work/dev/pack1/pack-push.ps1`, `devstatus.ps1:81`; `~/.ssh/elish_ed25519` в `data/xe/elish-ssh/{t,tps,vps}.sh`. Подпись из сборочных скриптов убрать.

**Персональные данные:**
- `data/xe/elish-windows/.git/logs/HEAD` и `logs/refs/heads/main`: ФИО и e-mail автора коммита (в объектах тоже). Этот .git основой релиза не брать; в новом репо задать `user.name`/`user.email`.
- Логин пользователя Mac: `data/xe/elish-audit/tools/drivers.txt:16`. Логин и имя ПК: пути `C:/Users/…` в `tools/boot/*.sh`, `work/dev/towin/build.ps1:3`, `work/dev/chg-*/out/build.log` (/home/…/winsdk), `work/dev/sleep-measure/evidence/*.txt`.
- Серийник планшета: `tools/boot/boot-*.sh` (9) и `esp-{stage,write,preflight-ro}.sh` (всего 12 файлов), `tools/backup/README.md:6`, `data/xe/elish-ssh/reboot-img.sh:6`, `work/dev/towin/src/…/MainActivity.java:28`, `work/dev/devstatus/devstatus.ps1:78`.
- MAC Wi-Fi: `tools/wifi-mac/set-mac.cmd:2,6`, `tools/boot/wait-ssh.sh`, `work/dev/devstatus/devstatus.ps1:77` (+ qa/fixtures), `docs/AUDIT-2026-11-03.md:29`.
- IP 192.0.1.x и HostKeyAlias: `tools/remote-ps.ps1:1,6`, `tools/boot/wait-ssh.sh:5-6`, `tools/touch/rps.sh:4`, `data/xe/elish-ssh/{t,tps}.sh`, `work/dev/pack1/pack-push.ps1`, `work/dev/pack2/pack2-push.sh`, `work/dev/devstatus` (39 файлов, 145 совпадений). 192.0.64.x (ВМ на Mac): `data/xe/elish-ssh/vps.sh`, `data/xe/elish-link/kdeem.py:56`.
- `docs/CHECKPOINT.md` (строки 18, 26, 36, 341 и др.): IP и путь к ключу SSH, серийник, MAC, команды с ними; `docs/AUDIT-2026-11-03.md:29`: MAC.
- Имя планшета в Windows: `data/xe/elish-power/snap/sleepstudy-2026-11-04.html`.
- Калибровки конкретного устройства: `data/xe/elish-sensors/persist/` (162 файла: acc_caldata, gyro_caldata, Lux_F_channel_data).

**Прочее:** `work/dev/signed/SIGNED.md` в смешанной кодировке (UTF-8 и CP1251, строки 29–41, CRLF/LF) — перекодировать. В SIGNED.md нет строк про `elishtsens-tc3.sys` (7b4fd8ec, именно он на диске) и `elishbat-chgprobe3.sys` (6bcf0899) — файлы в signed/ есть (`grep -a -c` = 0). `tools/llm-proxy`, `patch-*.yml`, `team-*`, `hermes-scout.sh` — личная оркестрация агентов.

## 2. Таблица модулей
| модуль | что | статус | доказательство | исходник / версия | публикуемость | до релиза |
|---|---|---|---|---|---|---|
| **elishbat** батарея + зарядка | наш код | батарея и зарядка по APSD было (05–06.11); 08.11 на диске ctl6, но FAILED_START; 12.11 не в Error; живой проверки нет | CHECKPOINT:262,264; `drv/elishbat.sys` ff55a0a9; elishdiag:45; full-soid3:2-70 | `work/dev/chg-ctl6/src/elishbat.c` 7b285cb7; сборка WSL clang + WDK | исходник да; лицензию сверить: в комментариях (`elishbat.c:403,692`) ссылки на Linux qpnp-smb5/smb5-lib (GPL-2.0), копирование констант не проверял **[гипотеза]**; .sys нет | решить слияние PWR/A1 в ctl6; живая проверка (%, SDP/DCP, Guard); INF/установка; README: не restart-device, ChgTempCtl=1 не проверен |
| **elishsleepst** счётчики AOSS | наш, RO | 12.11 в Error (full-soid3:60), причина не записана; значения были =0 (06.11) | CHECKPOINT:266; PLAN-2026-11-08 §0; на диске db87b1d1 | `work/dev/aoss-stats/elishsleepst.c` b833851a | исходник да | выяснить причину Error; подтвердить, что нули реальные, а не ошибка адресов |
| **elishtsens** TSENS + ограничитель; **elishepss** | наш | не подтверждён: 08.11 FAILED_START (elishdiag:101); 12.11 в Error (full-soid3:67); CPU-HANDOFF.md:7 (Guard=1, ThermCtl=1, epss Start=4) | см. «Расхождение» ниже | `work/dev/thermal-ctl3/src/elishtsens.c` c5ddcd13; `data/xe/elish-epss/elishepss.c` 32002e68; на диске tc3 7b4fd8ec, epss bdfed7f5 | исходники да | снять Guard/ThermCtl/Readings на живой (план в CPU-HANDOFF); один писатель EPSS |
| **elishbl** подсветка KTZ8866 | наш | было (bl2 на диске 08.11) | PLAN-2026-11-08 §0; a7e4951e | `work/dev/backlight2/elishbl/elishbl.c` 6a4a26f0 (в data/share/src 01.11 ab908fa5 — база, не bl2) | да | канон; яркость при активном qcdx (PLAN-FINAL §3) |
| **elishdod** KMDOD | **правка Microsoft BDD sample** (`bdd.cxx`: © Microsoft 2010) | отключён намеренно; 12.11 Error (full-soid3:79) | journal:90 | `data/share/src/elishdod` | только как патч с атрибуцией MS | не в v1 |
| **elishusb** USB device VBUS-override | наш, не-PnP | device-режим было (02.11); host/OTG нет | journal:41; AUDIT-2026-11-03:42; на диске P1 8658c529; A6 3bbcc047 подписан (SIGNED:5), не ставился | `data/share/src/elishusb/elishusb.c` ecdb8a10 (P1 — **[гипотеза]**, пересборку не делал); A6 `work/dev/fixes/elishusb/elishusb.c` 95d94601 | исходник да | канон A6, проба одной загрузкой; host/OTG не обещать |
| **elishlink** служба USB-gadget + `elish-link/elink.py` (клиент для Mac) | наш | было на Mac (02.11); A4/A5 подписан (SIGNED:7), не ставился | journal:40-41 | `data/share/src/elishlink/elishlink.c` b7f23930; A4 `fixes/elishlink/elishlink.c` 50003dd4 | драйвер опц.; клиент (macOS libusb) нет | не в v1 |
| **elishipcc** IPCC->SPI мост для qcglink | наш KMDF | на диске d19d01a7 (08.11); работа «в составе звука/ADSP» — **[гипотеза]** | `drv/elishipcc.sys`; `data/share/adsp/elishipcc.sys` | `data/share/src/elishipcc/elishipcc.c` 4548225d (3 идентичные копии) | исходник да; зависит от пропатченного qcglink (Qualcomm) | канон; IPCC-маршрут для SLPI не сделан |
| **elishnt** r10 | наш, RO-наблюдатель nt-глобалов | на диске r10 (08.11); работа не проверена; 07.11 «Start=4» (CHECKPOINT:325) | SIGNED:54; `drv/elishnt.sys` 451a03d3 | `work/dev/team-elishnt-r10/src/elishnt.c` bc86bdc1; RVA ntoskrnl зашиты, gate UBR {4343,4349} (`elishnt.c:253`) | как исследование | не в v1: на другой сборке/26H2 не заработает |
| **elishobs** RO cmd-db/RSC/PDC/AOSS | наш | не начато: не подписан, не запускался | elishobs/REPORT.md:4; CHECKPOINT:294; нет в SIGNED.md | `src/elishobs.c` 8168e6bb; unsigned dda82dc3 | возможно | не в v1 (читает MMIO, риск SEA) |
| **SLPI / датчики / автоповорот** | пакет kona + прошивка Xiaomi, своего кода нет | не начато: только план, записей о загрузках B1–B6 нет (CHECKPOINT:75-95,339,379) | `data/xe/elish-sensors/PLAN-SLPI.txt` («ничего не применялось») | `fw/slpi-elish.mbn` 192f27b6; `acpi/elish-v8d-slpi-DSDT.aml` 0971440c; `pep/…slpi.signed.sys` 8be43d91 (подписан агентом, не перепроверен, CHECKPOINT:79) | PLAN-SLPI.txt, SCSS_STA.asl, reg/*.ps1 да; mbn, pkg/, pep/, persist/ нет | в v1 «не поддерживается» |
| **Камеры** | своего кода нет | не начато | PLAN-FINAL §4; `find data/share/drv/kona -iname "qccam*.sys"` = 0, в Camera лишь .inf/.bin/.cat | — | нет | сенсоры (факт, `data/xe/elish-android-root/elishdump/getprop.txt:1137-1138`): back_main=ov13b10, back_depth=hi556, front_main=ov8856; номера строк DT — из отчёта агента `archive/cleanup-20261110/work/deepseek/*hw-camera2.answer.md`, сам DT не перепроверял; CHECKPOINT:339 и :379 называют разные камеры, не противоречие; в v1 «не поддерживается» |
| **fixes** (A1–A6) | наши правки к четырём драйверам | A1 elishbat (ветка PWR), A6 elishusb, A4/A5 elishlink — подписаны, не ставились; A2/A3 nvtbb — чужая группа | SIGNED:4,5,7; `fixes/REPORT.md` | `work/dev/fixes/{elishbat,elishusb,elishlink}/` | исходники да | решить слияние с каноном; пока единственный источник A6/A4/A5 |
| **slotb** | проект пометки слота boot_b (правка GPT) | не начато, «НЕ реализовано» | `slotb/DESIGN.md` | — | нет | не в релиз (запись GPT, противоречит «boot_b не закреплять») |
| **towin** APK «Загрузить Windows» | наш APK | было (05.11 11:57 «работает end-to-end», CHECKPOINT:155); пишет UEFI в boot_b | `MainActivity.java:30,92` | `work/dev/towin` (+ `uefi.img` 2 МБ внутри) | нет (jks, серийник, прошивка boot_b, бинарь UEFI) | не в релиз |
| **sleep-measure / sleep-ready** | наши PS-скрипты замера и настройки сна | история (06–07.11); результат замеров — 1,4–1,5 Вт, физического DRIPS нет (PLAN-2026-11-08 §0) | sleep-measure/REPORT.md | `work/dev/sleep-measure/measure-{start,end}.ps1`; `work/dev/sleep-ready/*.ps1` | после очистки (имя ПК в evidence/) | стык со сном; не ориентир по текущему состоянию |
| **elishpep-lab** | лабораторный PEP/LPI-модуль | не подписан; вывод REPORT: «второй PEP не поддерживается» | `elishpep-lab/REPORT.md`; CHECKPOINT:294 | `work/dev/elishpep-lab/src/*.c` (unsigned 8c0d870d) | нет | не в v1 |
| **Кнопки/чехол** холлы TLMM110/121 -> LID0/CONV (SSDT ELSHHALL) | наш ASL + патчер DSDT | было «работает» (AUDIT-2026-11-03:49); CHECKPOINT:379 и PLAN-2026-11-08 этап C.6 числят холл как «сделать» — не согласовано; текущий образ не проверен | AUDIT:49 | `data/xe/elish-acpi/elish-buttons-SSDT.asl` a891bc43 (= elish-windows/acpi/v7), `elish-buttons-patch.py`; собранный `data/xe/elish-cpuidle/v8b-acpi/SSDT_ELSHHALL_26a.aml`. Каталога `data/xe/elish-buttons` нет | ASL да | проверить наличие в текущем образе (стык с ACPI); LWAK=1 (пробуждение чехлом) не проверен |
| **devstatus** | наш RO-инструмент (PS 5.1) | работает (QA 93/93, 07.11) | devstatus/PROGRESS.md; sha1 143b5edc | `work/dev/devstatus/devstatus.ps1` | да после очистки дефолтов (строки 74-82) и fixtures | параметризовать; PROGRESS/RESEARCH не публиковать |
| **pack1/pack2** | скрипты установки на планшет | история | `pack-install.ps1` f7a87a48 | — | pack-install/rollback после очистки хешей/IP | основа воспроизводимой установки (PLAN-FINAL §5) |

**Расхождение по elishtsens/ELISH в списках 12.11:** `error-devices.txt` (15:57, 52 стр.) и `error-devices-soid3.txt` (16:58, 45 стр.): `grep -i ELISH` — только ELISHDOD (`error-devices.txt:45`); это согласуется с CPU-HANDOFF.md:7. `full-soid3.txt` (17:06): шапка `error=69`, до `--- GPU/display` (строка 71) ровно 69 записей, среди них ELISHDOD:50, ELISHSLEEPST:60, ELISHTSENS:67, ELISHGPU:68 (что строки 2–70 — список Error, вывод по совпадению числа). Чем отличаются фильтры, не установлено; если строки 2–70 действительно список Error, CPU-HANDOFF:7 («в списках 12 ноября записи нет») расходится с `full-soid3.txt:67`.

**Общее до релиза (по моей группе):** (1) лицензии: в исходниках есть опора на Linux — `elishsleepst.c:56` (rpm_stats.c), `elishepss.c:7` (qcom-cpufreq-hw), `elishipcc.c:47`, `elishusb.c:6` (dwc3-qcom), `elishbat.c:403,692` (qpnp-smb5/smb5-lib); для каждого сверить, ссылка это или перенесённый код (GPL-2.0). (2) `SIGNED.md` неполон (нет tc3 и chgprobe3) и в смешанной кодировке. (3) Для нового репозитория задать `user.name`/`user.email`; не наследовать `.git` из `elish-windows`. (4) Убрать из сборочных скриптов подпись и пути `~/nvtbb-cert2`, `~/winsdk` заменить параметром.

## 3. Инвентарь инструментов
| путь | что | локальные зависимости | публикуемо | заметка |
|---|---|---|---|---|
| `tools/kd-v3/` | **текущий** харнес KD (kdwrap, kd-send, kd-start, kd-cmd.sh, preset-example.kd) | корень `C:\kd` параметром; личных данных не нашёл | да | его зовёт `tools/boot/debug-cycle.sh` |
| `tools/kd/` (v2), `kd-v3.bak-20261111-…` | старый харнес / бэкап | — | нет | **[гипотеза]** v2 заменён v3; COMMANDS.md:73 ещё ссылается на `tools/kd/kdwrap.ps1` |
| `tools/boot/` | fastboot boot, ESP снимок/запись (`esp-write.sh` ПИШЕТ ESP, с хеш-гейтом), `debug-cycle.sh`, `wait-ssh.sh` | серийник (12 файлов), путь adb в профиле пользователя, IP, MAC, ключ | после параметризации | 9 `boot-*.sh` различаются образом — свести в один |
| `tools/backup/` | бэкап win через adb dd+nc | серийник в README | после очистки | — |
| `tools/wifi-mac/`, `remote-ps.ps1`, `touch/rps.sh` | разовые и ssh-ранеры | MAC, IP, ключ | нет | — |
| `tools/gpu-*.ps1`, `patch-e4.py` | деплой/проверки старых qcdx | — | нет (история GPU) | стык с GPU |
| `tools/check-script.py`, `driver-checks.ps1`, `fix-agent-encoding.py` | dev-помощники | — | первые два возможно | fix-agent-encoding правит `.claude/agents` — личное |
| `tools/llm-proxy/`, `patch-*.yml`, `team-*`, `hermes-scout.sh` | оркестрация LLM-агентов | внешние шлюзы | нет | не часть проекта |
| `tools/ghidra/` (879 МБ), `tools/dl/`, `tools/acpica/` и `android-home/` (пусты) | чужие дистрибутивы | — | нет | дать ссылки; в dl есть «iasl из choco nupkg — не использовать» (CHECKPOINT) |
| `data/xe/elish-ssh/` (28 файлов) | zsh-скрипты эпохи Mac (hangwatch, kdcmd, vps -> ВМ WinDbg), ps1 для планшета (ssh-setup, bcd-numproc, startoverride-fix, pep-params-restore), *-sites.txt, admin_key.pub, OpenSSH zip | пути Mac, 192.0.64.x, `~/.ssh` | нет (отдельные ps1 как справка) | заменено tools/kd-v3 и Windows-native (**[гипотеза]**) |
| `data/xe/elish-tools/` | `hivefind.py` (смещение REG_DWORD в hive; независим), `hivepatch.sh` (Mac/lima), `mkrepo.py` (сборка локального репо; Mac-пути, список SECRET_NAMES) | Mac | hivefind да | mkrepo — образец «что не коммитить» |
| `data/xe/elish-audit/` | поиск зашитых констант SM8150 в kona (packscan.py, chipinfo.py, patch_pe.py…), scan/*.tsv, patches/*_chipinfo.json | `/Volumes/elishbuild/…`, логин Mac | скрипты после замены путей; scan/patches — смещения в бинарях Qualcomm, **[гипотеза]** производные, осторожно | — |
| `data/xe/elish-link/` | elink.py, kdeem.py (Mac libusb; мост KDNET-EEM) | 192.0.2.1 | нет | устарело: kd на ПК нативно (CHECKPOINT «Где мы») |
| `data/xe/elish-release/` (1.0, 1.1, zip 30 МБ) | прежний пользовательский релиз с install.cmd и README | — | **нет как есть**: внутри UEFI v5h, qcwlan6800sc81.sys, nvtbb rel12, elishbat 438e1532 | README/install.cmd — образец |
| `data/xe/elish-power/` | старые сборки (elishbat-pwr, nvtbb-*), PD-пакеты qcpmictcc/qcusbctcpm | — | нет (бинарники) | — |

## 4. Не удалось проверить
- Состояние батареи, зарядки, ограничителя, датчиков, чехла на текущей загрузке; не ставился ли после 08.11 другой elishbat (hive не разбирал).
- Входит ли SSDT ELSHHALL в текущий образ (FV сжат; LID0 в доступных списках не отражён).
- Что 08.11 стоял Guard=1, а не иная причина FAILED_START; не ставилась ли ветка PWR/A1.
- Дословную пересборку ctl6 и P1 elishusb (WSL/WDK не запускал); лицензионную чистоту констант SMB5 (сравнения с Linux не делал).
- `.git` elish-windows: смотрел только `logs/`; полный скан data/ на секреты не делал (мои каталоги и tools/).
- Стыки (qcpep*, d1–d3*, p1*, gpu-*, wifi-*, nvtbb-*, bt-d3, d5-audio, dsdt-lpi, elishgpu*, elishpcie-gpio20) не анализировал.
