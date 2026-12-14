# Прогон OD1: убрать фантомную вторую цель вывода через реестр (подготовлен 2026-11-16 23:50, ЖДЁТ «да» пользователя)

Основание: PLAN.md и EVIDENCE.md (агент), READER.md (читатель значений, arm64-reviewer), REVIEW-dword.md (запасной способ 3), CODEX-REVIEW.md (условия Codex), совет advisor.

## Вопрос
Доходит ли `DxKMD\DISPLAY\DisableExternal=4` до фильтра qcdx и остаётся ли после этого одна цель вывода (панель) при живой картинке.
Попутно (без вмешательства): вернётся ли панель после первого сброса GPU при одной цели.

## Переменная (одна)
Реестр: `HKLM\SOFTWARE\QCOM\Drivers\DxKMD\DISPLAY\DisableExternal` = DWORD 4, записан до gpu-arm. Драйвер p1v 3E7E81009ACAC3734811AD84C747D5EFA4E4060E без изменений, QCDX Start=4, ручной arm (автостарт не взводится), QCR-подмена не трогается.
[факт, READER.md] реестр читается раньше ACPI REGR, откат к REGR по каждому значению (DisableMDPBLT=1 останется из REGR), тип только REG_DWORD, снимок реестра один раз при старте qcdx.

## Проверка пресета (выполнено офлайн)
`powershell -NoProfile -ExecutionPolicy Bypass -File C:/elish-pc/work/tasks/nokd-20261115/validate-preset.ps1 -Preset C:/elish-pc/work/tasks/gpu-ring-probe-20261111/preset/preset-od1.kd`
Результат: `TOTAL commands=38 not_ok=0`. **sha1 пресета 42ecdcc01d03d8fb3e8778d118c88083104d0a20.** Отличие от preset-e1df.kd: путь кольца в bu0 и 6 добавленных точек (bu14..bu19; лимиты bu17 0n16, bu18/bu19 0n10 — до arm их задевают чужие адаптеры: в E1dc до arm 2 [SA-DDI-RET], 1 [ENUM-RET], 1 [QCR]).
- Тела bu14..bu19 в настоящем cdb: `bash work/tasks/onedisplay-20261116/od1-engine-test.sh` → `RESULT ok` (счётчики, лимиты, bd, .catch на нулевом указателе, одноразовая точка возврата с командой).
- Байты в точках: `python od1-bytes-check.py <p1v unsigned>` — 5/5 OK.
- Разбор od1-reg.sh на настоящих логах (e1db-reg-Preemption.txt, e1cx-reg-Preemption-set1.txt): `bash od1-reg-parse-test.sh` — строки Start, sys и секция after разбираются.
- Скрипты: check-script.py OK.

## Порядок
1. «да» пользователя. PATH (WinGet platform-tools первым), `adb devices`: ELISH_SERIAL в Android.
2. `bash tools/boot/debug-cycle.sh C:/elish-pc/work/tasks/gpu-ring-probe-20261111/preset/preset-od1.kd C:/elish-pc/tools/boot/boot-pep12c.sh` → CYCLE_READY_FOR_ARM (stray break — `kd-send.ps1 -Continue -Force -KdDir C:/kd -ClearBlock`).
3. `bash work/tasks/onedisplay-20261116/od1-obs.sh t0` (до arm, только чтение: база путей вывода с BasicDisplay; флаги — ожидание `armed`/`gpu-ok` отсутствуют, GPU0 не Disabled). Затем `bash work/tasks/onedisplay-20261116/od1-reg.sh read` → ожидание `READ OK: p1v, Start=4, DisableExternal отсутствует`. Любой STOP — прогон не продолжать.
4. `OD1_GO=1 bash work/tasks/onedisplay-20261116/od1-reg.sh apply` → ожидание `APPLY OK: обратное чтение DisableExternal REG_DWORD 0x4`.
5. `bash work/tasks/gpu-ring-probe-20261111/tools/arm-once.sh od1` (ровно один gpu-arm). T0 = время ARM_RC.
6. Сразу: разбор kd-лога (точки ниже). Снимков экрана НЕТ (CopyFromScreen — спусковой крючок).
7. Пользователь: осмотр панели после arm. ПОСЛЕ осмотра: `bash work/tasks/onedisplay-20261116/od1-obs.sh t1` (QueryDisplayConfig — тоже наблюдатель). Затем пользователь провести пальцем по рабочему столу (как в A1). Записать время касания, первый [CP-ERR]/[SMMU-FLT], сброс (пары DbgkWerCaptureLiveKernelDump), состояние панели после сброса, жив ли SSH. При чёрном экране и живом SSH — `od1-obs.sh t2`.
8. Конец НЕ ПОЗЖЕ T0+8 мин (сторож: gpu-arm пишет armed, gpu-ok нет ⇒ на T0+10 мин отключит GPU и перезагрузит). Перед концом, пока жив SSH: при неуспехе `OD1_GO=1 od1-reg.sh rollback`; при успехе значение оставить. Затем `bash work/tasks/onedisplay-20261116/od1-disarm.sh` (штатный `gpu-arm.ps1 -Disarm`: Start=4, снимает armed; ожидание `armed: absent`).
9. `bash work/tasks/onedisplay-20261116/od1-end.sh` (break, кольца L0/L1/L2 → od1-ring-end-l*.bin, стек, !locks, !stacks 2 qcdxkm8250) → `.reboot` → Android → `adb devices`.
Без break до шага 9. Без ed/kc/MMIO.

