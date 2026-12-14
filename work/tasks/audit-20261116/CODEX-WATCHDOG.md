# elish-gpu-wd: проверка перед автостартом QCDX и длинными прогонами

В сохранённом с планшета `work/tasks/win-readback-20261112/gpu-watchdog.ps1` задача при любом запуске сразу записывает `QCDX Start=4` и отмечает это в `C:\elish\gpu\log.txt`. Задача установлена с триггером `AtStartup`. Если она успеет изменить `Start` до первого запуска устройства PnP, будущий тест `Start=3` может загрузиться с BasicDisplay даже при исправном драйвере. Если запись случится после запуска QCDX, итоговый `Start=4` также сам по себе ничего не скажет об исходе автостарта. Различить по времени первой загрузки `qcdxkm8250` в KD, состоянию GPU0 и отметке сторожа.

Текущий локальный `gpu-arm.fixed.ps1` пишет `armed`, запускает задачу и сразу выставляет `Start=3` для перезапуска устройства. Запуск задачи асинхронный. Если стартует новый экземпляр сторожа, его запись `Start=4` может попасть между записью `Start=3` и запуском GPU. На этом пути `CM_PROB_NONE` и первая отметка QCDX/GMU в KD полезнее финального значения `Start`.

На длинном прогоне копия сторожа от 12.11 при `armed` старше 10 мин отключает все видимые `DEV_253A`, снимает `armed` и запрашивает перезагрузку через 30 с. Проверяет только существование `gpu-ok`, независимо от возраста файла. Исторический пример срабатывания есть в `docs/CHECKPOINT.md:457`. Для E1df зафиксирован другой конец прогона (`Possible deadlock` в KD), поэтому нет оснований приписывать его сторожу. Перед интерпретацией следующего прогона сверить, какой скрипт действительно установлен и отработала ли задача.

Снимок через уже доступный PowerShell на планшете, только чтение:

```powershell
Get-ScheduledTask -TaskName elish-gpu-wd | Select-Object State, Actions, Triggers
Get-ScheduledTaskInfo -TaskName elish-gpu-wd | Select-Object LastRunTime, LastTaskResult
Get-FileHash -Algorithm SHA1 -LiteralPath C:\elish\gpu\gpu-watchdog.ps1
Get-Item -LiteralPath C:\elish\gpu\armed,C:\elish\gpu\gpu-ok -ErrorAction SilentlyContinue |
    Select-Object Name, LastWriteTime
Get-Content -LiteralPath C:\elish\gpu\log.txt -Tail 30
Get-ItemProperty -LiteralPath HKLM:\SYSTEM\CurrentControlSet\Services\QCDX -Name Start
```

Отметки сценариев в `log.txt`: `boot: QCDX Start=4`, `gpu-ok`, `нет gpu-ok через 10 мин после arm — откат`. В старом снимке диск после жёсткого сброса содержал неполный журнал, поэтому отсутствие строки на диске проверять вместе с результатом задачи и состоянием устройства.
