"""Read-only exact093 control-handler audit; no device/full-emulation claim."""
from pathlib import Path
import runpy,contextlib,io,hashlib
P=Path(__file__).parent
with contextlib.redirect_stdout(io.StringIO()):d=runpy.run_path(str(P/'decode_sqe093_bounded.py'))
w=d['w'];jt=d['jt'];dec=d['dec'];print('FW_SHA256',hashlib.sha256(d['b']).hexdigest())
for opcode, expected in [(0x14,0x95f),(0x50,0xca0),(0x51,0xce9)]:
 assert w[jt+opcode]==expected
 print('DISPATCH',hex(opcode),hex(w[jt+opcode]))
assert w[0x969]==0x9ba63803 and w[0x96a]==0x98ed6010 and w[0x96b]==0xc982fffb
assert w[0xcca]==0x9c1f0006 and w[0xcda]==0xd40009e0
print('DERIVED_ARITHMETIC_NOT_FULL_EMULATION')
for sample in [0,5,6,7,0x80000000,0x80000006,0xffffffff]:
 delta=(sample-6)&0xffffffff
 print('WAIT_REF6',hex(sample),'delta',hex(delta),'exits',delta<0x80000000)
for i in range(6):
 print('PREFIX',i,hex(0x2900110000+((i&0xffff)*(0x20&0xffff)<<2)), 'bytes',hex(0x20*4))
for op in [0x14,0x50,0x51]:print('DISPATCH',hex(op),hex(w[jt+op]))
for a,n in [(0x951,0x20),(0xc90,0xb0),(0x315,0xb),(0x8f6,0x44)]:
 print('RANGE',hex(a),n)
 for pc in range(a,a+n):print(dec(pc))
print('REACHABLE CONTROL CALLEES')
for a,n in [(0x9e0,0x16),(0x323,6),(0x45c,0x62),(0xd1f,0x12)]:
 print('RANGE',hex(a),n)
 for pc in range(a,a+n):print(dec(pc))

print('SOURCE-DERIVED ARITHMETIC CHECKS; NOT HARDWARE EXECUTION')
for sample in [0,5,6,7,0x80000000,0x80000006,0xffffffff]:
 delta=(sample-6)&0xffffffff
 print('WAIT_REF6',hex(sample),'delta',hex(delta),'exit',delta<0x80000000)
for i in range(6):
 # 09e0..09eb uses four low-byte products: low16(index)*low16(DWORDS).
 a=i;b=0x20
 product=(((a>>8)&255)*(b&255)+((a&255)*((b>>8)&255)))<<8
 product+=(((a>>8)&255)*((b>>8)&255))<<16
 product+=(a&255)*(b&255)
 assert product==i*0x20
 print('PREFIX',i,hex(0x2900110000+product*4),'dwords',hex(b))
