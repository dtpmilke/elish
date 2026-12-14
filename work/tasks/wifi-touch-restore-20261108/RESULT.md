# Состояние тача и Wi-Fi по снимку из Android (read-only), 2026-11-08

Все действия — только чтение: NTFS смонтирован `-o ro`, копии в `/data/local/tmp`, затем `adb pull`.
Запись на раздел Windows, в SYSTEM/BCD/ESP не выполнялась. Планшет сейчас в Android.

## Артефакты (sha256)
| файл | sha256 |
|---|---|
| SYSTEM.fresh | fb79334ad292b19c967c0e7667b2e2d1f342cf4caf46e20e8bf2607b27ccbc0c |
| System.fresh.evtx | eeba40f2ee43a90ac214050268a918d091c17b20f9101748585c4f06dc5b17dd |
| elishdiag.txt (дамп из живой Windows, boot 2026-11-08 00:36 по часам Windows) | 46833b56865aef35b11d5c0b7f8074bc358dfa7654e9c133976d5d72d165fdf9 |
| drv.tar (15 файлов elish*/nvtbb*/qc*) | 461d7c0af77c680451c518e8422fb1183f0c907856ba078b41cd4123b4dddebd |

Скрипты: `pull-fresh.sh`, `pull-drivers.sh`, `inv2.sh`, `inv3.sh`, `evtx-dump.py`, `hive-*.sh`.

## Факты
1. Часы Windows отстают примерно на 16 ч (в дампе `2026-11-08T00:37:46+04:00`, реально ~17:00). Только сдвиг меток, не причина.
2. Wi-Fi: устройства `PCI\VEN_17CB&DEV_1101&SUBSYS_010817CB&REV_01\4&354dc085&0&0000` в текущем дереве **нет** (нет ни в проблемных, ни в OK). В живом списке есть только родитель `PCI\VEN_17CB&DEV_010B` (PCI Express Root, OK).
3. Wi-Fi, реестр: в бэкапе `work/runs/hive-bak-20261107/SYSTEM` (снят 2026-11-07 10:14, когда Wi-Fi работал) у этого узла есть `Service=qcwlan`, `Driver={net}\0009`, `DeviceDesc=...QCA639x...`, `ParentIdPrefix=5&32d91510&0`, `ConfigFlags=1`.
   В текущем `SYSTEM.fresh` у того же узла **нет** `Service`, `Driver`, `DeviceDesc`, `ParentIdPrefix`, `ConfigFlags=0`, другой `ContainerID`. То есть привязка драйвера у узла отсутствует.
4. Тач: `ROOT\NVTBB\0000` в бэкапе — `Service=nvtbb`, `Driver={745a17a0-...}\0001`, `DeviceDesc="Novatek NT36523 touch (bit-bang SPI)"`.
   В текущем снимке у узла остались только `ConfigFlags`/`Capabilities`; `Service`/`Driver`/`DeviceDesc` отсутствуют. В живом дереве от тача остался только фантом `HID\NVTBB\1&DDC9B3C&0&0000`; устройства ввода нет.
5. StartOverride — НЕ причина: `StartOverride=3` ровно у двух служб (`qcgpio_i`, `QcTrEE_i`) и в бэкапе 10:14, и в текущем снимке. `Start`, `ImagePath` остальных служб совпадают с бэкапом (отличия только `Gpu_Err`, `Guard`, `Sleep_T`).
6. Драйверы на месте: `qcgpio_i.inf_arm64_cd96c96c6f83e617\qcgpio_i.sys` (70992), `qcgpio8250`, `qctree8250`, `qctree_i`, `qcpep.wd8250`, `qcwlan6800sc8180` в DriverStore; `nvtbb.sys` 335104 (2026-11-06 14:23), `elishnt.sys` 119040 (2026-11-07 22:03). Все проверенные `.sys` — `Valid`, CN «elish Test Driver Signing».
7. INI-наблюдение: OEM-INF в UTF-16. При корректном чтении `oem0.inf` содержит `qcwlan` (QCA639x). ASCII-grep ранее давал ложный «нет INF».
8. Журнал: последние события `qcwlan` — `2026-11-07 23:20:26` (`\Device\NDMP2`, QCA639x). После этого ни одного события qcwlan, при том что WLAN-AutoConfig идёт (4000/4001).
9. В текущей загрузке в System.evtx нет событий Kernel-PnP — попыток установки/старта не было.
10. Множество ACPI-узлов QCOM в состоянии code 28/31 есть и сейчас; в бэкапе 10:14 список ACPI-узлов такой же (53 узла QCOM05*), то есть прошивка/ACPI не менялись.

## Гипотезы
- H1 (основная): у узлов тача и Wi-Fi потеряна привязка драйвера (`Service`/`Driver`), поэтому драйверы не подхватываются. Лечение — повторная привязка штатными средствами (`pnputil /add-driver ... /install`, `/scan-devices`), для тача нужен его INF (среди `oem*.inf` его нет — источник INF не найден).
- H2: функция Wi-Fi не поднялась на шине PCIe в этой загрузке (нет узла в дереве). Холодное выключение/перезагрузка может вернуть перечисление. Не доказано.
- H3: правки SYSTEM (в т.ч. «чистка StartOverride») затронули значения Enum — но механизм не доказан; StartOverride как таковой исключён.

