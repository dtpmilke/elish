"""Check the archived client and provider. No target access."""
import sys,struct
from pathlib import Path
base=Path(__file__).resolve().parent
sys.path.insert(0,str(base.parent/'a650-provider-study'))
from trace import a,b,code
def require(ok,msg):
    if not ok:raise ValueError(msg)
def check(pe,items):
    for pc,op in items.items():
        i,=code(pe,pc,pc+4)
        require(i.mnemonic+' '+i.op_str==op,(hex(pc),i.mnemonic,i.op_str))
check(a,{0x2658cc:'add x2, sp, #0x18',0x2658e4:'ldr x8, [sp, #0x20]',
0x2658ec:'stp x8, x24, [x22, #0x10]',0x37e8:'ldr x22, [x20, #0xd0]',
0x3870:'ldr x23, [x20, #0x10]',0x38c8:'ldr x19, [x22, #0x28]',
0x38d4:'uxtb w1, w21',0x38d8:'mov x0, x23',0x38dc:'blr x19',0x38e0:'mov w19, w0'})
check(b,{0x7110:'str x8, [sp, #0x200]',0x712c:'ldr w8, #0x75a0',
0x7130:'str w8, [sp, #0x218]',0x7134:'adrp x8, #0x32000',0x7138:'add x8, x8, #0x700',
0x713c:'str x8, [sp, #0x220]',0x32708:'str x0, [sp, #0x20]',0x3270c:'uxtb w8, w1',
0x32798:'bl #0x31300',0x31398:'bl #0x18f80',0x31420:'ldr w0, [sp, #0x1c]',
0x32820:'ldr w0, [sp, #0x1c]',0x19220:'blr x8',0x19224:'ldrb w8, [sp, #8]',
0x19230:'b.eq #0x193a8',0x19244:'add w10, w8, #1',0x19254:'str w10, [x8]',
0x192f8:'cmp w8, #1',0x192fc:'b.ne #0x193a4',0x19304:'mov x8, #0x2698',
0x19318:'b.eq #0x193a4',0x19324:'bl #0x38a70',0x193b8:'sub w10, w8, #1',
0x193c8:'str w10, [x8]',0x19470:'b.ne #0x19518',0x19478:'mov x8, #0x2698',
0x1948c:'b.eq #0x19518',0x19498:'bl #0x38d40',0x19534:'blr x8',0x195b4:'mov w0, #0',
0x1dd24:'add x9, x8, #0x850',0x1dd68:'add x8, x8, #0x860',0x1e020:'bl #0x1bc30',
0x1e0bc:'b.eq #0x1e0cc',0x1e0d8:'mov x8, #0x2698',0x1e0e4:'strb w8, [x9]'})
require(b.get_data(0x75a0,4)==b'MMUI','signature')
require(b.get_data(0x3f850,12).decode('utf-16le')=='\\SCLCK','subkey')
require(b.get_data(0x3f860,14).decode('utf-16le')=='Enabled','field')
returns=[i.address for i in code(b,0x18f80,0x195c8) if i.mnemonic=='b' and i.op_str=='#0x195b8']
require(returns==[0x190b0,0x19150,0x191f4],returns)
print('PASS Context, MMUI, v1 vote +28, boolean, three early exits before counter, SCLCK transitions, zero result after update')
