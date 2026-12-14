if [ "$(/system/bin/id -u)" != 0 ]; then
    printf 'ROOT_REQUIRED\n'
    exit 20
fi

if [ "$(/system/bin/getprop ro.product.device)" != elish ] ||
   [ "$(/system/bin/getprop ro.serialno)" != ELISH_SERIAL ]; then
    printf 'DEVICE_MISMATCH\n'
    exit 21
fi

if [ "$(/system/bin/getprop sys.boot_completed)" != 1 ]; then
    printf 'ANDROID_NOT_READY\n'
    exit 22
fi

if [ "${1:-}" = image ]; then
    boot_b=/dev/block/by-name/boot_b
    image_bytes=2000896
    expected=b635aaca79b5c25d79bf10758851a70a8eb2db7f74bc019fd1e0731e71d3fec2
    if [ ! -b "$boot_b" ] || ! set -o pipefail; then
        printf 'BOOT_B_READ_FAILED\n'
        exit 24
    fi
    if ! digest=$(/system/bin/toybox head -c "$image_bytes" "$boot_b" | /system/bin/toybox sha256sum); then
        printf 'BOOT_B_READ_FAILED\n'
        exit 24
    fi
    hash=${digest%% *}
    printf 'EXPECTED_BDFSID_BYTES=%s\nBOOT_B_PREFIX_SHA256=%s\nEXPECTED_BDFSID_SHA256=%s\n' \
        "$image_bytes" "$hash" "$expected"
    if [ "$hash" != "$expected" ]; then
        printf 'BOOT_B_BDFSID_MISMATCH\n'
        exit 25
    fi
    printf 'BOOT_B_BDFSID_PREFIX_MATCH\n'
    exit 0
fi

bootctl=/data/adb/magisk/bootctl
if [ ! -x "$bootctl" ]; then
    bootctl=/system/bin/bootctl
fi
if [ ! -x "$bootctl" ]; then
    printf 'BOOTCTL_MISSING\n'
    exit 23
fi

probe() {
    label=$1
    shift
    printf '\n%s\n' "$label"
    "$@"
    printf 'rc=%s\n' "$?"
}

printf 'Устройство: elish / ELISH_SERIAL\nbootctl: %s\n' "$bootctl"
probe 'Слот Android' /system/bin/getprop ro.boot.slot_suffix
probe 'Причина загрузки' /system/bin/getprop ro.boot.bootreason
probe 'Версия Boot Control HAL' "$bootctl" hal-info
probe 'Число слотов' "$bootctl" get-number-slots
probe 'Текущий слот (0=A, 1=B)' "$bootctl" get-current-slot
probe 'Активный слот' "$bootctl" get-active-boot-slot
probe 'Слот A доступен для загрузки' "$bootctl" is-slot-bootable 0
probe 'Слот B доступен для загрузки' "$bootctl" is-slot-bootable 1
probe 'Слот A отмечен успешным' "$bootctl" is-slot-marked-successful 0
probe 'Слот B отмечен успешным' "$bootctl" is-slot-marked-successful 1
probe 'Состояние слияния OTA' "$bootctl" get-snapshot-merge-status
