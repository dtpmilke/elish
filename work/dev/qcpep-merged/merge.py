import struct, hashlib, sys
B='C:/elish-pc/work/dev/d3-pep/qcpep8250.src1216.sys'            # signed base 1216D3CA
I='C:/elish-pc/work/dev/qcpep-icb/qcpep8250.icb3-b2.unsigned.sys' # ICB (v2a) unsigned 1EF5962E
L='C:/elish-pc/work/dev/qcpep-lpi/out/qcpep8250-lpi.unsigned.sys' # LPI unsigned 99474EE8
base=open(B,'rb').read(); icb=open(I,'rb').read(); lpi=open(L,'rb').read()
print('sizes base/icb/lpi', len(base), len(icb), len(lpi))
N=len(icb); assert len(lpi)==N
b=base[:N]
def diffs(a,c):
    out=[]; i=0
    while i<N:
        if a[i]!=c[i]:
            j=i
            while j<N and a[j]!=c[j]: j+=1
            out.append((i,j)); i=j
        else: i+=1
    return out
dA=diffs(b,icb); dB=diffs(b,lpi)
print('ICB diff runs',len(dA),' LPI diff runs',len(dB))
# PE header facts
pe=struct.unpack_from('<I',base,0x3c)[0]
opt=pe+24; chk_off=opt+64; secdir=opt+112+4*8   # DataDirectory[4] = security
print('pe',hex(pe),'checksum field @',hex(chk_off),'security dir @',hex(secdir))
def mark(runs):
    s=set()
    for a,c in runs:
        for k in range(a,c): s.add(k)
    return s
A=mark(dA); Bs=mark(dB)
# ignore header-only differences (checksum, cert dir) for overlap test
hdr=set(range(chk_off,chk_off+4))|set(range(secdir,secdir+8))
overlap=(A&Bs)-hdr
print('overlap (excluding checksum/certdir):',len(overlap))
for r in dA[:30]: print('  ICB  %06x-%06x len %d'%(r[0],r[1],r[1]-r[0]))
for r in dB[:30]: print('  LPI  %06x-%06x len %d'%(r[0],r[1],r[1]-r[0]))
if overlap: 
    print('OVERLAP at', sorted(overlap)[:20]); sys.exit(2)
m=bytearray(b)
for a,c in dA: m[a:c]=icb[a:c]
for a,c in dB: m[a:c]=lpi[a:c]
# PE checksum
def pe_checksum(data, chk_off):
    d=bytearray(data); d[chk_off:chk_off+4]=b'\0\0\0\0'
    s=0; n=len(d)
    if n%2: d+=b'\0'
    for i in range(0,len(d),2):
        s+=d[i]|(d[i+1]<<8)
        s=(s&0xffff)+(s>>16)
    s=(s&0xffff)+(s>>16)
    return (s+n)&0xffffffff
# both inputs already have cert stripped (sizes equal); take cert dir/size from the unsigned ICB header
m[secdir:secdir+8]=icb[secdir:secdir+8]
cs=pe_checksum(bytes(m),chk_off); struct.pack_into('<I',m,chk_off,cs)
open('qcpep8250-merged.unsigned.sys','wb').write(m)
print('merged sha1',hashlib.sha1(m).hexdigest(),'checksum',hex(cs),'size',len(m))
# self-check: recompute known checksums on icb/lpi to validate the function
print('icb checksum  stored',hex(struct.unpack_from('<I',icb,chk_off)[0]),'computed',hex(pe_checksum(icb,chk_off)))
print('lpi checksum  stored',hex(struct.unpack_from('<I',lpi,chk_off)[0]),'computed',hex(pe_checksum(lpi,chk_off)))
