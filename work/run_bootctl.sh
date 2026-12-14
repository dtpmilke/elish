B=/data/adb/magisk/bootctl
echo "num-slots: $($B get-number-slots)"
echo "current-slot: $($B get-current-slot)"
echo "bootable 0: $($B is-slot-bootable 0)"
echo "bootable 1: $($B is-slot-bootable 1)"
echo "successful 0: $($B is-slot-marked-successful 0)"
echo "successful 1: $($B is-slot-marked-successful 1)"
echo "suffix 0: $($B get-suffix 0)"
echo "suffix 1: $($B get-suffix 1)"