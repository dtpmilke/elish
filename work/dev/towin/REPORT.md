# elish-towin: отчёт сборки

Каталог: C:\elish-pc\work\dev\towin
Файлы: AndroidManifest.xml, build.ps1, src/ru/elish/towin/MainActivity.java, assets/uefi.img (копия образа),
[redacted]
Сборка: powershell -NoProfile -ExecutionPolicy Bypass -File C:\elish-pc\work\dev\towin\build.ps1
Вывод: 3 предупреждения javac (source/target 8 obsolete), далее OK. (--release 17 и анонимные классы ломали d8 8.2.2
NPE, поэтому --release 8 и вложенный класс T вместо анонимных.)
APK: 1204682 байт, sha1 86176153B842B317B13BACF97E52960B8FEE751E
uefi.img внутри APK: 1998848 байт, sha1 85747f1de39946d748e7cbb1d41ca83b2d3d1b5d (совпадает)
apksigner verify --print-certs: CN=elish towin test, SHA-256 2ddf7e31...0bcde, SHA-1 e424e036eca02ba0b19e6d8287697637c666f18b
badging: package ru.elish.towin, sdkVersion 30, targetSdkVersion 34, launchable ru.elish.towin.MainActivity

## Все команды su (константы: BOOT_B=/dev/block/by-name/boot_b, BOOTCTL=/data/adb/magisk/bootctl,
## BAK=/sdcard/elish/boot_b.orig.img, BAK_SHA=BAK+".sha1", TMP_IMG=/data/local/tmp/elish-uefi.img)
Каждая выполняется как `{ CMD ; } 2>&1; echo RC=$?` через stdin процесса su.
Чтение/проверки:
 getprop ro.serialno | getprop ro.product.device | id | test -x BOOTCTL
 BOOTCTL get-current-slot | BOOTCTL get-active-boot-slot
 head -c 1998848 BOOT_B | sha1sum
 test -f BAK && test -f BAK_SHA | cat BAK_SHA | sha1sum TMP_IMG | sha1sum BAK | sha1sum BOOT_B
Запись (единственные записи в блочное устройство - в BOOT_B):
 dd if=TMP_IMG of=BOOT_B bs=4M conv=fsync           (запись UEFI)
 dd if=BAK of=BOOT_B bs=4M conv=fsync               (откат из бэкапа)
Запись файлов:
 mkdir -p /sdcard/elish
 mkdir -p /sdcard/elish && cat <cacheDir>/pending.log >> /sdcard/elish/towin.log
 cp <cacheDir>/uefi.img /data/local/tmp/elish-uefi.img && chmod 644 /data/local/tmp/elish-uefi.img
 dd if=BOOT_B of=BAK bs=4M   (бэкап, только если BAK/BAK_SHA нет)
 echo <sha1> > BAK_SHA
 rm -f BAK  |  rm -f BAK BAK_SHA   (только очистка неудачного бэкапа, созданного этим же запуском)
 sync
Слот/ребут:
 BOOTCTL set-active-boot-slot 1 (при неудаче проверки -> BOOTCTL set-active-boot-slot 0)
 BOOTCTL set-active-boot-slot 0 (кнопка отката)
 svc power reboot ; запасной: reboot
boot_a нигде не упоминается. Не проверено на устройстве (запрещено заданием).
