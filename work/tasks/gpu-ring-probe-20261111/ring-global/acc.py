import re,struct
D='C:/elish-pc/work/tasks/gpu-invalidparam-20261111/trace/full.disasm.txt'
LO,HI=0x1401c6b7c,0x1401c6c80
rx=re.compile(r'^\s*([0-9a-f]+):\s+[0-9a-f]{8}\s+(\S+)\s*(.*)$')
reg={}  # reg->(val,age)
out=[]
fn=None
for ln in open(D,encoding='utf-8',errors='replace'):
    m=rx.match(ln)
    if not m: continue
    a=int(m.group(1),16);op=m.group(2);ar=m.group(3).split('//')[0].strip()
    if a>0x140126000+0x1000: pass
    pass
    for r in list(reg):
        v,age=reg[r]
        if age>40: del reg[r]
        else: reg[r]=(v,age+1)
    if op=='adrp':
        mm=re.match(r'(x\d+), (0x[0-9a-f]+)',ar)
        if mm: v=int(mm.group(2),16); reg[mm.group(1)]=(v,0) if 0x1401c6000==v else None
        if mm and reg[mm.group(1)] is None: del reg[mm.group(1)]
        continue
    if op=='add':
        mm=re.match(r'(x\d+), (x\d+), #(0x[0-9a-f]+)',ar)
        if mm and mm.group(2) in reg:
            v=reg[mm.group(2)][0]+int(mm.group(3),16)
            if LO<=v<HI: out.append((a,'addr',hex(v),ar)); reg[mm.group(1)]=(v,0)
            elif mm.group(1)!=mm.group(2): reg.pop(mm.group(1),None)
            continue
    mm=re.match(r'(?:w|x)\d+, \[(x\d+)(?:, #(-?0x[0-9a-f]+|-?\d+))?\]',ar)
    if mm is None: mm=re.match(r'(?:w|x)\d+, (?:w|x)\d+, \[(x\d+)(?:, #(-?0x[0-9a-f]+|-?\d+))?\]',ar)
    if mm and mm.group(1) in reg and op.startswith(('ldr','str','ldp','stp','ldax','stl','ldar','stlr','ldadd')):
        off=int(mm.group(2),0) if mm.group(2) else 0
        v=reg[mm.group(1)][0]+off
        out.append((a,op,hex(v),ar))
        continue
    # reg overwritten
    mm=re.match(r'(x\d+),',ar)
    if mm and mm.group(1) in reg and not op.startswith(('str','cmp','tst','b','cb','tb','stp')): del reg[mm.group(1)]
for o in out: print('%x'%o[0],*o[1:])
