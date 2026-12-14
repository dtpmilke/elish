from regmap import *
import sys
a=int(sys.argv[1],16); b=int(sys.argv[2],16)
fs=funcs(a,b)
res=analyze(a,b)
import bisect
def fn(ad): return fs[bisect.bisect_right(fs,ad)-1]
cur=None
def classify(off):
    # off relative MDSS
    for base,name in ((0x94000,'DSI0'),(0x96000,'DSI1')):
        r=off-base
        if 0<=r<0x2000:
            if r<0x400: return '%s.CTRL+%#x'%(name,r)
            if r<0x900: return '%s.PHY+%#x'%(name,r-0x400)
            return '%s.PLL+%#x'%(name,r-0x900)
    return None
for ad,m,o,ea,wv,isload,i in res:
    f=fn(ad)
    if f!=cur:
        cur=f; print('--- func %x'%f)
    if m in('bl','blr'): print('  %x %s %s'%(ad,m,o)); continue
    if ea is None or 'BASE' not in ea[1]: continue
    c=ea[2]; syms=[s for s in ea[1] if s!='BASE']
    cl=classify(c) if True else None
    print('  %x %-4s %-26s %s%s %s %s'%(ad,m,o,'BASE'+''.join('+'+s for s in syms),'%+#x'%c if c<1<<63 else '',cl or '', ('val='+vstr(wv)) if not isload else ''))
