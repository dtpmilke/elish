import sys,pickle
C='C:/elish-pc/data/xe/elish-gpu/work/qcdxkm8250.c'
L=open(C,encoding='utf-8',errors='replace').read().split('\n')
idx=pickle.load(open('C:/elish-pc/work/tasks/display-scout-20261114/mdp/cidx.pkl','rb'))
def get(r):
    if r not in idx: return None
    ln,sz,name=idx[r]
    s=ln-1;e=s+1
    while e<len(L) and not L[e].startswith('//==== FUNC'): e+=1
    return '\n'.join(L[s:e])
for a in sys.argv[1:]:
    t=get(int(a,16)); print(t if t else 'no C for '+a)
