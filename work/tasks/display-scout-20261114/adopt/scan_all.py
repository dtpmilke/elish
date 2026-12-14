import sys,pickle; sys.path.insert(0,'.')
from pex import *
INS={}
for n,va,vsz,rsz,rp,ch in SECS:
    if n in ('.text','PAGE','INIT','DxKmdAto'):
        sz=min(vsz,rsz)&~3
        code=B[rp:rp+sz]
        # chunked, skipping invalid words
        a=0
        while a<sz:
            got=False
            for i in md.disasm(code[a:],va+a):
                INS[i.address]=(i.mnemonic,i.op_str,struct.unpack('<I',i.bytes)[0]); a=i.address-va+4; got=True
            if a<sz and not (va+a) in INS:
                w=struct.unpack_from('<I',code,a)[0]
                INS[va+a]=('.word','%08x'%w,w); a+=4
BL={};TB={}
for a,(m,o,w) in INS.items():
    if m=='bl':
        t=int(o.lstrip('#'),16); BL.setdefault(t,[]).append(a)
    elif m=='b':
        t=int(o.lstrip('#'),16); TB.setdefault(t,[]).append(a)
pickle.dump((INS,BL,TB),open('scan.pkl','wb'))
print(len(INS),len(BL),len(TB))
