from pathlib import Path
import re
raw = Path('interfaces-utf8.log').read_text(encoding='utf-8-sig')
text = raw.encode('cp866').decode('cp1251')
assert text.encode('cp1251').decode('cp866') == raw
for suffix, guid in [('253A&SUBSYS_MTP08250&REV_0D1E#0','5b45201d-f2f2-4f3b-85bb-30ff1f953599'),('2509&SUBSYS_MTP08250&REV_0002#1','9833c712-3292-4ffb-b0f4-2bd20e1f7f66')]:
    link = 'ACPI#VEN_QCOM&DEV_'+suffix+'#{'+guid+'}'
    assert text.count(link)==1
    lines=text.split(link)[1].splitlines()
    assert guid in lines[2] and re.search(r'Состояние интерфейса:\s+Включено\s*$', lines[3])
    print('PASS',link)
Path('pnp.txt').write_text(text,encoding='utf-8')
