from flow import *
for val in sys.argv[1:]:
    n=int(val,16)
    for sec in a.sections:
        d=sec.get_data()
        for m in list(re.finditer(re.escape(struct.pack('<I',n)),d))[:12]:
            j=m.start()
            if j%4:continue
            print(val,hex(sec.VirtualAddress+j),d[j-12:j+16].hex(' ',4))

