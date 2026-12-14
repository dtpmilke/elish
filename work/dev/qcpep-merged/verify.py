import struct
M=open('qcpep8250-merged.unsigned.sys','rb').read()
I=open('C:/elish-pc/work/dev/qcpep-icb/qcpep8250.icb3-b2.unsigned.sys','rb').read()
L=open('C:/elish-pc/work/dev/qcpep-lpi/out/qcpep8250-lpi.unsigned.sys','rb').read()
base=open('C:/elish-pc/work/dev/d3-pep/qcpep8250.src1216.sys','rb').read()[:len(M)]
chk=0x150
def runs(a,b):
    r=[];i=0
    while i<len(a):
        if a[i]!=b[i]:
            j=i
            while j<len(a) and a[j]!=b[j]: j+=1
            r.append((i,j));i=j
        else:i+=1
    return r
def nohdr(rs): return [r for r in rs if not (0x150<=r[0]<0x154 or 0x1a0<=r[0]<0x1a8)]
dMI=nohdr(runs(M,I)); dML=nohdr(runs(M,L)); dBI=nohdr(runs(base,I)); dBL=nohdr(runs(base,L))
print('merged vs ICB : %d runs (expected = LPI runs excluding header %d)'%(len(dMI),len(dBL)), 'OK' if dMI==dBL else 'MISMATCH')
print('merged vs LPI : %d runs (expected = ICB runs excluding header %d)'%(len(dML),len(dBI)), 'OK' if dML==dBI else 'MISMATCH')
# every byte of ICB patch regions equals ICB; of LPI regions equals LPI; rest equals base
ok=True
cov=set()
for a,c in dBI:
    ok&= M[a:c]==I[a:c]; cov|=set(range(a,c))
for a,c in dBL:
    ok&= M[a:c]==L[a:c]; cov|=set(range(a,c))
rest=[k for k in range(len(M)) if k not in cov and not (0x150<=k<0x154 or 0x1a0<=k<0x1a8) and M[k]!=base[k]]
print('patch regions equal to source patches:',ok,'| bytes outside patches that differ from base:',len(rest))
print('security dir (merged) :',struct.unpack_from('<II',M,0x1a0),' ICB:',struct.unpack_from('<II',I,0x1a0),' LPI:',struct.unpack_from('<II',L,0x1a0))
print('size',len(M))