## Наблюдения, дающие ответ
| Точка | Ожидание при успехе | База (без ключа) |
|---|---|---|
| [DISP-RD1] | w0=0, [sp+4]=1 | то же |
| [DISP-RD2] | w0=0, `00000001 00000004` | `00000001 00000000` |
| [DISP-FILTER] | x26≠0, w19=1, [x20+0x18]=1, `00000001 00000004` | w19=2 |
| [QCR-RET] (`python parse-qcr-ret.py <kd.log> --expect-children 2`) | 2 записи: панель uid 0 + Other 0x8000 | 3 записи |
| [ENUM-RET] dd @x19+0xa90 L2 | `00000002 00000001` (детей 2, источников 1) | 3 и 2 |
| [STP] | только w1=0 w2=0; [STP-RET]=0 | (0,0) и (1,6) |
| [DPM-RET], [INIT-RET], [SA-DDI-RET] | 0 | 0 |
| od1-obs t1 | один активный путь, tgtId=0; в ALL нет tgtId=1; устройство Monitor одно | базы на 16.11 нет (критерий вспомогательный) |
| кольцо L0 в конце | 0x4fa не доминирует | 248–252 из 256 (E1db live, E1df end) |
| панель (пользователь) | рабочий стол как в A1 | — |

## Исходы
| Исход | Значение | Дальше |
|---|---|---|
| FILTER w19=2, RD2 `1 0` | значение не прочитано (ключ/форма «DISPLAY\\») | rollback; способ 3 (dword в драйвере, REVIEW-dword.md PASS с оговорками) |
| FILTER w19=1, но QCR 3 / ENUM 3,2 | N не упал | rollback; разбор 0xafb30/0x2c0fa4 |
| 2/1, панель жива, 0x4fa нет | успех | оставить значение; отдельной загрузкой убрать QCR-подмену (панель = INTERNAL); затем автостарт |
| c01e0305 / c01e0326 / 0xf78, адаптер не стартовал | компоненты питания / источники / индекс | rollback; разбор по PLAN.md §3 |
| 2/1, панель чёрная или половина | ресурсы пути привязаны к записи типа 6 | rollback; вариант «цель 1 неподключена» |
| сбой SMMU/сброс повторился, панель вернулась | положительный результат для восстановления | записать отдельно |
| сбой SMMU/сброс повторился, панель чёрная | фантом не причина чёрного экрана | стек на конечной остановке (DdiSetTimingsFromVidPn → qcdx+0x28f510, поток +0xd9e00/+0xdb85c) |

## Откат
`OD1_GO=1 bash work/tasks/onedisplay-20261116/od1-reg.sh rollback` (удаляет только значение; верно, т.к. шаг 3 требует, чтобы значения не было). Если SSH мёртв к концу прогона — значение остаётся, но QCDX Start=4: следующая загрузка Windows идёт без qcdx, rollback выполняется там.

## Сторож (v1 E0ACD585, на планшете)
- Сейчас (после отмены A1): armed и gpu-ok отсутствуют ⇒ до arm сторож ничего не делает.
- gpu-arm пишет armed и перезапускает задачу ⇒ на T0+10 мин: pnputil /disable-device GPU0, armed удаляется, shutdown /r /t 30. Поэтому конец до T0+8 мин.
- Если к концу SSH мёртв (чёрный экран + дедлок): armed остаётся ⇒ на СЛЕДУЮЩЕЙ загрузке Windows сторож через ~10 с отключит GPU0 и перезагрузит (одна лишняя перезагрузка; gpu-arm.ps1 и autostart-prep снова включают GPU0). Учесть при следующем прогоне.
- gpu-ok и сам сторож этот прогон не трогает.

## Чего этот прогон НЕ лечит
Сбой SMMU «служебный корень» (~1–2 мин), чёрный экран после сброса, порча текста. Ожидается, что сбой SMMU повторится.

## Результат осмотра панели после gpu-arm
2026-11-17 ~00:15: чёрный экран (сбой SMMU через 1,3 с после старта, затем сброс и дедлок дисплея). Итог прогона: nokd-20261115/PLAN.md «OD1».
