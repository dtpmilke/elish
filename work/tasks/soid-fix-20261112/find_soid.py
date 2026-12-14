import struct,re,sys,subprocess
sys.path.insert(0,'/mnt/c/elish-pc/data/xe/elish-gpu/tools')
from capstone import Cs,CS_ARCH_ARM64,CS_MODE_ARM
p='/home/localuser/Mu-Silicium/Build/elishPkg/RELEASE_CLANGPDB/AARCH64/BdsDxe.efi'
d=open(p,'rb').read()
pe=struct.unpack_from('<I',d,0x3c)[0]; ns=struct.unpack_from('<H',d,pe+6)[0]; so=struct.unpack_from('<H',d,pe+20)[0]
S=[struct.unpack_from('<4I',d,pe+24+so+40*k+8) for k in range(ns)]
def off2rva(o):
    for vs,va,rs,ro in S:
        if ro<=o<ro+rs: return va+o-ro
def rva2off(r):
    for vs,va,rs,ro in S:
        if va<=r<va+rs: return ro+r-va
md=Cs(CS_ARCH_ARM64,CS_MODE_ARM)
for m in re.finditer(rb'[\x20-\x3f]\x89\xa8\x72',d):
    o=m.start(); r=off2rva(o)
    print('movk SOID-hi @ off',hex(o),'rva',hex(r))
    st=rva2off(r-0xc0)
    for x in md.disasm(d[st:st+0x1a0],r-0xc0):
        print('%x: %s %s'%(x.address,x.mnemonic,x.op_str))
