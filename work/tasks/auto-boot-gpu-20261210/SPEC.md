# GPU auto-boot without Mass Storage — 2026-12-10

## Цель

Свести повторный запуск GPU-базы к одной команде на ПК, начиная из Android
на `ELISH_SERIAL`, без Mass Storage, `fastboot flash`, boot_b или постоянной правки
BCD/ESP.

## Выбранный путь

Использовать проверенный временный `fastboot boot` образ
`Mu-elish-dcvs1-pep12c-soid3.img` с SHA-1
`E3A1EA06999B7D56E35F63CF3601C49D9C717968` и SHA-256
`E190C0B04D2E3BB0C018101F1501B7BA5D63126AE0E14AA3CF391AE6FAB77FDF`.
Старый bdfsid-образ намеренно не использовать: предыдущая проверка на нём
дала `REV_0D1E` и BasicDisplay вместо текущего GPU0 `REV_011E`.

## DO NOT

- не использовать `fastboot flash`;
- не менять boot_b, GPT, EFI, BCD или Windows DriverStore;
- не обращаться к Mass Storage;
- не запускать debug/KD автоматически из этого launcher-а.

## Критерий

Скрипт перед reboot проверяет точный образ и `adb -s ELISH_SERIAL get-state=device`,
после reboot принимает только fastboot serial `ELISH_SERIAL`, отправляет только
`fastboot -s ELISH_SERIAL boot <image>` и печатает `BOOT_SENT`.

Истинный автономный запуск без ПК через Android APK/ранний selector остаётся
отдельным исследованием: сохранённый towin-loader пока не содержит готового
устанавливаемого образа или APK.
