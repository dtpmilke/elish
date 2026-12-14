if [ "$(/system/bin/id -u)" != 0 ]; then
    exit 20
fi

if [ "$(/system/bin/getprop ro.product.device)" != elish ] ||
   [ "$(/system/bin/getprop ro.serialno)" != ELISH_SERIAL ]; then
    exit 21
fi

echo REBOOT_REQUEST
exec /system/bin/svc power reboot bootloader
