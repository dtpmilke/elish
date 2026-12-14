#!/system/bin/sh
set -e
id
date -u '+%Y-%m-%dT%H:%M:%SZ'
getprop ro.product.device
cat /proc/mounts
ls -l /dev/block/sda35
blockdev --getsize64 /dev/block/sda35
command -v sha256sum
exit
