"""Static, pinned cross-check. No driver loading or live calls."""
from pathlib import Path
import runpy,re,struct,hashlib
base=Path(__file__).resolve().parent
origin=runpy.run_path(str(base/'verify-origin.py'))
v=origin['v']
check=v['verify']
a,b=v['a'],v['b']
v['slot'](0x30,0x32830,0x7148)
v['slot'](0xa8,0x338a0,0x71fc)
check(a,{
0x2658cc:'add x2, sp, #0x18',0x2659f8:'add x2, sp, #8',0x2659fc:'bl #0x3580',
0x35bc:'cbnz w0, #0x363c',0x35c0:'cbz w1, #0x3638',0x3638:'mov w8, #3',0x363c:'str w8, [x2]',
0x265c70:'mov x2, #0x128',0x265c78:'ldr x19, [sp, #0x48]',0x265c88:'ldr w1, [sp, #8]',
0x265c8c:'add x2, sp, #0x1d8',0x265c90:'ldr x0, [sp, #0x20]',0x265c94:'blr x19',
0x265cd0:'ldr x10, [sp, #0x1d8]',0x265cd4:'cmp x10, #8',0x265d10:'mov x11, #0x18',
0x265d48:'add x8, sp, #0x1e0',0x265d50:'ldp x8, x9, [x10]',0x265d54:'stp x8, x9, [x0]',
0x265d58:'ldr x10, [x10, #0x10]',0x265d5c:'str x10, [x0, #0x10]',
0x265d68:'add x9, x22, w8, uxtw #4',0x265d6c:'str x0, [x9, #0x48]',
0x267154:'ldr x25, [x24, #0x10]',0x26715c:'ldr x19, [x26, #0xa8]',
0x26716c:'mov x0, x25',0x267170:'blr x19',0x267174:'mov w19, w0',
0x2671b0:'stp xzr, xzr, [x24, #8]'})
check(b,{
0x328c8:'ldr x2, [sp, #0x20]',0x328cc:'ldr w1, [sp, #0x18]',0x328d0:'ldr x0, [sp, #0x28]',
0x328d4:'bl #0x31190',0x31248:'mov x2, #0x128',0x31264:'bl #0x195e0',
0x19708:'mov x2, #0x128',0x19878:'mov x8, #0x1068',0x19888:'mov x8, #0x38',
0x19894:'add x8, x8, #8',0x19898:'ldr w9, [sp, #0x40]',0x198a0:'cmp w8, w9',
0x198a4:'b.ne #0x19990',0x198c4:'add x11, x10, x8',0x198cc:'add x10, x8, #8',
0x198d8:'mov x8, #0x18',0x198e4:'add x8, x8, #8',0x198e8:'str x11, [x8]',
0x19928:'ldrb w8, [x11]',0x1992c:'strb w8, [x9]',0x19950:'add x11, x8, #4',
0x19970:'add x9, x8, #0x10',0x19974:'ldr w8, [x11]',0x19978:'str w8, [x9]',
0x19984:'add x9, x8, #1',0x1998c:'str x9, [x8]',0x33930:'ldr x0, [sp, #0x20]',0x33934:'bl #0x2c4c0'})
raw=(base.parent/'a650-mmu-sync/mmu-live.log').read_bytes()
assert hashlib.sha256(raw).hexdigest().upper()=='F1E9E6FAE631FA00FC27C72A3886467A4FA03308EC06B39B5CDE181DB4CE7542'
data,=re.findall(r'\\0060\\1\\CTXI MAP=([A-Fa-f0-9-]+)$',raw.decode('utf-8-sig').replace('\r',''),re.M)
assert sorted(struct.iter_unpack('BBB',bytes.fromhex(data.replace('-',''))))==[(3,0,4),(3,1,16),(3,2,4),(3,3,4)]
print('PASS v1 +30 MMU/client/output, 0x128 list, 0x18 rows, borrowed context +8, selector +10')
print('PASS saved CTXI client 3 CB0..3 selectors 4/16/4/4. +a8 consumes attachment, not bank pointer')
print('No evidence of active bank, SID traffic, runtime branch, or completed detach')
