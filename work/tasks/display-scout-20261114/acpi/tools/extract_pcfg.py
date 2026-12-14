import re,sys,hashlib
path=sys.argv[1]; out=sys.argv[2]
L=open(path,encoding='latin1').read().split('\n')
i=0;res={}
cur=None
while i<len(L):
    m=re.match(r'\s*Name \((PCF[G0-9]), Buffer \((0x[0-9A-F]+)\)',L[i])
    if m and 'ROM' not in L[i]:
        name=m.group(1); n=int(m.group(2),16)
        if name in res: name+='_dup'
        b=bytearray(); i+=2
        while not L[i].strip().startswith('})'):
            mm=re.match(r'\s*/\* [0-9A-F]{4} \*/\s+((?:0x[0-9A-F]{2},?\s*)+)',L[i])
            if mm: b+=bytes(int(x,16) for x in re.findall(r'0x([0-9A-F]{2})',mm.group(1)))
            i+=1
        res[name]=bytes(b)
    i+=1
for k,v in res.items():
    open('%s-%s.bin'%(out,k),'wb').write(v)
    print(k,len(v),hashlib.sha1(v).hexdigest()[:12], v[:80])
