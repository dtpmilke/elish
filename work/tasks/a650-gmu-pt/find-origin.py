from trace import a,code
import struct
for s in a.sections:
    data=s.get_data()
    if b'PAGETABLES' in data: print(hex(s.VirtualAddress+data.index(b'PAGETABLES')))
    if not s.Characteristics & 0x20000000: continue
    for off in range(0,len(data)-4,4):
        pc=s.VirtualAddress+off
        word=struct.unpack_from('<I',data,off)[0]
        if word&0xfc000000==0x94000000 and (pc+4*word-0x29b168)%0x10000000==0:print('caller',hex(pc))
        if word&0xffc00000==0xf9000000 and (word>>10)&4095==5:
            nearby=[v.op_str for v in code(a,pc-48,pc+64) if v.mnemonic.startswith('st') and '#0x20]' in v.op_str and v.op_str.split('[')[-1].split(',')[0]=='x'+str((word>>5)&31)]
            if nearby and 0x290000<pc<0x2b0000:print(hex(pc),nearby)
        if word&0x9f000000==0x90000000:
            page=((pc>>12)+(((word>>5)&0x7ffff)<<2)+((word>>29)&3))&0x1fffff
            if page!=0x342: continue
            for i in code(a,pc+4,pc+40):
                if i.op_str.endswith(f'x{word&31}, #0x668'): print('PAGETABLES',hex(pc),i.op_str)
