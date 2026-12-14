# Свежий резерв ESP/BCD — выполнен, устройство не изменялось

Допуск: только снять и проверить резерв текущей ESP BCD, без записи/перезагрузки. Android elish, adb serial ELISH_SERIAL, su uid=0. sda35 подтверждён через sysfs PARTNAME=esp, 1073741824 байт; major:minor отсутствовал в mountinfo. Mount/remount/fsck не выполнялись, скрипты на устройство не записывались.

Снятие: 2026-11-08T10:19:24.300248Z — 10:20:27.679245Z (14:19–14:20 UTC+4).
Метод: adb exec-out su -c cat /dev/block/sda35; бинарный stdout прямо в локальный файл. SHA256 раздела на планшете ДО и ПОСЛЕ совпали с SHA256 локального образа.

## Артефакты
- C:/elish-pc/work/tasks/esp-readback-20261108/esp-sda35.img — 1073741824 байт.
  SHA256 858780c1e479629e4872d482d1e4e68f8704b77805ff33d9c00dc66f6bfe59bb
- ESP-BCD — 32768 байт, извлечён из /efi/microsoft/boot/bcd образа (PyFatFS read_only=True).
  SHA256 ef029b6e01c1c282bdbfc4ff52eda0f471731ffcb8450c75724577d7a2c4e460
- ESP-BCD.pre-bootseq — 28672 байт.
  SHA256 68c0e218fa7f6c3ca98d3363702ccb11da68c0bdb48fbda033ccee8f0d842840
- Также извлечены ESP-BCD.LOG, ESP-BCD.LOG1, ESP-BCD.LOG2; точные хеши в bcd-verification.json.

## Проверка
snapshot.py exit=0, snapshot.json success=true; extract_verify.py exit=0, bcd-verification.json success=true. Образ повторно полностью хеширован перед извлечением.
Текущая ESP BCD побайтно совпадает с прежней ошибочной локальной BCD: подтверждён REG_SZ type=1 в BootSequence. Отличий значений hive vs прежняя ошибочная BCD нет. С BCD.fixed два различия: BootSequence (type=7 и двойной UTF16 NUL в исправлении) и служебный Description/KeyName. Независимая прежняя приёмка BCD.fixed остаётся применима к этому точному исходнику.

## Ограничения и предупреждения
PyFatFS предупредил: Filesystem was not cleanly unmounted on last access. Это признак dirty FAT, не доказанная порча файловой системы. Полная проверка FAT/цепочек и проверка восстановления НЕ выполнены. Ничего не чинили/не монтировали; до будущей записи предупреждение нужно учесть, не запускать auto-fix.
Первый exec-out su со stdin не исполнил probe до timeout; заменён shell -T su с явным exit для текстового RO probe. Для бинарного чтения использован exec-out su -c cat без stdin. Первое извлечение не прошло из-за отсутствия pkg_resources, решено временной uv-зависимостью setuptools<81; путь каталога уточнён по реальному листингу (/efi/microsoft/boot). Эти ошибки не меняли устройство и образ.

## Следующий этап — только после отдельного допуска
Никакой записи BCD/ESP/SYSTEM/StartOverride и перезагрузки не было. Готовый резерв не равен проверенному откату: ещё нужны RO-разбор dirty FAT, проверенный сценарий файлового восстановления с хеш-гейтами и деплоя, затем отдельный допуск на запись. Целиком заливать образ ESP автоматически НЕ предлагается. После записи обязателен read-back и сравнение; загрузка с KD — отдельный этап.
