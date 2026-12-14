from trace import a,b,c,sys
import struct,re
from bisect import bisect_right
def functions(pe):
    d=pe.OPTIONAL_HEADER.DATA_DIRECTORY[3]
    return sorted(pc for pc,k in struct.iter_unpack('<II',pe.get_data(d.VirtualAddress,d.Size)) if pc)
def scan(pe,pattern):
    starts=functions(pe)
    c.skipdata=True
    for s in pe.sections:
        if not s.Characteristics&0x20000000:continue
        for pc,_,op,arg in c.disasm_lite(s.get_data(),s.VirtualAddress):
            if pattern.search(op+' '+arg):
                print('%x %x'%(starts[bisect_right(starts,pc)-1],pc),op,arg)
if __name__=='__main__':
    scan(a if sys.argv[1]=='a' else b,re.compile(sys.argv[2]))

