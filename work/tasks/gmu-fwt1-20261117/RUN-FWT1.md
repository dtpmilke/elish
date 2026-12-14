# Прогон FWT1: врезка-трасса точка 1 (счётчик входов HFI IRQ 0x1c84) на базе p1x — ПОВТОР подготовлен 2026-11-17 ~21:50 (Qwen)

Вопрос (Codex, план AS6 §3): **доходил ли HFI doorbell IRQ (HOST2GMU) до обработчика 0x1c84 в момент зависания?**
Открыты случаи: (B) IRQ пришёл, Q0 не прочитан; (C) IRQ не дошёл/замаскирован/GMU остановлен.

**Одна переменная против AS6:** прошивка GMU — p1x (1E2BEA09) → **p1y-fwt1** (подписан E6D9CDD2F7D80734D34A5A213F3636D38D368A72; unsigned 0f78d763…, sha256 sys 5904ca20…f94f == MANIFEST). Драйвер-контейнер и реестр не меняются.
Врезка: 0x1c84 → b.w пещера 0x9e00 → переисполнение ldr INFO_0 (0x1807e66c) + инкремент GMU RAM 0x10004500 → b.w 0x1c88. 25 байт, все в загружаемом блобе RVA 0x171790. Сверка: 2 независимых агента ПРИНЯТЬ (35/35, семантика PASS) + Qwen: sha256/diff/hook/cave/возврат по capstone — совпали.

## Попытка 1 (17.11 21:09–21:28, сессия Kimi) — GPU не стартовал, съёма нет
- Подписан 20:51; apply OK (src E6D9CDD2, current p1x, SIGSTATUS Valid, бэкап p1x, Start=4 flush).
- Arm по пайплайну W1/OD3 (debug-cycle + gpu-arm-od3 enable-only): устройство OK/CM_PROB_NONE, **но qcdx не загрузился**: в kd нет QCDX-ENTRY/VOTE-D/POLL-OK/H-OBS (SA/QCR/ENUM — только BasicDisplay на загрузке). Ловушка пустая 420 с (fwt1-trapwatch.log), shutdown 21:28:11 → Android. RESULT не написан.
- [г] Причина: enable-only arm с ЧИСТОЙ загрузки Start=4 не загружает qcdx (в OD3 драйвер уже был резидентен; правило зафиксировано в памяти). Врезка ни при чём — драйвер даже не загрузился.
- p1y-fwt1 остался установленным (rollback не выполнялся), Start=4, маркера автостарта нет.

## Пайплайн повтора (автостарт Start=3, как AS6; маркер AUTOSTART-PENDING штатный)
1. Служебная загрузка: `AUTOSTART_SHUTDOWN=no bash work/tasks/autostart-20261116/autostart-cycle.sh fwt1svc preset-rescue.kd` → CYCLE_READY_FOR_ARM. Сверка базы на цели по SSH: sha1 DriverStore = **E6D9CDD2…** (p1y-fwt1 уже стоит; если другой — STOP, разобрать), Start=4, DISPLAY\DisableExternal=4, потолков нет.
2. Взвод (допуск пользователя + панель): `AUTOSTART_CONFIRM=yes bash work/tasks/autostart-20261116/prep.sh fwt1 arm` → REBOOT_SENT. Гейты prep: sha1 p1y-fwt1 E6D9CDD2 (обновлён, бэкап autostart-prep.ps1.pre-fwt1), сторож E0ACD585, StartOverride absent.
3. Цикл (фон): `AUTOSTART_OBSERVE_SEC=1200 bash work/tasks/autostart-20261116/autostart-cycle.sh fwt1 preset-fwt1.kd` (whitelist/break-watch/маркеры ANCHOR/COUNTER добавлены; validate 27/0).
4. Сразу после старта цикла: `bash work/tasks/gmu-fwt1-20261117/fwt1-trap-watch.sh 900 &` — сам ждёт [HFI-TMO-STOP] (grep out.log каждые 5 с, без монитора), шлёт fwt1-hfi-capture.kdc (съём AS6 + [COUNTER] dd @$t20 L8 + r $t21=C0), снимает ТОЛЬКО ловушку ba и шлёт g. out.log на старте чистый (старых [HFI-TMO-STOP] нет — проверено).
5. **Ложные стопы qcdx+0x78d0 отпускать СРАЗУ вручную** (-Continue): break-watch их не трогает; урок AS6 — заморозка ~5,5 мин съела SSH-окно 420 с.
6. Стоп ловушки ожидается ДО SSH (~55–135 с от загрузки qcdx). bu11 на первом [VOTE-D]: H-OBS, якорь окна ([ANCHOR-1/2] → $t20 = хост-адрес счётчика, [COUNTER-BASE] C0=$t21; либо [ANCHOR-FAIL] → $t20=0). После TRAPWATCH DONE: SSH-up → цикл сам делает cancel (Start=4, маркер снят) → копировать `C:\kd\log\fwt1-*.bin` (ХОСТ) в work/runs → shutdown /r /t 0 → Android.
7. Офлайн-разбор → RESULT-FWT1.md + NEXT.md.

