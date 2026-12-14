from flow import *
for sec in a.sections:
    if sec.Characteristics&0x20000000:continue
    for pat in [rb'[ -~]{5,}',rb'(?:[ -~]\x00){5,}']:
        for m in re.finditer(pat,sec.get_data()):
            s=m[0].replace(b'\x00',b'').decode()
            if re.search(sys.argv[1],s,re.I):print(hex(sec.VirtualAddress+m.start()),s[:100])

