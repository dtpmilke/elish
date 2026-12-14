import sys
sys.dont_write_bytecode=True
sys.path.insert(0,'C:/elish-pc/work/tasks/display-scout-20261114/mdp')
from pex import *
for t in sys.argv[1:]:
    t=int(t,16)
    print('== callers of %x'%t)
    for k,a,f in callers_all(t):
        print('  %s %x in f_%s (%s)'%(k,a,hex(f) if f else None, sec_of(f) if f else ''))
