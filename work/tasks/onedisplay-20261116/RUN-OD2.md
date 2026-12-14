# Прогон OD2: повтор базы OD1 (подготовлен 2026-11-17 01:20, НЕ запускался — пользователь остановил работу до завтра)

Вопрос: видна ли картинка с одной целью и повторится ли ранний сбой SMMU (fence < 100), без вмешанной переменной OD1 (15 остановок kd на старте).
Переменных новых нет: p1v 3E7E8100 + DxKMD\DISPLAY\DisableExternal=4 (уже стоит в Windows).
Пресет: preset-od2.kd sha1 64a22dac1b3667cbe85369685c8938cd3331dcd9 = preset-e1df.kd (только путь кольца bu0). validate: TOTAL commands=32 not_ok=0.

## ВНИМАНИЕ: сторож
В Windows остался флаг armed (00:13) без gpu-ok ⇒ на первой загрузке Windows сторож v1 ~через 10 с (часы планшета до синхронизации врут — возможно позже, скачком) отключит GPU0 и перезагрузит. Просить «да» сразу на «возможна холостая загрузка + прогон». Если перезагрузка случилась — дождаться Android, повторить debug-cycle.

## Порядок
1. «да». PATH WinGet platform-tools, adb devices: ELISH_SERIAL в Android.
2. `bash tools/boot/debug-cycle.sh C:/elish-pc/work/tasks/gpu-ring-probe-20261111/preset/preset-od2.kd C:/elish-pc/tools/boot/boot-pep12c.sh` (при «SSH не поднялся» — wait-ssh вручную).
3. Первым делом `bash work/tasks/onedisplay-20261116/od1-obs.sh t0` (флаги, GPU0). Если armed есть — `bash work/tasks/onedisplay-20261116/od1-disarm.sh`.
4. `bash work/tasks/onedisplay-20261116/od1-reg.sh verify` → VERIFY OK (p1v, Start=4, DisableExternal 0x4).
5. Пользователь смотрит на панель С МОМЕНТА arm. `bash work/tasks/gpu-ring-probe-20261111/tools/arm-once.sh od2` (пишет work/runs/od2-offset.txt).
6. Наблюдать без снимков экрана. Конец до T0+8 мин: если SSH жив — od1-disarm.sh; затем `bash work/tasks/onedisplay-20261116/od2-end.sh` (кольца, командное кольцо GPU по H из [SLEEP-OBS], k, !locks; без !stacks) → .reboot (если kd заблокирован — kd-cmd.sh unblock).

## Ответ
| Наблюдение | Значение |
|---|---|
| рабочий стол есть, fence сбоя > 300 или сбоя нет | ранний сбой OD1 случаен; значение принято; дальше A/B p1t/p1s поверх p1v |
| чёрный сразу, CP-ERR/SMMU нет | панель зависит от записи типа 6 ⇒ OD1_GO=1 od1-reg.sh rollback |
| снова fence < 100 | быстрый воспроизводитель «служебного корня» настоящий |
| чёрный сразу и ранний сбой | не разделяется ⇒ контрольная загрузка с откатом значения |
Fence = 2fb7 a2 / afb a1 в кольце L0 (декодер data/xe/elish-gpu/tools/qcdx-ring-decode.py).

## При дедлоке дисплея (по audit-20261117/D-deadlock.md) — руками после od2-end.sh
Из `!locks` взять владельца секции (поток с `<*>`) → `.thread <он>; k` и `!thread <он>`; `dt nt!_KMUTANT` по ctx+0x1098 (если известен ctx). Полный `!stacks` не запускать.
