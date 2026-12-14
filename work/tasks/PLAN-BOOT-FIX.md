# План устранения циклического ребута и зависания на экране входа (Xiaomi Pad 5 Pro / elish)

> **Статус:** Исправление развернуто и верифицировано на разделе `/dev/block/sda36`. Готово к загрузке.  
> **Целевая ОС:** Windows 11 ARM64 (Build 26100) на Qualcomm Snapdragon 870 (SM8250-AC).  
> **Рабочий образ UEFI:** `C:\elish-pc\data\xe\elish-gpu\next\img\Mu-elish-dcvs1-pep12c-soid3.img` (SHA1: `E3A1EA06999B7D56E35F63CF3601C49D9C717968`).

---

## 1. Подтверждённые первопричины сбоя

### А. Аппаратный ребут через ~5 секунд (Watchdog SoC)
* **Механизм:** В кустах реестра `SYSTEM` (`ControlSet001\Control\Class\{4d36e968-...}\0002` и `0003`) и `SOFTWARE` (`QCOM\Drivers\DxKMD`) был установлен параметр `DisableVideo = 1`.
* При активной службе `QCDX` (`Start = 3`) значение `DisableVideo=1` блокировало протокол GMU HFI, видеоядро падало, и аппаратный Watchdog SoC через 5 секунд производил тёплый сброс процессора обратно в Android (дефолтный слот).
* Если же при этом принудительно выставить `QCDX Start = 4`, система остаётся без видеодрайвера под `dcvs1-pep12c-soid3`, что приводило к отсутствию картинки и зависанию при переходе к DWM/Logon.

### Б. Зависание оболочки на экране входа (Event 1002 Application Hang)
* **Механизм:** SQLite-база `C:\ProgramData\Microsoft\Windows\AppRepository\StateRepository-Machine.srd` содержала **99 ошибок целостности**.
* При автологине пользователя `user` (`AutoAdminLogon = 1`) процессы `sihost.exe` и `explorer.exe` зависали намертво при обращении к службе `AppXSvc`.

### В. Разрушение MFT из-за фонового лога `elishnt.log`
* Файл `C:\Windows\elishnt.log` (157 МБ) непрерывно записывался драйвером `elishnt.sys`. Из-за жестких сбросов питания при записи разрушался дескриптор атрибута `$DATA (0x80)`.

---

## 2. Развернутые исправления (выполнено)

1. **StateRepository**:
   - Восстановлена целостность `StateRepository-Machine.srd` (`PRAGMA integrity_check` -> `[('ok',)]`, 259 пакетов сохранены).
   - Удалены файлы `-wal` и `-shm`.
   - Очищен кэш шрифтов `\Windows\ServiceProfiles\LocalService\AppData\Local\FontCache\*`.
2. **Файловая система**:
   - Удален 157-мегабайтный файл `\Windows\elishnt.log`.
   - Очищены файлы `BOOTSTAT.DAT` на ESP (`/mnt/esp/EFI/Microsoft/Boot/BOOTSTAT.DAT`) и диске Windows (`/mnt/win/Windows/bootstat.dat`), чтобы Boot Manager не сваливался в Startup Repair.
   - `fsck.ntfs -d /dev/block/sda36` завершился успехом: `$MFT and $MFTMirr processed successfully`.
3. **Реестр**:
   - В кустах `SYSTEM` и `SOFTWARE` удален параметр `DisableVideo`.
   - В ветке `SOFTWARE\QCOM\Drivers\DxKMD` установлены релизные параметры p1z: `DDRHighestBankBit = 15`, `UBWCEnable = 1`, `GmemSize = 0x120000`.
   - В кусте `SYSTEM` служба `QCDX` переведена в штатный режим `Start = 3` (драйвер `p1z` SHA1 `0352412d26a1776df4b10cb015860b98a1ea9a29` в DriverStore).
   - Служба `elishnt` переведена в `Start = 4` (паразитный логгер выключен).
   - Очищены журналы транзакций `SYSTEM.LOG1/2` и `SOFTWARE.LOG1/2`.
4. **Загрузчик**:
   - Скрипт `boot_windows_working.ps1` зафиксирован на релизном образе `Mu-elish-dcvs1-pep12c-soid3.img` (SHA1: `E3A1EA06999B7D56E35F63CF3601C49D9C717968`).
