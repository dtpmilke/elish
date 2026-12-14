# Verify-only: проверяет старые байты/инструкции p1k и декодирует новые слова. Ничего не пишет в бинарник.
import sys,struct,hashlib; sys.path.insert(0,'.')
from pex import *
def b(pc,t): d=(t-pc)>>2; assert -(1<<25)<=d<(1<<25); return 0x14000000|(d&0x3ffffff)
def cbnz_w(pc,t,rt): d=(t-pc)>>2; return 0x35000000|((d&0x7ffff)<<5)|rt
def movw(rd,imm): return 0x52800000|(imm<<5)|rd
NOP=0xd503201f; RET=0xd65f03c0
P=[ # (tag, rva, expect_old_text, new_word, comment)
 ('P1', 0x128c10,'b.ne #0x128db4', b(0x128c10,0x128db4),'HAL-select: не заполнять HAL (слоты PHY/PLL = NULL)'),
 ('P2', 0x101c38,'tbnz w8, #0, #0x101d90', b(0x101c38,0x101d90),'DSI open: всегда HW-skip'),
 ('P3', 0x101f98,'tbnz w1, #0, #0x1020ac', b(0x101f98,0x1020ac),'DSI close: всегда HW-skip'),
 ('P4a',0x1024b0,'mov x14, #0x2000', movw(0,0),'102410 release: mov w0,#0'),
 ('P4b',0x1024b4,'cbz w19, #0x1024c4', b(0x1024b4,0x102564),'102410 release: b 102564 (мимо MMIO и 127c20)'),
 ('P5', 0xf80b8,'mov x14, #0x2000', b(0xf80b8,0xf8170),'f7fb0 inline release: мимо MMIO и bl 127c20'),
 ('P6', 0xf352c,'cbz w22, #0xf353c', b(0xf352c,0xf35e0),'f3188 inline release: мимо MMIO и bl 127c20'),
 ('P7', 0xf38dc,'bl #0x102c10', movw(0,0),'f3668: 102c10 (ctrl config) -> успех'),
 ('P8', 0xf3818,'mov w4, #0', movw(4,1),'f3668: f5288 w4=1 => пропуск 1019d8/104298'),
 ('P9a',0x100838,'cmp w10, #0x16', cbnz_w(0x100838,0x101224,10),'100790 dispatcher: cmd!=1 -> return 0'),
 ('P9b',0x10083c,'b.hi #0x101218', NOP,'100790 dispatcher: nop'),
 ('P10a',0xf5078,'stp x19, x20, [sp, #-0x30]!', movw(0,0),'f5078 DCS-seq sender: return 0'),
 ('P10b',0xf507c,'stp x21, x22, [sp, #0x10]', RET,'f5078 DCS-seq sender: ret'),
]
print('file',P_ if False else 'p1k sha1',hashlib.sha1(B).hexdigest())
for tag,rva,exp,new,c in P:
    old=u32(rva); i=list(md.disasm(struct.pack('<I',old),rva))[0]; t='%s %s'%(i.mnemonic,i.op_str)
    n=list(md.disasm(struct.pack('<I',new),rva))[0]; nt='%s %s'%(n.mnemonic,n.op_str)
    ok='OK ' if t==exp else 'MISMATCH(%s)'%t
    print('%-5s %-8x sec=%-5s old %08x %-34s -> new %08x %-24s %s %s'%(tag,rva,sec_of(rva),old,t,new,nt,ok,c))
