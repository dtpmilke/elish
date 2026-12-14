from dx import *
import pickle,os
# scan all aligned words for ADRP/ADR and ADD imm following
def scan():
    refs={}  # target -> [addr]
    text=[s for s in SECS if s[0]=='.text'][0]
    base=text[1]; size=text[2]
    words=struct.unpack_from('<%dI'%(size//4),B,text[4])
    n=len(words)
    for i,w in enumerate(words):
        pc=base+4*i
        if (w&0x9f000000)==0x90000000: # ADRP
            rd_=w&31
            immlo=(w>>29)&3; immhi=(w>>5)&0x7ffff
            imm=((immhi<<2)|immlo)
            if imm&(1<<20): imm-=1<<21
            page=(pc&~0xfff)+(imm<<12)
            # look ahead 8 insns for add/ldr/str with rn=rd_
            for j in range(1,12):
                if i+j>=n: break
                x=words[i+j]
                # ADD imm 64-bit: sf=1 op=0 S=0 100010 sh
                if (x&0x7f800000)==0x11000000 and ((x>>5)&31)==rd_:
                    sh=(x>>22)&1; im=(x>>10)&0xfff
                    if sh: im<<=12
                    refs.setdefault(page+im,[]).append(pc+4*j)
                    break
                # LDR/STR unsigned imm
                if (x&0x3b000000)==0x39000000 and ((x>>5)&31)==rd_:
                    sz=(x>>30)&3; im=((x>>10)&0xfff)<<sz
                    refs.setdefault(page+im,[]).append(pc+4*j)
                    break
                if (x&31)==rd_ and (x&0x1f000000) in (0x0b000000,0x0a000000,0x11000000,0x12000000,0x52000000,0x2a000000,0x72000000) : break
        elif (w&0x9f000000)==0x10000000: # ADR
            rd_=w&31
            immlo=(w>>29)&3; immhi=(w>>5)&0x7ffff
            imm=((immhi<<2)|immlo)
            if imm&(1<<20): imm-=1<<21
            refs.setdefault(pc+imm,[]).append(pc)
    return refs
if not os.path.exists('xr.pkl'):
    pickle.dump(scan(),open('xr.pkl','wb'))
XR=pickle.load(open('xr.pkl','rb'))
if __name__=='__main__':
    import sys
    for a in sys.argv[1:]:
        t=int(a,16)
        print(hex(t),[hex(x) for x in XR.get(t,[])])
