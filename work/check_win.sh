mkdir -p /mnt/win
mount /dev/block/sda36 /mnt/win
echo "mount exit code: $?"
ls -la /mnt/win | head -n 30