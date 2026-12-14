from audit import *
for start,end in [(0x518b0,0x51940),(0x21bbf0,0x21bca0),(0x51720,0x517b8)]:
    window(start,end)
for name in ["QCDX","qcsmmu"]:
    pe,buf,digest=load(name)
    ts=[buf.index(b[x:x+16]) for x in [0x178da0,0x1788c0,0x16e0d0,0x178d90] if b[x:x+16] in buf]
    print(name,[(hex(x),hex(y),hex(t)) for x,y,t in refs(pe,buf,ts)])
