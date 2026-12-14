#!/bin/bash
set -e
cp -f /mnt/c/elish-pc/work/SYSTEM_mode3 /mnt/c/elish-pc/work/SYSTEM_clean

hivexsh -w /mnt/c/elish-pc/work/SYSTEM_clean << 'EOF'
cd \ControlSet001\Services\elishusb
setval 1
Start
dword:4
cd \ControlSet001\Enum\ACPI\QCOM0597\0\Device Parameters
setval 2
FirmwareIdentified
dword:1
RoleSwitchMode
dword:3
commit
EOF

hivexsh /mnt/c/elish-pc/work/SYSTEM_clean << 'EOF'
cd \ControlSet001\Services\elishusb
lsval Start
cd \ControlSet001\Enum\ACPI\QCOM0597\0\Device Parameters
lsval
EOF