## Чего не хватает
- INF для `nvtbb` (тач) — на разделе не найден.
- Живая проверка после любого вмешательства: `pnputil /scan-devices` + повторный дамп дерева.

## Предлагаемый минимальный следующий шаг (нужно разрешение)
Одноразовый скрипт в автозагрузку, только чтение и штатный rescan, без установки драйверов и без правки реестра:
`pnputil /scan-devices`; `pnputil /enum-devices /problem`; `Get-PnpDevice` в файл `C:\Users\Public\elishrescan.txt`.
Затем Android → read-only выемка файла. Второй шаг (установка/привязка драйверов) — после результата и отдельного согласия.

---

# РЕШЕНО 2026-11-08 ~18:00: тач и Wi-Fi работают

Подтверждение — сообщение пользователя после второй загрузки («всё работает»).

## Что было сделано
1. `fix-enum.py` — в копию куста из бэкапа перенесены привязки двух узлов:
   `ROOT\NVTBB\0000` (`Service=nvtbb`, `Driver={745a17a0-…}\0001`, `DeviceDesc`, `UpperFilters`=`mshidkmdf`, `HardwareID`, `Class`, `ClassGUID`, `Mfg`, `ParentIdPrefix`, `ContainerID`) и
   `PCI\VEN_17CB&DEV_1101&SUBSYS_010817CB&REV_01\4&354dc085&0&0000` (`Service=qcwlan`, `Driver={4d36e972-…}\0009`, `DeviceDesc`, `ParentIdPrefix`, `Mfg`, `ClassGUID`, `UpperFilters`).
   Вместе с ними перенёсся `ConfigFlags=1` из бэкапа — это оказалось ошибкой (см. ниже).
2. `push-fix3.sh` — rw-монтирование sda36, бэкап `SYSTEM.pre-fix3` + `.LOG*`, подмена, удаление `SYSTEM.LOG1/2`, read-back. Затем `boot-plain.py` (`fastboot boot`, sha1 UEFI e95616d9).
3. Первая загрузка дала точный диагноз (`elishdiag.txt`): оба устройства **есть** в дереве с правильными именами/ID и `Driver`/`Service`, но в состоянии `CM_PROB_DISABLED` (код 22).
4. `fix-cfg.py` — `ConfigFlags` 1→0 у обоих узлов (`SYSTEM.fix4`), `push-fix4.sh`, `boot-plain.py`. Тач и Wi-Fi заработали.

## Причина (факт)
`ConfigFlags` в `Enum\<узел>` — битовое поле; бит `0x1` = `CONFIGFLAG_DISABLED`. В бэкапе 10:14 он стоял у обоих узлов, т.е. оба были **выключены** ещё до потери привязок. Восстановив значения целиком, я воспроизвёл не только привязки, но и «выключено».

## Артефакты (sha256)
| файл | sha256 | роль |
|---|---|---|
| SYSTEM.fix3 | 7cd6eea24b8d23e9dd447de766ea707948cc5529106f2468ed6e71bdc95d4d39 | привязки + ConfigFlags=1 (промежуточный, устройство disabled) |
| SYSTEM.fix4 | b229c74950d5aacf92efef7e39220298f8598501f17629007f2ca50f68dbde4c | **рабочий**: привязки + ConfigFlags=0 |
| SYSTEM.pre-fix3 | fb79334ad292b19c967c0e7667b2e2d1f342cf4caf46e20e8bf2607b27ccbc0c | состояние до всех правок |
| SYSTEM.pre-fix4 | 3d4e53720e072ef7857495ac01096a3605bb715364a1317c7700e7c072d14053 | куст после первой загрузки (мёртвая ветка) |

Скрипты: `fix-enum.py`, `fix-cfg.py`, `check-bind.py`, `cfg.py`, `push-fix3.sh`, `push-fix4.sh`, `boot-plain.py`. Журналы загрузок: `boot2.tsv`, `elishdiag.txt`.

## Уроки
- Не копировать значения Enum-узла из старого бэкапа целиком: переносить только привязки (`Service`/`Driver`/`DeviceDesc`/`ClassGUID`/`Mfg`/`ParentIdPrefix`/`UpperFilters`), а `ConfigFlags` ставить `0`, если нет прямого доказательства, что бит нужен.
- При подмене куста обязательно удалять `SYSTEM.LOG1/2`, иначе Windows реплеит логи.
- RW-монтирование NTFS на этом разделе с первого раза уходит в ro: нужен `fsck.ntfs -d` (чистит журнал), после него запись проходит.
- `nvtbb.sys` в журнале один раз падал с `0xC0000428` (invalid image hash), но после снятия DISABLED грузится; testsigning в BCD включён, отдельного вмешательства не потребовалось.
