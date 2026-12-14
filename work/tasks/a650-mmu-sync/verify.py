"""Pinned qcsmmu on PC only. No driver calls."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'a650-provider-study'))
from trace import b,code
def check(pc,expected):
    i,=code(b,pc,pc+4)
    if i.mnemonic+' '+i.op_str!=expected:
        raise ValueError(hex(pc))
for pc,line in {
0x7134:'adrp x8, #0x32000',0x7138:'add x8, x8, #0x700',0x713c:'str x8, [sp, #0x220]',
0x32798:'bl #0x31300',0x31398:'bl #0x18f80',0x19230:'b.eq #0x193a8',
0x19238:'mov x8, #0x2210',0x19244:'add w10, w8, #1',0x19254:'str w10, [x8]',
0x192f8:'cmp w8, #1',0x19324:'bl #0x38a70',0x193ac:'mov x8, #0x2210',
0x193b8:'sub w10, w8, #1',0x193c8:'str w10, [x8]',0x19470:'b.ne #0x19518',0x19498:'bl #0x38d40',
0x7338:'adrp x8, #0x35000',0x733c:'add x8, x8, #0x700',0x7340:'str x8, [sp, #0x380]',
0x35794:'bl #0x27340',0x27588:'bl #0x1aba8',0x1ac78:'mov x8, #0x2210',
0x1ac88:'b.eq #0x1ad84',0x1ac90:'mov x8, #0x269c',0x1ac9c:'tbz w8, #1, #0x1acc8',
0x1acb8:'bl #0x1b280',0x1ace4:'bl #0x12d50',0x1acfc:'bl #0x12da8',
0x1ad14:'bl #0x12e00',0x1ad40:'tbz w8, #0, #0x1ad84',0x1ad80:'b #0x1ad3c',
0x1e468:'bl #0x1bc30',0x1e510:'mov x8, #0x269c',0x1e51c:'str w8, [x9]',
0x5f38:'tbz w8, #1, #0x5fdc',0x5f40:'mov x8, #0x26a8',0x5f50:'b.ne #0x5fdc',
0x5fc8:'and w10, w8, #0xfffffffd',0x5fd8:'str w10, [x8]'
}.items():check(pc,line)
if b.get_data(0x3f870,34).decode('utf-16le')!='\\MMU_ERRATA\0Type\0': raise ValueError('name')
try:check(0x1ac88,'b.ne #0x1ad84')
except ValueError:pass
else:raise ValueError('wrong polarity accepted')
print('PASS v1 +28 vote, +188 flush, zero skips sync, errata bit 1 and fallback, inverse branch rejected')
