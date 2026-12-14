#!/bin/bash
set -e
cp -f /mnt/c/elish-pc/work/SYSTEM_live /mnt/c/elish-pc/work/SYSTEM_live.bak
cp -f /mnt/c/elish-pc/work/SYSTEM_live /mnt/c/elish-pc/work/SYSTEM_new

echo "=== Before patch ==="
hivexsh /mnt/c/elish-pc/work/SYSTEM_new << 'EOF'
cd Select
lsval
cd \ControlSet001\Enum\ACPI\QCOM0597\0
lsval
cd Device Parameters
lsval
EOF

echo "=== Patching RoleSwitchMode -> 0 (Auto Dual-Role via UCP0/qcusbctcpm) ==="
hivexsh -w /mnt/c/elish-pc/work/SYSTEM_new << 'EOF'
cd \ControlSet001\Enum\ACPI\QCOM0597\0\Device Parameters
setval 2
FirmwareIdentified
dword:1
RoleSwitchMode
dword:0
commit
EOF

echo "=== After patch ==="
hivexsh /mnt/c/elish-pc/work/SYSTEM_new << 'EOF'
cd \ControlSet001\Enum\ACPI\QCOM0597\0\Device Parameters
lsval
EOF
