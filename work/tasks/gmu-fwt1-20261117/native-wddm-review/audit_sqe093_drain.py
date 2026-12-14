"""Exact093 SMMU pre-TTBR versus WAIT_FOR_IDLE; offline bounded decode."""
from pathlib import Path
import runpy,contextlib,io,hashlib
P=Path(__file__).parent
with contextlib.redirect_stdout(io.StringIO()):d=runpy.run_path(str(P/'decode_sqe093_bounded.py'))
w,jt,dec=d['w'],d['jt'],d['dec']
print('FW_SHA256',hashlib.sha256(d['b']).hexdigest())
for op in [0x13,0x26,0x53]:print('DISPATCH',hex(op),hex(w[jt+op]))
assert list(w[0x431:0x436])==[0xa8000030,0x8b1d0080,0x8b1d0081,0xd8000000,0x981f0806]
assert w[0x9fd]==w[0x431] and w[0xa08]==w[0x432] and w[0xa0b]==w[0x432] and w[0xa0d]==w[0x433]
assert w[0xa1f]==0xd4000315 and w[0xa34]==0xd4000a39
assert [w[pc]&0xffff for pc in [0x9ff,0xa01,0xa03,0xa05,0xa07,0xa0a]]==[0x1c,0x18,0x1d,0x19,4,0x31]
print('EXACT_WFI_PRIMITIVES_AND_EVENT_OPERANDS_ASSERTED')
for a,n in [(w[jt+0x13],9),(w[jt+0x26],5),(0x9f1,0xa5),(0x315,0x20),(0x283,0x10),(0x292,0x1a),(0x42e,0x10)]:
 print('RANGE',hex(a),hex(n))
 for pc in range(a,a+n):print(dec(pc))
for name in ['sqe093-drain-pipe.xml','afuc-source/afuc.h','afuc-source/adreno_control_regs.xml','afuc-source/emu-regs.c','resource-adreno-pm4.xml']:
 b=(P/name).read_bytes();print('SOURCE',name,'SHA256',hashlib.sha256(b).hexdigest(),'GIT_BLOB_SHA1',hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest())
