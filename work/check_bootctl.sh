echo "=== bootctl ==="
bootctl get-current-slot
bootctl is-slot-bootable 0
bootctl is-slot-marked-successful 0
bootctl is-slot-bootable 1
bootctl is-slot-marked-successful 1
echo "=== getprop boot ==="
getprop | grep -iE 'slot|boot|reboot|reason'