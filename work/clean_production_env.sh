#!/bin/sh
set -e
echo "=== EXECUTING CLEAN PRODUCTION ENVIRONMENT SETUP ==="

# 1. Archive custom tasks
mkdir -p /mnt/win/Windows/System32/Tasks_disabled_backup
for t in elish-gpu-wd elish-brightness-sync bisect3 restore3 wifibisect wifibisect2 aebreset audgo elishaudinst ipcc elish-itask elish-dispcfg elish-d3dtest elish-d3d11draw elish-adreno-present-check elish; do
    if [ -e "/mnt/win/Windows/System32/Tasks/$t" ]; then
        mv -f "/mnt/win/Windows/System32/Tasks/$t" /mnt/win/Windows/System32/Tasks_disabled_backup/
        echo "Moved task $t to backup"
    fi
done

# Remove any Elish-R13 wildcard tasks
mv -f /mnt/win/Windows/System32/Tasks/Elish-R13-* /mnt/win/Windows/System32/Tasks_disabled_backup/ 2>/dev/null || true

# 2. Update SOFTWARE hive with cleaned registry (no custom taskcache entries + UBWCEnable=1)
cp -f /mnt/win/Windows/System32/config/SOFTWARE /mnt/win/Windows/System32/config/SOFTWARE.bak-clean
cp -f /data/local/tmp/SOFTWARE_clean /mnt/win/Windows/System32/config/SOFTWARE
chmod 777 /mnt/win/Windows/System32/config/SOFTWARE
> /mnt/win/Windows/System32/config/SOFTWARE.LOG1 || true
> /mnt/win/Windows/System32/config/SOFTWARE.LOG2 || true
echo "SOFTWARE hive updated cleanly."

# 3. Remove dirty flags
rm -f /mnt/win/elish/gpu/boot_in_progress.flag
rm -f /mnt/win/elish/gpu/autostart.once
echo "Dirty flags cleaned."

# 4. Sync filesystems
sync
umount /mnt/win || true
sync
echo "=== PRODUCTION CLEANUP COMPLETED SUCCESSFULLY ==="
