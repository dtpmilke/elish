import sys,os,pickle,struct
sys.path.insert(0,'.')
from qx import *
def scan():
    refs={}
    for sname in ('.text','PAGE'):
        s=[x for x in SECS if x[0]==sname][0]
        base=s[1]; size=min(s[2],s[3])
        words=struct.unpack_from('<%dI'%(size//4),B,s[4])
        n=len(words)
        for i,w in enumerate(words):
            if (w&0x9f000000)==0x90000000:
                pc=base+4*i
                rd_=w&31
                immlo=(w>>29)&3; immhi=(w>>5)&0x7ffff
                imm=((immhi<<2)|immlo)
                if imm&(1<<20): imm-=1<<21
                page=(pc&~0xfff)+(imm<<12)
                if not (0x14a000<=page<0x35a000): continue
                for j in range(1,16):
                    if i+j>=n: break
                    x=words[i+j]
                    if (x&0x7f800000)==0x11000000 and ((x>>5)&31)==rd_:
                        sh=(x>>22)&1; im=(x>>10)&0xfff
                        if sh: im<<=12
                        refs.setdefault(page+im,[]).append(pc+4*j)
                        if (x&31)!=rd_: break
                        break
                    if (x&0x3b000000)==0x39000000 and ((x>>5)&31)==rd_:
                        sz=(x>>30)&3; im=((x>>10)&0xfff)<<sz
                        refs.setdefault(page+im,[]).append(pc+4*j)
                        break
                    if (x&31)==rd_ and (x&0x1f000000) in (0x0b000000,0x0a000000,0x12000000,0x52000000,0x2a000000,0x72000000) and (x&0x3b000000)!=0x39000000: break
    return refs
if not os.path.exists('qxr.pkl'): pickle.dump(scan(),open('qxr.pkl','wb'))
QXR=pickle.load(open('qxr.pkl','rb'))
if __name__=='__main__':
    for a in sys.argv[1:]:
        t=int(a,16); print(hex(t),[hex(x) for x in QXR.get(t,[])])
