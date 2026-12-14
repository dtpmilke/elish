# Прогон OD3: enable-only arm (подготовлен 2026-11-17 ~11:05, допуск пользователя «да давай» ~11:00)

Вопрос: стартует ли qcdx и остаётся ли работать при arm через disable→enable БЕЗ restart-device?
Основание: OD2 (RESULT-OD2.md) — 1-й StartAdapter w0=0 (стол+тач, ENUM 2/1), 2-й после restart-device
w0=c0000001 (GMU 497/c88/e91 → выгрузка драйвера). Гипотеза: стоп работающего экземпляра оставляет
GMU в состоянии, из которого быстрый повторный старт не выходит; старт из disabled-устройства чистый.

**Одна переменная: процедура arm.** База та же: p1v 3E7E8100 + DisableExternal=4 (стоит), драйвер/реестр не меняются.
Откат процедуры: оригинальный gpu-arm.ps1 на планшете не трогается; следующий прогон — штатный arm-once.

## Пресет и проверка
- preset-od3.kd sha1 `798c9c6d34cd03b23d82c8e5eb0c741cd1a99154` (= preset-od2, только путь кольца bu0 → od3-ring-sa.bin).
- Проверка: `validate-preset.ps1 -Preset …preset-od3.kd` → **TOTAL commands=32 not_ok=0** (выполнено при подготовке).

## Arm-скрипт (создаётся ПОСЛЕ SSH-up, до arm)
1. scp текущий `C:\elish\gpu\gpu-arm.ps1` → work/runs/od3-gpu-arm-current.ps1 (только чтение), прочитать.
2. От него создать `gpu-arm-od3.ps1` (в этой папке): единственное отличие — вместо `pnputil /restart-device`:
   - гард: если Status=OK и Problem=0 (драйвер работает) — STOP (нельзя останавливать работающий qcdx);
   - если устройство не Disabled — `pnputil /disable-device` (qcdx не загружен, стоп безопасен) + пауза 3 с;
   - `pnputil /enable-device` (первый старт из disabled, как успешный SA#1 в OD2).
   Остальное сохранить: armed, Start-ScheduledTask elish-gpu-wd, Start=3→enable→Start=4, sleep 15, вывод статуса.
3. scp gpu-arm-od3.ps1 → C:\elish\gpu\, запускать через `od3-arm.sh` (fw-гейт + ровно один вызов).

## Порядок
1. adb ELISH_SERIAL в Android → `bash tools/boot/debug-cycle.sh C:/elish-pc/work/tasks/gpu-ring-probe-20261111/preset/preset-od3.kd C:/elish-pc/tools/boot/boot-pep12c.sh` (фон).
2. SSH-up → arm-скрипт по разделу выше.
3. `bash work/tasks/onedisplay-20261116/od1-obs.sh t0` — флаги (armed/gpu-ok нет), GPU0 problem (ожидание: НЕ OK/running; зафиксировать код).
4. `bash work/tasks/onedisplay-20261116/od1-reg.sh verify` → VERIFY OK (p1v, Start=4, DisableExternal 0x4).
5. **ПОДТВЕРДИТЬ, что пользователь смотрит на панель** (явный вопрос, ждать ответа). Затем `bash work/tasks/onedisplay-20261116/od3-arm.sh`.
6. Сразу после arm спросить картинку; наблюдать без снимков экрана до T0+8 мин (маркеры SA-DDI-RET/ENUM-RET в out.log, $t7/$t10).
7. Конец: пока SSH жив — `od1-disarm.sh`; затем `bash work/tasks/onedisplay-20261116/od3-end.sh` (break, кольца L0/L1/L2 + командное кольцо по H из [SLEEP-OBS], k, !locks; без !stacks) → `.reboot` (kd-send -AllowDanger).

## Ответы
| Наблюдение | Значение |
|---|---|
| SA w0=0, qcdx загружен на конце (lm), стол есть, сбоев нет | процедура починена: enable-only arm стандарт для A/B p1t/p1s; GMU-молчание привязано к restart работающего экземпляра |
| SA w0=0, но позже сбой/TDR | нестабильность базы не от процедуры; зафиксировать fence/сигнатуру |
| enable не запустил старт (нет SA-маркеров) | PnP нужен restart для этого состояния устройства; разобрать problem-код t0,fallback — disable+enable с паузой |
| SA снова отказ (497/c88) | GMU-молчание НЕ от стопа работающего экземпляра; состояние GMU переживает загрузку (глубже, офлайн-разбор) |

## Сторож
gpu-arm-od3 пишет armed и стартует задачу (как оригинал) ⇒ защита 10 мин; конец до T0+8.
Если SSH умрёт до disarm — armed останется, следующая загрузка холостая (штатно, потребляется один раз).

## Панель
Результат осмотра физической панели после gpu-arm записать отдельно (ответ пользователя сразу после arm
+ маркеры kd как подпорка позднего ответа). В OD2 ответ пришёл через ~25 мин — приемлемо, но спрашивать сразу.
