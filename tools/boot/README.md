# tools/boot — загрузка Windows и правка ESP/BCD (перенесено из work/tasks/gpu-kd-run-20261111, 2026-11-11)

Все записи на устройство — только с допуска пользователя. Рецепт — docs/COMMANDS.md §3b/§3c.

| Скрипт | Что делает | Запись? |
|---|---|---|
| esp-preflight-ro.sh | состояние Android, хеш ESP, последние локальные образы | нет |
| esp-stage.sh | снимок ESP → `work/runs/esp/esp-live-<MMDD-HHMM>.img`, копия с bootsequence={kd} → `esp-fixed-…`, diff | нет (только локально) |
| esp-fix-local.sh | (WSL, вызывается из esp-stage) правка BCD в копии образа: fix-bootseq.py + inspect-bcd.py | нет |
| esp-write.sh `<img> <ожидаемый-старый-sha256>` | запись ESP с хеш-гейтами; откат = тот же скрипт с live-образом | **ДА** |
| initial-stop.sh `<preset.kd>` | ждёт начальную остановку kd, шлёт пресет с -Force, затем g | kd |
| boot-plain-3a.sh | Android → fastboot → fastboot boot UEFI (e95616d9) | загрузка |
| wait-ssh.sh | ждёт SSH Windows; IP через `ELISH_IPS` | нет |

Каталог образов меняется переменной `ESP_DIR` (по умолчанию `C:/elish-pc/work/runs/esp`). Образы по 1 ГиБ.
