from pathlib import Path
from struct import unpack_from
from hashlib import sha256
u=Path('out-20261213-132414/nvtbb-recovery.unsigned.sys').read_bytes()
s=Path('../../dev/signed/nvtbb-d0-20261213.sys').read_bytes()
assert sha256(u).hexdigest()=='25835ccd7627a726a7003ca15e65d2f48b3b930e2b709a740391350ea75e2ea9'
opt=unpack_from('<I',u,60)[0]+24
assert unpack_from('<H',u,opt)[0]==0x20b
start,size=unpack_from('<II',s,opt+144)
assert start==len(u) and size>0 and start+size==len(s)
a=bytearray(s[:start])
for pos,n in [(opt+64,4),(opt+144,8)]:
    a[pos:pos+n]=u[pos:pos+n]
assert a==u
print('PASS unchanged PE except checksum, certificate directory and appended certificate')
