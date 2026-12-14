"""Offline contract evidence only. No vendor calls or driver changes."""
from slots import vt,ptr
from trace import a,b,base,code,env
import re,struct,subprocess,sys
from bisect import bisect_right
if not __debug__: raise RuntimeError("enable assertions")

def ins(pe,pc):
    i,=code(pe,pc,pc+4)
    return i.mnemonic+' '+i.op_str

def check(pe,markers):
    for pc,op in markers.items():
        assert ins(pe,pc)==op,(hex(pc),ins(pe,pc),op)
check(a,{0x265510:'adrp x9, #0x14b000',0x265514:'add x8, x9, #0xfe8',
         0x26553c:'str x8, [x22]',0x265898:'add x25, x22, #0xd0',
         0x26589c:'str x0, [x25]',0x2658cc:'add x2, sp, #0x18',
         0x29b214:'bl #0x2aa7e0',0x2aa888:'ldr x19, [x10, #0x30]',
         0x2aa8a8:'blr x19',0x2aa904:'ldr x19, [x8, #0x40]',
         0x2aa9b4:'ldr x20, [x8, #0x40]',0x2aa9f8:'str x22, [x25]',
         0x2aaa64:'ldr x19, [x8, #0x48]',0x2aaa84:'ldr x19, [x8, #0x38]',
         0x2665a0:'ldr x26, [x22, #0xd0]',0x266628:'ldp x0, x1, [x24, #8]',
         0x2666e0:'str x27, [x20, #0x50]',0x266c54:'ldr x0, [x22, #0x50]',
         0x266c5c:'str x0, [x26, #0x10]',0x267438:'stp x0, x25, [x22, #0x10]',
         0x26743c:'str x20, [x22, #0x28]',0x267844:'mov x23, x3',
         0x267960:'mov x2, x23',0x2679b4:'stp x21, x0, [x20, #0x28]',
         0x268084:'tbz w8, #0, #0x2680d8'})
# Resolve the provider builder independently of the client vtable.
def provider(offset):
    for pc in range(0x7134,0x7350,4):
        if ins(b,pc)==f'str x8, [sp, #{0x1f8+offset:#x}]':
            page=re.fullmatch(r'adrp x8, #(0x[0-9a-f]+)',ins(b,pc-8))
            delta=re.fullmatch(r'add x8, x8, #(0x[0-9a-f]+)',ins(b,pc-4))
            return int(page[1],16)+int(delta[1],16)
    raise ValueError(offset)
# QCDX virtual method, QCDX entry, load site, qcsmmu v1 slot, qcsmmu entry
rows=[
(0x30,0x266580,0x266614,0x50,0x32a00),(0x38,0x2668e0,0x266a44,0x58,0x32b40),
(0x40,0x266ae0,0x266c3c,0xa0,0x33760),(0x48,0x2670d0,0x26715c,0xa8,0x338a0),
(0x60,0x2672d0,0x267350,0xd0,0x33e70),(0x68,0x2674c0,0x26755c,0xf0,0x34370),
(0x78,0x267820,0x267944,0xe8,0x34230),(0x80,0x267a60,0x267adc,0x78,0x33030),
(0x88,0x267ba0,0x267cbc,0x120,0x34d00),(0x90,0x267dd0,0x267e70,0x128,0x34e50),
(0x98,0x267f70,0x268018,0x90,0x333c0),(0x98,0x267f70,0x268088,0x108,0x34700),
(0xa0,0x268150,0x26821c,0x110,0x34830),(0xa0,0x268150,0x268274,0x98,0x33630)]
directory=a.OPTIONAL_HEADER.DATA_DIRECTORY[3]
starts=sorted(v for v,u in struct.iter_unpack('<II',a.get_data(directory.VirtualAddress,directory.Size)) if v)
for slot,fn,site,off,target in rows:
    assert ptr(vt+slot)==fn==starts[bisect_right(starts,site)-1],hex(site)
    m=re.fullmatch(r'ldr (x\d+), \[x\d+, #'+hex(off)+r'\]',ins(a,site))
    assert m and 'blr '+m[1] in [ins(a,i) for i in range(site+4,site+52,4)],hex(site)
    assert provider(off)==target,(hex(off),hex(provider(off)))
    print(f'PASS QCDX VT+{slot:03x} {fn:x} load {site:x} -> v1+{off:03x} qcsmmu {target:x}')
for pc,dst in [(0x32aa4,0x278d0),(0x33804,0x2bd28),(0x33f14,0x2d4d8),
    (0x2d8a8,0x362f0),(0x342dc,0x2e470),(0x2e9b8,0x36630),
    (0x3345c,0x2a5f8),(0x2ac1c,0x15e58),(0x2ad40,0x2f6f8),(0x336c4,0x2b690),(0x2b924,0x2feb0),
    (0x34794,0x2f6f8),(0x348c4,0x2feb0),(0x34db4,0x30488),(0x34ef4,0x30a88),
    (0x2fc9c,0x15e58),(0x30954,0x15e58),(0x2fd78,0x16938),(0x30184,0x16938),
    (0x30ce8,0x16938),(0x161f4,0xf9d0),(0x16b74,0xfc38)]:
    check(b,{pc:f'bl #{dst:#x}'})
check(b,{0x161d4:'lsl x8, x8, #0xc',0x16b58:'mov w8, #0x1000'})
print('PASS two static paths converge on 15e58/16938; no runtime branch or TLB completion inferred')
aml=env['aml']
assert re.search(r'"GraphicsGmuPT",\s*(?:Zero,\s*){5}0x80000000',aml)
h=(base.parent/'a650-v0744/src/a650_gmu_domain.h').read_text()
defs={k:int(v,16) for k,v in re.findall(r'#define ELISH_GMU_(\w+) (0x[0-9a-f]+)u',h)}
for pc,reg,n in [(0x29b60c,9,0x1000000),(0x29b698,9,0x5f000000),(0x29b6e0,2,0x20000000)]:
    check(a,{pc:f'mov x{reg}, #{n:#x}'})
assert defs['ICACHE_IOVA']+defs['ICACHE_BYTES']==0x1000000
assert defs['DUMMY_IOVA']==0x1000000+0x5f000000
assert defs['UNCACHED_START']==defs['DUMMY_IOVA']+4096
assert defs['UNCACHED_END']==defs['DUMMY_IOVA']+0x20000000==0x80000000
print('PASS conditional 3-size layout compatible with local endpoints; returned bases unknown')
for task in ('gpu0-trial-20261213/kd-icb/verify-live.py','a650-v0744/verify42.py'):
    p=base.parent/task
    out=subprocess.check_output([sys.executable,'-B',str(p)],cwd=p.parent,text=True)
    for line in out.splitlines():
        if 'RUNTIME_' in line or '6:0 general' in line: print(line)
    if 'verify-live' in task: assert 'LIVE_SN14 [] LIVE_SN15 []' in out
    else: assert "['SH0'] ['MC0', 'ACV']" in out
print('PASS static evidence only')

