from dx import *
import re
# split text into functions: a function ends with ret/br (unconditional) and next instr starts a new one. Use linear disasm with capstone skipdata.
def linear(a,b):
    out=[]
    addr=a
    while addr<b:
        ins=list(md.disasm(rd(addr,min(4,b-addr)),addr))
        if not ins:
            out.append((addr,None)); addr+=4; continue
        out.append((addr,ins[0])); addr+=4
    return out
def funcs(a,b):
    L=linear(a,b)
    starts=[a]
    for k,(ad,i) in enumerate(L):
        if i is not None and i.mnemonic in ('ret',) and k+1<len(L):
            starts.append(ad+4)
        elif i is not None and i.mnemonic=='br' and k+1<len(L) and L[k+1][1] is not None:
            starts.append(ad+4)
        elif i is not None and i.mnemonic=='b' and k+1<len(L):
            pass
    return sorted(set(starts))
if __name__=='__main__':
    import sys
    a=int(sys.argv[1],16); b=int(sys.argv[2],16)
    fs=funcs(a,b)
    print(len(fs))
    for s in fs: print(hex(s))
