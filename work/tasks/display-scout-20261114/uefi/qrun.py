import sys; sys.path.insert(0,'.')
import regmap_q as R
a=int(sys.argv[1],16); b=int(sys.argv[2],16)
res=R.analyze(a,b)
def classify(c):
    for base,name in ((0x94000,'D0'),(0x96000,'D1')):
        r=c-base
        if 0<=r<0x2000:
            if r<0x400: return '%s.CTRL+%#x'%(name,r)
            if r<0x900: return '%s.PHY+%#x'%(name,r-0x400)
            return '%s.PLLrel94900=+%#x'%(name,r-0x900)
    return ''
for ad,m,o,ea,wv,isl,i in res:
    if m in('bl','blr'): print('  %x %s %s'%(ad,m,o)); continue
    if ea is None or 'BASE' not in ea[1]: continue
    c=ea[2]; syms=[s for s in ea[1] if s!='BASE']
    print('  %x %-4s %-26s BASE%s %#x %s %s'%(ad,m,o,''.join('+'+s for s in syms),c,classify(c),('val='+R.vstr(wv)) if not isl else ''))
