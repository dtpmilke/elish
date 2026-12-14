from audit import *
for pc,at,t in refs(p,b,[0x233ea0,0x233e28,0x233db0]):
    print("found",hex(pc),hex(at),hex(t))
    if t==0x233ea0: window(pc-100,pc+172)
