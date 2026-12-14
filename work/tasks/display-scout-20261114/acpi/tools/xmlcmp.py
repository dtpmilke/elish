import re,sys
def load(p,strip_nul=True):
    b=open(p,'rb').read()
    b=b.replace(b'\\"',b'"')
    b=b.rstrip(b'\x00')
    return b.decode('latin1')
def tags(t):
    d={}
    order=[]
    for m in re.finditer(r'<([A-Za-z][\w.]*)(?:\s[^>]*)?>([^<]*)</\1>|<([A-Za-z][\w.]*)\s*/>',t):
        if m.group(1):
            k=m.group(1); v=' '.join(m.group(2).split())
        else:
            k=m.group(3); v=''
        if k in d:
            n=2
            while '%s#%d'%(k,n) in d: n+=1
            k='%s#%d'%(k,n)
        d[k]=v; order.append(k)
    return d,order
srcs=sys.argv[1:]
T=[]
for s in srcs:
    name,p=s.split('=',1)
    t=load(p); d,o=tags(t); T.append((name,d,o))
allk=[]
for n,d,o in T:
    for k in o:
        if k not in allk: allk.append(k)
skip=('DSIInitSequence','DSITermSequence')
for k in allk:
    vals=[d.get(k,'<absent>') for n,d,o in T]
    short=[v if len(v)<60 else v[:25]+'..(%d)'%len(v) for v in vals]
    flag='' if len(set(vals))==1 else '  <<< DIFF'
    print('%-34s %s%s'%(k,' | '.join(short),flag))
