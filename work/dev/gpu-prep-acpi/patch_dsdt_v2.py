import re

with open('C:\elish-pc\work\dev\d2-acpi\d2-zf0-ur20-DSDT.dsl', 'r', encoding='utf-8') as f:
    lines = f.readlines()

with open('C:\elish-pc\work\dev\gpu-prep-acpi\d2-zf0-ur20-DSDT-patched.dsl', 'w', encoding='utf-8') as f:
    in_mmu1 = False
    for line in lines:
        if 'Device (MMU1)' in line:
            in_mmu1 = True
            f.write(line)
        elif in_mmu1 and '}' in line:
            in_mmu1 = False
            f.write(line)
        elif in_mmu1 and 'Alias (\_SB.SVMJ, _HRV)' in line:
            # Comment it out
            f.write('            // ' + line.lstrip())
        else:
            f.write(line)
