import sys
sys.path.insert(0,'C:/elish-pc/work/tasks/display-scout-20261114/mdp')
from pex import *
ts=[int(x,16) for x in sys.argv[1:]]
for t in ts:
    cs=callers_all(t)
    print('== %x (%s) :'%(t,sec_of(t)), ' '.join('%s@%x[f%s]'%(k,a,('%x'%f) if f else '-') for k,a,f in cs))
