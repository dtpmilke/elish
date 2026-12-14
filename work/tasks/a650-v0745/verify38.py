from trace import p,b,cs,h,struct
if not __debug__:raise RuntimeError('assertions required')
print(h)
for a, op in {
0x107b88:'ldr x8, [x23, #0x28]',0x107b90:'ldr x19, [x8]',0x107ba8:'blr x19',
0x107bb0:'str w0, [x23, #0x30]',0x107bb4:'mov x0, x23',0x107bb8:'bl #0x107888',
0x10789c:'mov x21, x0',0x1078a8:'ldr w22, [x21, #0x30]',0x1078b0:'tbnz w9, #2, #0x1078c0',
0x1078b4:'ldr w8, [x21, #0x68]',0x1078b8:'cmp w22, w8',0x1078bc:'csel w22, w8, w22, hs',
0x1078c0:'tbnz w9, #0, #0x107918',0x1078c4:'ldr w8, [x21, #0x34]',
0x1078c8:'cmp w22, w8',0x1078cc:'b.ne #0x107918',0x107914:'tbz w8, #2, #0x10799c',
0x10791c:'ldr x8, [x21, #0x10]',0x107920:'ldr x19, [x8, #8]',0x107934:'mov w2, w22',
0x107938:'mov x1, x23',0x10793c:'mov x0, x21',0x107940:'blr x19',0x107944:'mov w22, w0',
0x10799c:'mov w1, w22',0x1079a4:'bl #0x1076c8',0x1076e4:'mov x19, x0',
0x1076e8:'ldp w9, w25, [x19, #0x30]',0x1076ec:'str w1, [x19, #0x34]'
}.items():
    i=next(cs.disasm(b[a:a+4],a))
    assert i.mnemonic+' '+i.op_str==op,(hex(a),i.mnemonic,i.op_str)
print('PASS 107ba8 -> requested +30 -> optional clamp +68 -> conditional callback 107940 -> state +34')
print('No DDR completion implied by either stored value')
base=p.OPTIONAL_HEADER.ImageBase
hits=[]
for s in p.sections:
    if s.Characteristics & 0x20000000: continue
    for off in range(s.VirtualAddress,s.VirtualAddress+s.Misc_VirtualSize-7,8):
        v=struct.unpack_from('<Q',b,off)[0]-base
        if 0x1d48f0<=v<0x1d4b20: hits.append((hex(off),hex(v)))
print('aligned VA pointers to ten table slots in non-executable sections:',hits[:20],'count',len(hits))
def ptr(off):
    return struct.unpack_from('<Q',b,off)[0]-base
def name(off):
    return b[ptr(off):ptr(off)+64].split(b'\0')[0]
assert ptr(0x1a0840)==0x1ac0a0 and name(0x1ac0a0)==b'/icb/arbiter'
assert struct.unpack_from('<I',b,0x1ac0d0)[0]==2
assert ptr(0x1ac0d8)==0x1b5c40 and name(0x1b5c40)==b'/icb/arbiter'
assert name(0x1b5c88)==b'/icb/arbiter/display'
assert b[0x1ac0a8:0x1ac0b0]==bytes(8)
print('PASS 1a0840 -> 1ac0a0 -> pair 1b5c40 arbiter, 1b5c88 display. Static node +8 zero, runtime target unresolved.')
