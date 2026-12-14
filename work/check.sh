#!/system/bin/sh
echo "=== RESET REASON ==="
dmesg | grep -iE 'warm|cold|reset|reboot|panic|watchdog' | head -n 30
echo "=== CMDLINE ==="
cat /proc/cmdline
echo "=== UPTIME ==="
uptime
