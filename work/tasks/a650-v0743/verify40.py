"""Pinned qcpep instruction checks and a separate bounded model of type-1 waits."""
if not __debug__: raise RuntimeError('asserts required')
from verify39 import verify_ops
from trace import b,cs,struct
from itertools import permutations
verify_ops({
0x133270:'mvn w8, w1',0x133274:'and w21, w8, #1',0x133284:'mov w22, #0',
0x133288:'ands w23, w1, #2',0x133290:'b.ne #0x1333c4',0x133390:'strb w21, [x13, x5]',
0x13339c:'stp wzr, w11, [sp]',0x1333ac:'mov x1, sp',0x1333b0:'bl #0x10dd18',
0x1333b8:'cmp w0, #0',0x1333bc:'csel w22, w0, w22, ne',0x1333c0:'cbnz x12, #0x1332a0',
0x133504:'bl #0x10dd18',0x133640:'bl #0x10dd18',0x13364c:'ldr x14, [x24, #0xe98]',
0x133650:'cbz x14, #0x133658',0x133654:'cbz w23, #0x13365c',0x133658:'cbz w21, #0x13366c',
0x13365c:'ldr x0, [x19, #8]',0x133660:'mov w1, w22',0x133664:'bl #0x10cf40',
0x10dd44:'mov x23, x0',0x10dd48:'mov x20, x1',0x10e178:'ldr w8, [x23, #0x30]',
0x10e17c:'add w9, w8, #1',0x10e180:'str w9, [x23, #0x30]',0x10e184:'str w9, [x0]',
0x10e1d4:'csel w8, w8, w9, hs',0x10e1d8:'str w8, [x23, #0x34]',
0x10e1f4:'mov x2, x20',0x10e1f8:'mov x1, x23',0x10e200:'bl #0x113998',0x10e208:'mov w20, w0',
0x10e2e8:'mov w20, #0',0x10e3bc:'mov w0, w20',0x1139cc:'mov x23, x2',0x1139d8:'bl #0x113808',
0x11382c:'mov x21, x1',0x11384c:'ldr w8, [x21, #0x30]',0x113858:'str w8, [x20, #0x18]',
0x113974:'mov x0, x20',0x1139e0:'mov x19, x0',0x1139f0:'ldr w8, [x23]',0x1139f4:'cbz w8, #0x113bc4',
0x113bcc:'ldr w25, [x19, #0x18]',0x113c68:'mov w0, w25',
0x10cf5c:'mov w19, w1',0x10d034:'cmp w8, w19',0x10d038:'b.eq #0x10d05c',
0x10d050:'ldr w8, [x20, #0x34]',0x10d054:'cmp w19, w8',0x10d058:'b.ls #0x10d06c',
0x10d05c:'mov w2, #1',0x10d060:'mov w1, w19',0x10d068:'bl #0x112c68',
0x112c84:'mov w22, w1',0x112c88:'mov w23, w2',0x112ce0:'str w23, [x19, #0x18]',
0x112ce8:'str w22, [x19]',0x112d6c:'bl #0x109378',
0x10d818:'bl #0x112a60',0x10d824:'bl #0x1128b0',
0x112b48:'ldr w8, [x8]',0x112b4c:'str w8, [x0, #0x34]',0x112b60:'mov w8, #-1',
0x112b64:'str w8, [x0, #0x34]',0x1128ec:'ldr w10, [x21, #0x18]',0x1128f0:'sub w8, w10, #1',
0x1128f4:'tst w8, #0xfffffffd',0x1128fc:'ldr w23, [x21]',0x112900:'ldr w8, [x25, #0x34]',
0x112904:'cmp w23, w8',0x112908:'b.lo #0x112920',0x112928:'adr x9, #0x112a5c',
0x112970:'bl #0x1091d0'})
assert 0x112a5c+4*struct.unpack_from('<b',b,0x112a5d)[0]==0x112958
for start,end in [(0x1332a0,0x1333bc),(0x1333c0,0x133660)]:
    ins=list(cs.disasm(b[start:end],start))
    assert len(ins)*4==end-start
    assert not any(i.op_str.startswith(('w22,','x22,')) for i in ins)
print('PASS active W22 keeps last nonzero return; calls 133504 and 133640 do not replace it')
def calls_wait(flags,extra):
    return not (flags&1) or (extra and not(flags&2))
assert [[int(calls_wait(f,x)) for f in range(4)] for x in (False,True)]==[[1,0,1,0],[1,1,1,0]]
print('PASS flags 0..3, call 10cf40 for 0,2 when list empty and 0,1,2 otherwise. Call may skip blocking.')
def head(pending):return pending[0] if pending else 0xffffffff
def blocks(pending,key):return key in pending or key>head(pending)
assert not blocks([17],0) and blocks([17],19) and not blocks([],19)
for order in permutations((17,18,19)):
    pending=[17,18,19]
    for key in order:
        pending.remove(key)
        for target in (17,18,19):
            assert (target<head(pending))==all(v>target for v in pending)
            assert blocks(pending,target)==any(v<=target for v in pending)
print('PASS model: all six completion orders, type 1 waits for earlier outstanding IDs too. No wrap or hardware inference.')
