import sys,re
sys.dont_write_bytecode=True
sys.path.insert(0,'C:/elish-pc/work/tasks/display-scout-20261114/mdp')
from pex import *
ins=dis(0x132e8,0x13eb0)
R={};tab={}
for i in ins:
    m=i.mnemonic;o=i.op_str;ops=i.operands
    if m=='adrp': R[i.reg_name(ops[0].reg)]=ops[1].imm
    elif m=='add' and len(ops)==3 and ops[2].type==2 and ops[1].type==1:
        s=i.reg_name(ops[1].reg);d=i.reg_name(ops[0].reg)
        if s in R and s!='sp': R[d]=R[s]+ops[2].imm
        else: R.pop(d,None)
    elif m=='str':
        mm=re.match(r'(\w+), \[sp, #(0x[0-9a-f]+)\]$',o)
        if mm and mm.group(1) in R: tab[int(mm.group(2),16)]=R[mm.group(1)]
    elif m=='stp':
        mm=re.match(r'(\w+), (\w+), \[sp, #(0x[0-9a-f]+)\]$',o)
        if mm:
            off=int(mm.group(3),16)
            if mm.group(1) in R: tab[off]=R[mm.group(1)]
            if mm.group(2) in R: tab[off+8]=R[mm.group(2)]
    elif m=='mov' and ops[1].type==2: R[i.reg_name(ops[0].reg)]=ops[1].imm
    elif m=='ldr' and ops[1].type==2 and re.match(r'x\d+',o):
        a=ops[1].imm
        try: R[i.reg_name(ops[0].reg)]=u64(a)
        except Exception: pass
for off in sorted(tab):
    v=tab[off]
    s=sec_of(v) if 0<v<0x400000 else ''
    if s in('.text','PAGE'):
        print('tab+%#x (sp+%#x) -> %#x %s'%(off-0x50,off,v,s))
