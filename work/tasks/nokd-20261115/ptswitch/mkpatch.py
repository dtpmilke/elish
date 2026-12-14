import sys,struct
sys.path.insert(0,r'C:\Users\localuser\AppData\Local\Temp\claude\61877f75a4604995\94947bd1-c483-478d-b342-92cfb01c6602\scratchpad')
import qdis as D
def ldr_lit_w(rt,pc,tgt):
    d=(tgt-pc)//4; assert (tgt-pc)%4==0 and -(1<<18)<=d<(1<<18)
    return 0x18000000|((d&0x7ffff)<<5)|rt
def cbz_x(rt,pc,tgt):
    d=(tgt-pc)//4; return 0xb4000000|((d&0x7ffff)<<5)|rt
def movz_w(rt,imm,hw=0): return 0x52800000|(hw<<21)|(imm<<5)|rt
def movk_w(rt,imm,hw): return 0x72800000|(hw<<21)|(imm<<5)|rt
def str_w_post4(rt,rn): return 0xb8000400|(4<<12)|(rn<<5)|rt
NOP=0xd503201f
EMIT_START=0x1e014; RET=0x1e084
words=[]
# prefix: 3 new words: WAIT_FOR_ME, EVENT_WRITE(CACHE_INVALIDATE)
words+= [movz_w(8,0x8000), movk_w(8,0x7013,1), str_w_post4(8,0)]
words+= [movz_w(9,1),      movk_w(9,0x7046,1), str_w_post4(9,0)]
words+= [movz_w(10,0x31),  str_w_post4(10,0)]
# REG_TO_MEM (compact, same 4 words as before)
pc=EMIT_START+4*len(words); words.append(0xf949bce8)                    # ldr x8,[x7,#0x1378]
pc=EMIT_START+4*len(words); words.append(cbz_x(8,pc,RET))              # cbz x8,ret
pc=EMIT_START+4*len(words); words.append(ldr_lit_w(12,pc,0x1e08c))     # ldr w12,=0x703e8003
words.append(0xf949b8ef)                                               # ldr x15,[x7,#0x1370]
words.append(str_w_post4(12,0))
words.append(0xf94d9ce8)                                               # ldr x8,[x7,#0x1b38]
words.append(0xb9400109)                                               # ldr w9,[x8]
words.append(0x3202012b)                                               # orr w11,w9,#0x40000000
words.append(str_w_post4(11,0))
words.append(str_w_post4(15,0))
words.append(0xd360fde8)                                               # lsr x8,x15,#32
words.append(str_w_post4(8,0))
n=(RET-EMIT_START)//4
assert len(words)<=n, (len(words),n)
words+= [NOP]*(n-len(words))
PATCH={}  # rva -> word
for i,w in enumerate(words): PATCH[EMIT_START+4*i]=w
PATCH[0x1c6fc]=0x110032ca   # add w10,w22,#12 (was #9)
PATCH[0x1c704]=0x110042c8   # add w8,w22,#16 (was #0xd)
PATCH[0x1dfa4]=0x528000ea   # mov w10,#7 (was #4)
PATCH[0x1dfa8]=0x52800169   # mov w9,#11 (was #8)
def patched_image():
    b=bytearray(D.data)
    for r,w in PATCH.items(): struct.pack_into('<I',b,D.rva2off(r),w)
    return bytes(b)
if __name__=='__main__':
    import capstone
    md=D.md
    print('n_new_instrs',len([w for w in words if w!=NOP]),'slots',n)
    for r in sorted(PATCH):
        old=D.u32(r); w=PATCH[r]
        a=list(md.disasm(struct.pack('<I',old),r))[0]; c=list(md.disasm(struct.pack('<I',w),r))[0]
        print('%x  file %#x  %08x %-26s -> %08x %s %s'%(r,D.rva2off(r),old,a.mnemonic+' '+a.op_str,w,c.mnemonic,c.op_str))