## Ответ эксперимента (дельта счётчика C1−C0, журнал GMU, очереди)
| Наблюдение | Вывод |
|---|---|
| C1−C0 > 0, приёма 0xd7-подобного в журнале нет | IRQ ходят, обработчик до чтения Q0 не дошёл → следующая точка: возврат 0x700c/0x610a со снимком r0 |
| C1−C0 == 0 | IRQ не доходил → случай (C): следующая точка — маркер независимого IRQ (RSC 0x25d0) |
| C1−C0 > 0 и приём проблемного запроса есть | IRQ и чтение работали; зависание ниже (0xa/пересчёт) → точка 3: возврат 0x8536 со снимком S+0x28 |
| [ANCHOR-FAIL] или dd @$t20 по нулю | окно не линейно/не найдено — разбор по журналу @$t18+0x1a48 напрямую; счётчик искать по MANIFEST-формуле в снятом окне |
| Счётчик мёртв, журнал жив | врезка не встала (не тот блоб) — откат, разбор |
| Система/GPU не стартует | откат rollback-p1y-fwt1.ps1 (current=p1y → p1x) |

Риск якоря: preset-fwt1.kd сверяет два хардкод-кандидата хост-окна (0xffffbc01`7f804114 / 0xffffbc01`7f808614 == poi(H+0x1a48)); в новой загрузке база окна может отличаться → ANCHOR-FAIL не ломает съём (остальное снимается), но счётчик придётся искать офлайн в снятом окне/q118.

## Откат
- Деплой: `rollback-p1y-fwt1.ps1` (C:\elish\pkg на планшете; гейт current=p1y-fwt1 E6D9CDD2).
- Артефакты: p1x signed sha1 1E2BEA09 (C:\elish\gpu на планшете + work/dev/signed); бэкап попытки 1 C:\elish\gpu\backup\p1y-fwt1-20261117210900\.
- prep-гейт sha1 обновлён на p1y-fwt1; для возврата к p1x-прогонам восстановить autostart-prep.ps1.pre-fwt1 (или поменять $SHA_DRV).

## Панель (пользователь)
Стол/касание сразу после arm, T0+3, T0+7; время чёрного экрана если будет; замерзание экрана на съём (~30 с) — штатно.

## Журнал выполнения
- [x] фаза 1: служебная загрузка + сверка p1y на цели (E6D9CDD2, Start=4)
- [x] фаза 2: взвод (REBOOT_SENT 22:17:14)
- [x] фаза 3: цикл `fwt1b` + trap-watch; QCDX-ENTRY/SA получены, H-OBS/ANCHOR отсутствуют; первый SA=c0000001 после SMMU-FLT
- [x] фаза 4: ловушка не сработала за 900 с; [COUNTER] и HFI-съёма нет
- [x] фаза 5: cancel + копирование доступных артефактов + shutdown → Android (boot_completed=1)
- [x] фаза 6: [RESULT-FWT1.md](RESULT-FWT1.md); ответ про HFI IRQ не получен, прогон не проверяет врезку

Процедурная правка: autostart-cycle ожидает `preset-fwt1.kd` в `work/tasks/autostart-20261116/`; пресет туда скопирован после первого отказа до загрузки.
