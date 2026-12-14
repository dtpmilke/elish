# Установка elishsleepst (ROOT\ELISHSLEEPST, demand-start)

Драйвер: `elishsleepst.unsigned.sys` (после подписи координатором — `elishsleepst.sys`).
Только чтение MMIO: AOSS/RPMh sleep stats, без IOCTL; данные — в реестре службы.
Первый запуск нового драйвера — под kd (правило проекта). Одна правка на загрузку.

## Что нужно

- Windows 11 ARM64 на elish, testsigning включён (координатор).
- Файлы блока: `elishsleepst.sys`, `elishsleepst.inf`, `elishsleepst_system.cmd`, `INSTALL.md`.
- Администратор. Все команды — из каталога с файлами (или укажите полный путь).

## Установка без pnputil (по образцу elishbat/elishtsens)

1. Скопировать драйвер (старый файл, если есть, сохранить как `.old`):
   ```
   copy /y elishsleepst.sys %SystemRoot%\System32\drivers\elishsleepst.sys
   ```
2. Создать службу (demand-start):
   ```
   reg add HKLM\SYSTEM\CurrentControlSet\Services\elishsleepst /v Type /t REG_DWORD /d 1 /f
   reg add HKLM\SYSTEM\CurrentControlSet\Services\elishsleepst /v Start /t REG_DWORD /d 3 /f
   reg add HKLM\SYSTEM\CurrentControlSet\Services\elishsleepst /v ErrorControl /t REG_DWORD /d 1 /f
   reg add HKLM\SYSTEM\CurrentControlSet\Services\elishsleepst /v ImagePath /t REG_EXPAND_SZ /d "\SystemRoot\System32\drivers\elishsleepst.sys" /f
   reg add HKLM\SYSTEM\CurrentControlSet\Services\elishsleepst /v DisplayName /t REG_SZ /d "elish AOSS/RPMh sleep stats (read-only)" /f
   reg add HKLM\SYSTEM\CurrentControlSet\Services\elishsleepst /v Guard /t REG_DWORD /d 0 /f
   reg add HKLM\SYSTEM\CurrentControlSet\Services\elishsleepst /v OneShot /t REG_DWORD /d 1 /f
   ```
   `OneShot=1` — «шаг 0»: один снимок и стоп таймера; так первый запуск безопаснее
   (и Guard снимается после одного опроса, даже если данные невалидны).
3. Создать устройство `ROOT\ELISHSLEEPST\0000` (запись в `Enum` — только от SYSTEM):
   ```
   copy /y elishsleepst_system.cmd %SystemRoot%\Temp\elishsleepst_system.cmd
   schtasks /create /tn elishsleepst_setup /ru SYSTEM /sc once /st 00:00 /tr "\"%SystemRoot%\Temp\elishsleepst_system.cmd\" install" /f
   schtasks /run /tn elishsleepst_setup
   ```
   Дождаться `%SystemRoot%\Temp\elishsleepst_system.done` со строкой
   `OK: device ROOT\ELISHSLEEPST\0000`, затем:
   ```
   schtasks /delete /tn elishsleepst_setup /f
   ```
4. Подписать `.sys`/`.cat` (координатор; нам подпись запрещена), проверить
   `bcdedit /set {current} testsigning on` (обычно уже включён).
5. Перезагрузка (появление устройства) или:
   ```
   pnputil /restart-device ROOT\ELISHSLEEPST\0000
   ```
   Первый запуск — под kd.

Альтернатива после подписи каталога: `pnputil /add-driver elishsleepst.inf /install`.
Узел `ROOT\ELISHSLEEPST` всё равно создаётся шагом 3 — это root-enumerated устройство.

## Проверка «шага 0» (OneShot=1, под kd)

```powershell
Get-ItemProperty HKLM:\SYSTEM\CurrentControlSet\Services\elishsleepst | Format-List Sleep_*
```

Ожидание (ФАКТ — формат, ГИПОТЕЗА — значения):

