#!/bin/sh
set -e
echo "=== APPLYING SYSTEM AND BCD CONFIGURATION ==="

# 1. Backups
cp -f /mnt/win/Windows/System32/config/SYSTEM /mnt/win/Windows/System32/config/SYSTEM.bak-$(date +%s)
cp -f /mnt/esp/EFI/Microsoft/Boot/BCD /mnt/esp/EFI/Microsoft/Boot/BCD.bak-$(date +%s)

# 2. Overwrite SYSTEM hive
cp -f /data/local/tmp/SYSTEM_new /mnt/win/Windows/System32/config/SYSTEM
chmod 777 /mnt/win/Windows/System32/config/SYSTEM
> /mnt/win/Windows/System32/config/SYSTEM.LOG1 || true
> /mnt/win/Windows/System32/config/SYSTEM.LOG2 || true
echo "SYSTEM hive updated and logs cleared."

# 3. Overwrite BCD
cp -f /data/local/tmp/BCD_new /mnt/esp/EFI/Microsoft/Boot/BCD
chmod 777 /mnt/esp/EFI/Microsoft/Boot/BCD
> /mnt/esp/EFI/Microsoft/Boot/BCD.LOG || true
> /mnt/esp/EFI/Microsoft/Boot/BCD.LOG1 || true
> /mnt/esp/EFI/Microsoft/Boot/BCD.LOG2 || true
echo "BCD updated and logs cleared."

# 4. Remove watchdog flag if present
rm -f /mnt/win/elish/gpu/boot_in_progress.flag
rm -f /mnt/win/elish/gpu/autostart.once

# 5. Flush and unmount
sync
umount /mnt/win || true
umount /mnt/esp || true
sync
echo "=== ALL COMMITTED AND SAFELY UNMOUNTED ==="
