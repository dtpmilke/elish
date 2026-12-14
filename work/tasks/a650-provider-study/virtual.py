from flow import *
starts=functions(a)
c.skipdata=True
for sec in a.sections:
    if not sec.Characteristics&0x20000000:continue
    pending={}
    for pc,_,op,arg in c.disasm_lite(sec.get_data(),sec.VirtualAddress):
        if op=='ldr':
            m=re.fullmatch(r'(x\d+), \[(x\d+), #(0x[\da-f]+)\]',arg)
            if m: pending[m[1]]=pc,m[2],int(m[3],16)
        if op=='blr' and arg in pending:
            site,reg,offset=pending.pop(arg)
            if pc-site<100 and offset in [0x78,0x88,0x98,0x90,0xa0]:
                print('%x %x %x %x'%(starts[bisect_right(starts,pc)-1],site,pc,offset))