| Значение | Ожидание |
|---|---|
| `Sleep_Err` | `0` — снимок RPM stats прочитан; иначе код из таблицы ниже |
| `Sleep_Valid` | `1` — все 3 записи RPM stats правдоподобны |
| `Sleep_RpmOff` | кратен 4, ≤ `0x100000`; `0` допустим (база `0xC300000`), тогда особенно важны имена записей |
| `Sleep_DdrOff` | значение `+0x1c` (для справки; DDR-блок не разбирается) |
| `Sleep_aosd_Count`, `Sleep_cxsd_Count`, `Sleep_ddr_Count` | не `0xFFFFFFFF`; на свежей загрузке могут быть 0 |
| `Sleep_<имя>_AccMs` | накопленное время в мс (QWORD), тики/19200 |
| `Sleep_<имя>_LastMs` | длительность последнего сна, мс (0 если `exited < entered`) |
| `Sleep_<имя>_Entered`, `_Exited` | сырые тики 19.2 МГц (QWORD) |
| `Sleep_<имя>_Type` | 4-символьный `stat_type` как DWORD (например, `aosd` = `0x64736F61`) |
| `Sleep_apss_Valid` | `1` — APSS выполнил cx-off sequence; `0` — нет (не ошибка) |
| `Sleep_apss_LastMs` | длительность последнего APSS power-down, мс |
| `Sleep_T` | FILETIME (UTC) момента снимка |

`Sleep_T` в читаемое время:
```powershell
$p = Get-ItemProperty HKLM:\SYSTEM\CurrentControlSet\Services\elishsleepst
[DateTime]::FromFileTimeUtc([int64]$p.Sleep_T)
```

Если `Sleep_Err = 0` и `Sleep_Valid = 1` — переключить на периодический опрос:
```
reg add HKLM\SYSTEM\CurrentControlSet\Services\elishsleepst /v OneShot /t REG_DWORD /d 0 /f
pnputil /restart-device ROOT\ELISHSLEEPST\0000
```
Дальше `Sleep_T` обновляется раз в 30 с (coalescable timer, допуск 5 с), в том числе
при погашенном экране/Modern Standby; `Sleep_Err=0` — очередной снимок удачен.

## Коды Sleep_Err / Sleep_apss_Err

| Код | Значение | Что делать |
|---|---|---|
| `0x00000000` | успех | — |
| `0xE0000001` | не замапилась страница `0xC3F0000` | проверить, что устройство вообще есть; первый запуск — под kd |
| `0xE0000002` | offset RPM stats > 1 МБ / не кратен 4 (0 допустим) | **не читать дальше**; зафиксировать `Sleep_RpmOff`, сообщить координатору; возможно, offset вне эвристики `RPM_OFF_MAX` |
| `0xE0000003` | не замапился блок `0xC300000 + offset` | проверить offset и `Sleep_RpmOff`; не повторять вслепую |
| `0xE0000004` | запись нестабильна / имя не ASCII / дубликат / мусор | повторить снимок; если повторяется — offset указывает не туда |
| `0xE0000005` | не замапился master stats `0xB221200` (только `Sleep_apss_Err`) | RPM-записи при этом могут быть валидны |

`Sleep_Err` — наши коды (не NTSTATUS). Если `Sleep_Err=0xE0000002`, `Sleep_Valid=0`,
а `OneShot=1`, следующая загрузка не заблокируется (Guard снят после одного опроса).
При `OneShot=0` и постоянной ошибке Guard останется 1 — см. «Откат».

## Откат / снятие

1. Остановить/удалить устройство:
   ```
   pnputil /disable-device ROOT\ELISHSLEEPST\0000
   ```
   (или `pnputil /remove-device ROOT\ELISHSLEEPST\0000`).
2. Удалить Enum и class-ключ: запустить `elishsleepst_system.cmd uninstall` через
   schtasks (как шаг 3, аргумент `uninstall`), дождаться `.done`.
3. Удалить службу и файл:
   ```
   reg delete HKLM\SYSTEM\CurrentControlSet\Services\elishsleepst /f
   del %SystemRoot%\System32\drivers\elishsleepst.sys
   ```
   (вернуть `.old`, если был).
4. Если драйвер уронил систему и стартует с Code 10 / `0xC0000182` (Guard=1):
   ```
   reg add HKLM\SYSTEM\CurrentControlSet\Services\elishsleepst /v Guard /t REG_DWORD /d 0 /f
   pnputil /restart-device ROOT\ELISHSLEEPST\0000
   ```
   Это же — после аварийного сброса, если `Guard` остался 1.

## Важно

- Драйвер **ничего не пишет в MMIO**; только `MmMapIoSpaceEx(PAGE_READONLY|PAGE_NOCACHE)`.
  `0xB490000` не трогается (WHEA 0x124 по журналу).
- Счётчики пишутся без `ZwFlushKey` (требование ТЗ): свежесть — по `Sleep_T`.
  После жёсткого сброса значения в реестре могут быть потеряны/устареть; это нормально.
- `Guard` — единственное значение, которое пишется с flush: он должен пережить bugcheck.
- Таймер coalescable, 30 с, допуск 5 с; при погашенном экране не останавливается.
- IOCTL нет: интерфейс — реестр. «По запросу» — перезапуск устройства/службы
  (при `OneShot=1` — один снимок).
