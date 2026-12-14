"""Check the archived v1 attachment list and vote/flush paths. Offline."""
from pathlib import Path
import runpy
v=runpy.run_path(str(Path(__file__).with_name('inspect-v1.py')))['v']
b=v['b']
imports={i.address-b.OPTIONAL_HEADER.ImageBase:i.name for mod in b.DIRECTORY_ENTRY_IMPORT for i in mod.imports}
for r in (0x41238,0x41090,0x410a8):
    print(hex(r),imports[r])
v['verify'](b,{
0x2bd34:'str x1, [sp, #0x88]',0x2c2f4:'add x9, x8, #8',
0x2c2f8:'ldr x8, [sp, #0x88]',0x2c2fc:'str x8, [x9]',
0x2c358:'ldr x1, [sp, #0x20]',0x2c35c:'ldr x0, [sp, #0x18]',
0x2c360:'bl #0x26eb0',0x2c374:'b.ge #0x2c418',0x2c4a4:'ldr x0, [sp, #0x20]',
0x26eb8:'str x0, [sp, #0x40]',0x26ebc:'str x1, [sp, #0x38]',
0x26ec0:'mov w8, #0',0x26ec4:'str w8, [sp, #0x1c]',0x26f44:'mov x0, #0x18',
0x26f48:'bl #0x82d8',0x82f0:'adrp x8, #0x41000',0x82f4:'ldr x8, [x8, #0x238]',
0x82f8:'blr x8',0x26f58:'b.eq #0x26f70',0x26f64:'bl #0x8290',0x82bc:'add x9, x8, #0x10',
0x82c4:'str x8, [x9]',0x26f70:'mov x8, #0',0x26f88:'b.ne #0x26ff4',
0x26fec:'b #0x27008',0x26ff8:'add x8, x8, #0x10',0x27004:'bl #0xbe40',
0xbe88:'add x9, x8, #8',0xbe90:'str x8, [x9]',0x27084:'ldr w0, [sp, #0x1c]',
0x2734c:'mov w8, #0',0x27350:'str w8, [sp, #0x10]',0x27454:'add x8, x8, #0x10',
0x27468:'b.ne #0x274dc',0x27470:'str w8, [sp, #0x10]',0x274e0:'bl #0x8348',
0x8354:'add x8, x8, #8',0x8358:'ldr x0, [x8]',0x274f0:'b.eq #0x27620',
0x274f8:'bl #0x8368',0x8374:'add x8, x8, #0x10',0x8378:'ldr x0, [x8]',
0x27580:'add x8, x8, #8',0x27588:'bl #0x1aba8',0x27614:'bl #0x8348',
0x2761c:'b #0x274e8',0x27620:'ldr w0, [sp, #0x10]',
0x191fc:'mov x8, #0x2690',0x1921c:'ldr x8, [x8, #0x90]',0x19220:'blr x8',
0x19238:'mov x8, #0x2210',0x19244:'add w10, w8, #1',0x19254:'str w10, [x8]',
0x192fc:'b.ne #0x193a4',0x19318:'b.eq #0x193a4',0x19324:'bl #0x38a70',
0x19530:'ldr x8, [x8, #0xa8]',0x195b4:'mov w0, #0',
0x1ac4c:'mov x8, #0x2690',0x1ac6c:'ldr x8, [x8, #0x90]',0x1ac70:'blr x8',
0x1ad9c:'ldr x8, [x8, #0xa8]',0x1ada0:'blr x8'})
for start,end,slot,expect in [(0x26eb0,0x27090,'#0x1c',[0x26ec4]),(0x27340,0x274f4,'#0x10',[0x27350,0x27470])]:
    rows=list(v['code'](b,start,end))
    assert len(rows)==(end-start)//4
    assert [i.address for i in rows if i.mnemonic=='str' and i.op_str.endswith('[sp, '+slot+']')]==expect
print('PASS list insertion and iteration: non-null attachment does not prove a visited node.')
print('PASS +28 and +188 reference the same lock offset and counter. No live clock, attachment or TLB proof.')
