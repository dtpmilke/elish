import re

with open('C:\elish-pc\work\dev\d2-acpi\d2-zf0-ur20-DSDT.dsl', 'r', encoding='utf-8') as f:
    content = f.read()

# Locate Device (MMU1)
mmu1_pattern = r'Device \(MMU1\)\s*\{'
mmu1_match = re.search(mmu1_pattern, content)
if mmu1_match:
    mmu1_start = mmu1_match.start()
    # Inside Device(MMU1), remove Alias (\_SB.SVMJ, _HRV)
    alias_pattern = r'Alias \(\\_SB\.SVMJ, _HRV\)'
    content = re.sub(alias_pattern, '// Alias removed for B9 fix', content)

with open('C:\elish-pc\work\dev\gpu-prep-acpi\d2-zf0-ur20-DSDT-patched.dsl', 'w', encoding='utf-8') as f:
    f.write(content)
