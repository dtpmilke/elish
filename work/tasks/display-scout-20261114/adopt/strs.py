import sys,re; sys.path.insert(0,'.')
from pex import *
def cstr(rva,maxn=120):
    try: d=rd(rva,maxn)
    except Exception: return None
    d=d.split(b'\0')[0]
    try: return d.decode('ascii')
    except Exception: return None
def wstr(rva,maxn=240):
    try: d=rd(rva,maxn)
    except Exception: return None
    out=[]
    for i in range(0,len(d)-1,2):
        c=d[i]|(d[i+1]<<8)
        if c==0: break
        if c<0x20 or c>0x7e: return None
        out.append(chr(c))
    return ''.join(out) if out else None
