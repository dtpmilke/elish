from verify39 import verify_ops
import verify41
from trace import b,cs
from pathlib import Path
verify_ops({
0x113c54:'mov x0, x19',0x113c64:'bl #0x112640',0x112700:'bl #0x111f00',
0x111f30:'mov x23, x0',0x111f98:'str x23, [x10, #0x10]',
0x11208c:'ldr w8, [x23, #8]',0x112090:'cmp w8, #0x10',0x112094:'b.hi #0x112620',
0x1120ac:'mov w12, #8',0x1120b0:'movk w12, #1, lsl #16',
0x1120b8:'ldr w9, [x21]',0x1120c8:'cmp w9, #2',0x1120cc:'b.ne #0x112104',
0x1120d0:'ldr x8, [x23]',0x1120d4:'sxtw x9, w22',0x1120d8:'add x9, x8, x9, lsl #3',
0x1120e0:'ldr w10, [x9, #4]',0x1120e8:'and w11, w10, #1',0x1120ec:'mov x10, #0x14',
0x1120f0:'orr w1, w12, w11, lsl #8',0x1120fc:'add x0, x10, #0xd30',0x112100:'b #0x112140',
0x112104:'cmp w9, #9',0x11211c:'ldr w10, [x9, #4]',0x112124:'and w11, w10, #1',
0x11212c:'orr w1, w12, w11, lsl #8',0x112134:'mov x11, #0x1c30',0x112140:'bl #0xfe898',
0x112154:'add x10, x8, #0xa9',0x112170:'mov x13, #0x14',0x112180:'ldr w1, [x12, x11]',
0x112188:'bl #0xfe898',0x1122bc:'add x0, x10, #0xd38',0x1122ec:'bl #0xfe898',
0x112390:'mov w12, #8',0x112394:'movk w12, #1, lsl #16',0x1123a0:'b.lo #0x1120b4'})
for start,end,reg in [(0x112640,0x112700,'0'),(0x111f34,0x1120d0,'23')]:
    ins=list(cs.disasm(b[start:end],start))
    assert len(ins)*4==end-start
    for i in ins:
        if not i.mnemonic.startswith(('st','cb','tb','cmp','tst')):
            assert not i.op_str.startswith(('w'+reg+',','x'+reg+',')),(hex(i.address),i.op_str)
print('PASS immediate path 113c64 -> 112700 -> 111f00. DRV2 message/address/data offsets d30/d34/d38, stride 14 hex')
assert 0xa9*0x14==0xd34
words=[0x10008 | ((kind&1)<<8) for kind in range(3)]
assert words==[0x10008,0x10108,0x10008]
src=(Path(__file__).parent/'src/rpmh_boot.c').read_text()
assert 'wr(s,k+MSG,0x10108u)' in src and 'MSG=0x30' in src and 'CMD_STRIDE=20' in src
print('PASS types 0,1,2 ->',*[hex(x) for x in words],'. Local APSS requests type-1 encoding. This does not prove a live ACK.')
