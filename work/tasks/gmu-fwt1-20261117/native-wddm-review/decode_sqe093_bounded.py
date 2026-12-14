from pathlib import Path
import struct,hashlib
r=Path(__file__).resolve().parents[4];f=r/'work/dev/d6-gpu/a650_sqe.fw';b=f.read_bytes();w=struct.unpack('<%dI'%((len(b)-4)//4),b[4:]);jt=w[1]&65535
assert hashlib.sha256(b).hexdigest()=='b4c27420fd6a5c6b511b254cc0fad8cdd40eea38ceb3418f895a1084f4460487'
assert hashlib.sha256(b).hexdigest()=='b4c27420fd6a5c6b511b254cc0fad8cdd40eea38ceb3418f895a1084f4460487'
assert jt+128==len(w) and all(0<=v<jt for v in w[jt:jt+128])
names=['nop','add','addhi','sub','subhi','and','or','xor','not','shl','ushr','ishr','rot','mul8','min','max','cmp','movi']
def dec(pc):
 z=w[pc];op=z>>26;rep=op&1 if op<0x30 else 0;op=op>>1 if op<0x30 else op
 d=(z>>16)&31;s=(z>>21)&31;imm=z&65535
 if op<=0x11:
  text=f'{names[op]} ${d:02x}, '+(f'0x{imm:04x}<<{s}' if op==0x11 else f'${s:02x}, 0x{imm:04x}')
 elif op==0x13:
  al=z&31;dst=(z>>11)&31;s2=(z>>16)&31;s1=(z>>21)&31
  text=f'ALU.{names[al] if al<len(names) else hex(al)} ${dst:02x}, ${s1:02x}, ${s2:02x} xmov{(z>>9)&3}'
 elif op in [0x14,0x15,0x16,0x17]:text=f'{ {0x14:"store",0x15:"cwrite",0x16:"load",0x17:"cread"}[op]} ${d:02x}, [${s:02x}+0x{z&4095:03x}], flags{(z>>12)&15:x}'
 elif op in [0x30,0x31,0x32,0x33]:
  rel=imm if imm<32768 else imm-65536;text=f'BR.{op:02x} ${s:02x}, {d:#x}, ->{pc+rel:04x}'
 elif op==0x35:text=f'call {imm:04x}'
 elif op==0x34:text='ret'
 elif op==0x36:text='waitin'
 else:text=f'UNSUPPORTED_OP_{op:x}'
 return f'{pc:04x} file{4+pc*4:05x} {z:08x} '+('(rep) ' if rep else '')+text
print('FW',hashlib.sha256(b).hexdigest(),'WORDS',len(w),'JT',hex(jt),'HANDLER53',hex(w[jt+0x53]))
print('DISPATCH_TABLE');print(' '.join(f'{i:02x}:{w[jt+i]:04x}' for i in range(128)))
for a,n in [(0,110),(0x9f1,0xa0),(0x283,0x10),(0x315,0x20),(0x42e,0x10),(0x292,0x83)]:
 print('RANGE',hex(a),n)
 for pc in range(a,min(a+n,jt)):print(dec(pc))

print('BOUNDED PREFIX EXECUTION FROM ACTUAL WORDS; NOT FULL AFUC EMULATION')
assert w[jt+0x53]==0x9f6
assert w[0x9fa]==0xc7800003 and w[0x9fb]==0x98008806 and w[0x9fc]==0x4bf1000a
for count,bank in [(3,None),(4,0),(4,1),(4,2)]:
 regs=[0]*32;regs[0x1c]=count;queue=[0x12345000,0,0]+([] if bank is None else [bank])+[0x70138000]
 pc=0x9f6;pending=None;reads=[];steps=[]
 def get(n):
  if n==0:return 0
  if n==31:
   val=queue.pop(0);regs[28]-=1;reads.append(val);return val
  return regs[n]
 for _ in range(12):
  if pc==0x9fd:break
  z=w[pc];op=z>>26;op=op>>1 if op<0x30 else op;prev=pending;pending=None
  src=(z>>21)&31;dst=(z>>16)&31;imm=z&65535
  steps.append(hex(pc))
  if op in (0x30,0x31):
   take=(get(src)!=dst) if op==0x30 else (get(src)==dst)
   if take:pending=pc+(imm if imm<32768 else imm-65536)
  elif op==0x13:
   assert z&31==6;regs[(z>>11)&31]=get((z>>21)&31)|get((z>>16)&31)
  elif op==9:regs[dst]=(get(src)<<imm)&0xffffffff
  else:raise RuntimeError((pc,op))
  pc=prev if prev is not None else pc+1
 else:raise RuntimeError('step bound')
 assert len(reads)==count and queue[0]==0x70138000 and regs[17]==(0 if bank is None else bank<<10)
 print('PREFIX_RESULT',{'count':count,'consumed':len(reads),'bank_offset':hex(regs[17]),'next_sentinel':hex(queue[0]),'pc_trace':steps})
print('SOURCE_SHA256')
for p in sorted((Path(__file__).parent/'afuc-source').iterdir()):
 if p.is_file():print(p.name,hashlib.sha256(p.read_bytes()).hexdigest())



