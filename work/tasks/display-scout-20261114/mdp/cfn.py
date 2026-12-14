import sys,pickle
C='C:/elish-pc/data/xe/elish-gpu/work/qcdxkm8250.c'
L=open(C,encoding='utf-8',errors='replace').read().split('\n')
idx=pickle.load(open('C:/elish-pc/work/tasks/display-scout-20261114/mdp/cidx.pkl','rb'))
keys=sorted(idx)
def get(r):
    if r not in idx: return None
    ln,sz,name=idx[r]
    # up to next marker
    i=keys.index(r); 
    end=idx[keys[i+1]][0]-1 if i+1<len(keys) else len(L)
    # but functions in file may not be sorted by rva; find next marker line
    s=ln-1
    e=s+1
    while e<len(L) and not L[e].startswith('//==== FUNC'): e+=1
    return '\n'.join(L[s:e])
if __name__=='__main__':
    for a in sys.argv[1:]:
        r=int(a,16)
        t=get(r)
        print(t if t else 'no C for %x'%r)
