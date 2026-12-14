import sys, struct, capstone
p=sys.argv[1]; d=open(p,'rb').read()
pe=struct.unpack_from('<I',d,0x3c)[0]; ns=struct.unpack_from('<H',d,pe+6)[0]; so=struct.unpack_from('<H',d,pe+20)[0]
secs=[]
for i in range(ns):
    o=pe+24+so+40*i; n=d[o:o+8].rstrip(b'\0').decode(); vs,va,rs,ra=struct.unpack_from('<IIII',d,o+8); secs.append((n,va,vs,ra,rs))
def f(rva):
    for n,va,vs,ra,rs in secs:
        if va<=rva<va+max(vs,rs): return ra+rva-va,n
md=capstone.Cs(capstone.CS_ARCH_ARM64,capstone.CS_MODE_ARM)
for a in sys.argv[2:]:
    s,e=[int(x,16) for x in a.split('-')]
    fo,n=f(s); print('==',n,hex(s),'file',hex(fo))
    for i in md.disasm(d[fo:fo+e-s],s): print(hex(i.address),d[fo+i.address-s:fo+i.address-s+4].hex(),i.mnemonic,i.op_str)
