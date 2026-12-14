import sys,runpy,re
from pathlib import Path
base=Path(__file__).resolve().parent
env=runpy.run_path(str(base.parent/'gpu0-trial-20261213/end-to-end/gmu-owner/verify.py'))
a,b,c=map(env.get,('a','b','c'))
def code(pe,start,end):
    return c.disasm(pe.get_data(start,end-start),start)
def dump(pe,start,end,pattern=''):
    for i in code(pe,start,end):
        s=f'{i.address:x} {i.mnemonic} {i.op_str}'
        if re.search(pattern,s): print(s)
if __name__=='__main__':
    for arg in sys.argv[1:]:
        p,start,end,*regex=arg.split(':')
        dump({'a':a,'b':b}[p],int(start,16),int(end,16),*regex)

