import struct,pathlib
r=pathlib.Path('work/runs'); p='fwt2a-fwt2-'
def rd(n): return (r/(p+n+'.bin')).read_bytes()
def u(b,o): return struct.unpack_from('<I',b,o)[0]
q,h,g,qs,l0=[rd(n) for n in ['hfi-qdata','H','gmu-log','hfi-q118','ring-hfi-l0']]
print('SIZES',len(q),len(h),len(g),len(qs),len(l0))
for off in [0x196c,0x1970,0x15c8,0x1a30,0x1a34,0x1a38]: print('H',hex(off),hex(u(h,off)))
for n in range(3):
 b=qs[n*0x30:(n+1)*0x30]; a=struct.unpack('<12I',b); print('QUEUE',n,' '.join(f'{v:08x}' for v in a))
 if n==0:
  i=a[10]
  while i!=a[11]:
   vals=[u(q,((i+j)%0x400)*4) for j in range(4)]
   print('UNREAD',hex(i),' '.join(f'{v:08x}' for v in vals));i=(i+4)%0x400
print('Q0 significant headers')
for i in range(0,0x400,4):
 v=u(q,i*4)
 if v and (v&0xfffff) in [0x41e,0x20e,0x20a,0x321,0xa003,0x3b04,0x214]: print(hex(i),' '.join(f'{u(q,(i+j)*4):08x}' for j in range(4)))
print('Q1 nonzero ACK slots')
for i in range(0,0x400,4):
 vals=struct.unpack_from('<4I',q,0x1000+i*4)
 if vals[0]: print(hex(i),' '.join(f'{v:08x}' for v in vals))
print('Q2 nonzero words',sum(u(q,i)!=0 for i in range(0x2000,0x3000,4)))
recs=[(i//16,*struct.unpack_from('<4I',g,i)) for i in range(0,len(g),16) if any(g[i:i+16])]
print('GMU records',len(recs))
for x in sorted(recs,key=lambda x:x[2])[-100:]: print('GMU',x[0],' '.join(f'{v:08x}' for v in x[1:]))
print('L0 significant 40-byte rows')
for i in range(0,len(l0),40):
 vals=struct.unpack_from('<10I',l0,i)
 if vals[-1] in [0x497,0xafb,0xadb,0x5ab,0xc88,0xe91,0x2858,0x2882,0xbd3,0xd6d,0x2fb7]: print(hex(i),' '.join(f'{v:08x}' for v in vals))
