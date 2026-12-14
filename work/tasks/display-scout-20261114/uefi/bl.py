from dx import *
import pickle,os
def build():
    calls={}
    for o in range(0x1000,0x3e000,4):
        w=struct.unpack_from('<I',B,o)[0]
        if (w&0xfc000000)==0x94000000:
            imm=w&0x3ffffff
            if imm&(1<<25): imm-=1<<26
            calls.setdefault(o+imm*4,[]).append(o)
        elif (w&0xfc000000)==0x14000000:
            imm=w&0x3ffffff
            if imm&(1<<25): imm-=1<<26
            calls.setdefault(o+imm*4,[]).append(-o)  # negative = tail branch b
    return calls
if not os.path.exists('bl.pkl'): pickle.dump(build(),open('bl.pkl','wb'))
CALLS=pickle.load(open('bl.pkl','rb'))
if __name__=='__main__':
    import sys
    for a in sys.argv[1:]:
        t=int(a,16); print(hex(t),[('b' if x<0 else '')+hex(abs(x)) for x in CALLS.get(t,[])])
