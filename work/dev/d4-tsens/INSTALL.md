# Установка elishtsens (ROOT\ELISHTSENS, demand-start)

Драйвер: `elishtsens.unsigned.sys` (после подписи координатором — `elishtsens.sys`).
Только чтение TSENS; IOCTL нет, данные — в реестре. Один шаг на загрузку, под kd (правила проекта).

## Установка (без pnputil, по образцу elishbat: install.cmd релиза 1.1)

От администратора (все пути — от каталога с файлами блока):

1. Копия драйвера (старый файл сохранить как .old):
   `copy /y elishtsens.sys %SystemRoot%\System32\drivers\elishtsens.sys`
2. Служба (demand-start):
   ```
   reg add HKLM\SYSTEM\CurrentControlSet\Services\elishtsens /v Type /t REG_DWORD /d 1 /f
   reg add HKLM\SYSTEM\CurrentControlSet\Services\elishtsens /v Start /t REG_DWORD /d 3 /f
   reg add HKLM\SYSTEM\CurrentControlSet\Services\elishtsens /v ErrorControl /t REG_DWORD /d 1 /f
   reg add HKLM\SYSTEM\CurrentControlSet\Services\elishtsens /v ImagePath /t REG_EXPAND_SZ /d "\SystemRoot\System32\drivers\elishtsens.sys" /f
   reg add HKLM\SYSTEM\CurrentControlSet\Services\elishtsens /v DisplayName /t REG_SZ /d "elish TSENS temperature (read-only)" /f
   reg add HKLM\SYSTEM\CurrentControlSet\Services\elishtsens /v Guard /t REG_DWORD /d 0 /f
   ```
3. «Шаг 0» (один опрос и стоп таймера) — до старта:
   `reg add HKLM\SYSTEM\CurrentControlSet\Services\elishtsens /v OneShot /t REG_DWORD /d 1 /f`
   (для постоянного опроса раз в 2 с — не ставить или `OneShot=0` после проверки)
4. Устройство ROOT\ELISHTSENS\0000 — запись Enum только от SYSTEM (elishtsens_system.cmd,
   запуск через schtasks, как elishbat_system.cmd в install.cmd):
   ```
   copy /y elishtsens_system.cmd %SystemRoot%\Temp\elishtsens_system.cmd
   schtasks /create /tn elishtsens_setup /ru SYSTEM /sc once /st 00:00 /tr "\"%SystemRoot%\Temp\elishtsens_system.cmd\" install" /f
   schtasks /run /tn elishtsens_setup
   ```
   дождаться `%SystemRoot%\Temp\elishtsens_system.done` («OK: device ROOT\ELISHTSENS\0000»), затем
   `schtasks /delete /tn elishtsens_setup /f`.
5. Подписать (координатор) и проверить тестовый режим (`bcdedit /set {current} testsigning on`, обычно уже включён).
6. Перезагрузка (появление устройства) или `pnputil /restart-device ROOT\ELISHTSENS\0000`.
   Первый запуск нового драйвера — под kd (правило 3).

Альтернатива после подписи каталога: `pnputil /add-driver elishtsens.inf /install` (узел ROOT\ELISHTSENS
всё равно создаётся шагом 4 — это root-enumerated).

## Проверка (25–60 °C на CPU/GPU в покое)

```powershell
Get-ItemProperty HKLM:\SYSTEM\CurrentControlSet\Services\elishtsens\Readings | Format-List
```
Ожидание: `Status = ok`, `ValidMask` ≠ 0 (биты 0-15 — tsens0, 16-31 — tsens1), `cpu-0-0`…`cpu-1-7`,
`cpuss-0/1`, `gpuss-0` (бит 15), `gpuss-1` (бит 24), `ddr` (бит 19) — DWORD в милли°C
(35000…60000 = 35…60 °C; отрицательные — два дополнения). Значения меняются каждые 2 с
(в OneShot-режиме — один раз).
`Status = not-initialized` → TSENS_EN=0 (бит0 SROT+0x4) — драйвер TM не читает; лечится не им
(нужен TZ-reinit / другой образ UEFI — см. REPORT.md).
`Status = no-valid` / `not-ready` → см. ValidMask/TRDY в REPORT.md.

## Откат

1. `pnputil /disable-device ROOT\ELISHTSENS\0000` (или удалить устройство).
2. Enum от SYSTEM: запустить `elishtsens_system.cmd uninstall` через schtasks (как шаг 4) — удалит
   `Enum\ROOT\ELISHTSENS` и class-ключ.
3. `reg delete HKLM\SYSTEM\CurrentControlSet\Services\elishtsens /f`, удалить
   `%SystemRoot%\System32\drivers\elishtsens.sys` (вернуть .old).
4. Если драйвер уронил систему и стартует с ошибкой (Code 10 / 0xC0000182): `Guard=0` в ключе службы
   (как elishbat, журнал NOTES.md) и `pnputil /restart-device ROOT\ELISHTSENS\0000`.
