import re, sys, random, bisect
from collections import Counter
SRC='C:/elish-pc/work/tasks/gpu-invalidparam-20261111/trace/full.disasm.txt'
OUT='C:/elish-pc/work/tasks/gpu-ring-probe-20261111/logid-map/'
LR=re.compile(r'^([0-9a-f]{9}): ([0-9a-f]{8})\s*\t?(.*)$')
addrs=[];hexw={};txt={}
for line in open(SRC,encoding='utf-8',errors='replace'):
    m=LR.match(line.rstrip('\n'))
    if not m: continue
    a=int(m.group(1),16); addrs.append(a); hexw[a]=int(m.group(2),16); txt[a]=m.group(3).strip()
idx={a:i for i,a in enumerate(addrs)}
WR={0x140010920:'10920',0x140010960:'10960',0x1400109a0:'109a0'}
NOWRITE=('str','stp','cmp','cmn','tst','b','cbz','cbnz','tbz','tbnz','ret','blr','bl','nop','udf','ccmp','ccmn','br','stur','strb','strh','sturb','stlr','stxr','dmb','dsb','isb','msr','svc','brk')
PROLOG=re.compile(r'^(stp\s+x\d+, x\d+, \[sp, #-0x[0-9a-f]+\]!|str\s+x\d+, \[sp, #-0x[0-9a-f]+\]!|sub\s+sp, sp, #)')
def mn(a):
    return txt[a].split()[0] if txt[a] else ''
def ops(a):
    p=txt[a].split(None,1)
    return p[1].split('//')[0].strip() if len(p)>1 else ''
def dest(a):
    m=mn(a)
    if m in NOWRITE or m.startswith('b.') or not m: return None
    return ops(a).split(',')[0].strip()
def writes(a,r):
    d=dest(a)
    if d in ('w'+r,'x'+r): return True
    if mn(a) in ('ldp','ldpsw'):
        o=[x.strip() for x in ops(a).split(',')[:2]]
        return ('w'+r in o) or ('x'+r in o)
    return False
def imm(s):
    m=re.search(r'#(-?0x[0-9a-f]+|-?\d+)',s)
    return int(m.group(1),0) if m else None
def litaddr(a):
    m=re.match(r'ldr\s+[wx]\d+, (0x[0-9a-f]+)',txt[a])
    return int(m.group(1),16) if m else None
def prevs(a,n):
    return [addrs[idx[a]-k] for k in range(1,n+1) if idx[a]-k>=0]
def find_end(start):
    j=idx[start]+1
    while j<len(addrs):
        a=addrs[j]
        if mn(a)=='ret':
            if j+1>=len(addrs): return a
            n=addrs[j+1]
            if txt[n].startswith('udf') or PROLOG.match(txt[n]) or hexw[n]==0 or mn(n)=='nop' or '<unknown>' in txt[n]:
                return a
        j+=1
    return addrs[-1]
def find_start(target):
    i=idx[target]
    while i>0:
        a=addrs[i]; p=addrs[i-1]
        if PROLOG.match(txt[a]) and (mn(p)=='ret' or txt[p].startswith('udf') or hexw[p]==0 or mn(p) in ('b','nop') or '<unknown>' in txt[p]): return a
        i-=1
    return addrs[0]
def shift(o):
    sh=re.search(r'lsl #(\d+)',o)
    return int(sh.group(1)) if sh else 0
def w0val(site):
    movk={}
    for a in prevs(site,12):
        if mn(a) in ('bl','blr'): return '?'
        if writes(a,'0'):
            m=mn(a); o=ops(a)
            if m=='mov' and o.startswith(('w0','x0')) and '#' in o: return '%x'%(imm(o)&0xffffffff)
            if m=='movz' and o.startswith('w0'):
                v=imm(o)<<shift(o)
                for s,k in movk.items(): v|=k<<s
                return '%x'%v
            if m=='movk' and o.startswith('w0'):
                movk[shift(o)]=imm(o); continue
            if m=='movn' and o.startswith('w0'):
                return '%x'%((~(imm(o)<<shift(o)))&0xffffffff)
            if m=='ldr' and litaddr(a) in hexw: return '%x(lit)'%hexw[litaddr(a)]
            return '?'
    return '?'
def w1src(site):
    for a in prevs(site,12):
        if mn(a) in ('bl','blr'): return '(after call) ?'
        if writes(a,'1'): return '%x: %s'%(a,txt[a].split('//')[0].strip().replace(chr(9),' '))
    return '?'
def status(site,reg='19'):
    if reg=='0':
        w1=w1src(site)
        a1=int(w1.split(':')[0],16)
        for b in prevs(a1,16):
            if mn(b)=='bl': return ('callee',txt[b].split()[1],'w1=w0 after bl@%x'%b)
            if mn(b)=='blr': return ('callee','blr','w1=w0 after blr@%x'%b)
        return ('callee','?','w1=w0 no bl in 16')
    p=prevs(site,16)
    for a in p:
        if writes(a,reg):
            m=mn(a); o=ops(a)
            if m=='mov' and o=='w'+reg+', w0':
                for b in prevs(a,16):
                    if mn(b)=='bl': return ('callee',txt[b].split()[1],'bl@%x'%b)
                    if mn(b)=='blr': return ('callee','blr','blr@%x'%b)
                return ('callee','?','mov w19,w0@%x'%a)
            la=litaddr(a)
            if m=='ldr' and la is not None:
                v=hexw.get(la)
                return ('lit','%x'%la,'0x%08x'%v if v is not None else '?')
            if m=='mov' and '#' in o: return ('imm','',hex(imm(o)&0xffffffff))
            if m in ('movz','movk','movn'):
                v=0
                for b in [a]+prevs(a,3):
                    if writes(b,reg) and mn(b) in ('movz','movk','movn'):
                        s=shift(ops(b))
                        if mn(b)=='movn':
                            v|=(~(imm(ops(b))<<s))&0xffffffff
                        else:
                            v|=imm(ops(b))<<s
                        if mn(b)!='movk': break
                return ('imm','',hex(v))
            return ('other','','%x: %s'%(a,txt[a]))
    return ('none','','')
def nextb(site):
    i=idx[site]
    for k in range(1,5):
        if i+k>=len(addrs): break
        a=addrs[i+k]
        if re.match(r'b\s+0x',txt[a]): return '%x'%int(txt[a].split()[1],16)
    return ''
def statreg(site):
    m=re.search(r'mov.[wx]1, [wx]([0-9]+)$',w1src(site))
    return m.group(1) if m else '19'
rr=[('DDI',0x1402934b0,0x140294858),('CP',0x1402b4040,0x1402b4618),('HWINIT',0x1402b4be0,find_end(0x1402b4be0)),
    ('IDLE',0x14001d0b0,0x14001d1b8),('ZAP',0x1402b9068,find_end(0x1402b9068))]
for n,t in (('CALLER_6120',0x1402b6120),('CALLER_6ab0',0x1402b6ab0)):
    assert '0x1402b4be0' in txt[t]
    s=find_start(t); rr.append((n,s,find_end(s)))
rows=[]
for n,s,e in rr:
    for a in addrs[bisect.bisect_left(addrs,s):bisect.bisect_right(addrs,e)]:
        if mn(a)=='bl':
            t=int(txt[a].split()[1],16)
            if t in WR:
                rows.append(dict(func=n,site=a,ret=a+4,w=WR[t],id=w0val(a),w1=w1src(a),st=status(a,statreg(a)),reg=statreg(a),nb=nextb(a)))
rows.sort(key=lambda r:r['site'])
def rv(a): return '%x'%(a-0x140000000)
with open(OUT+'logid-map.tsv','w') as f:
    f.write('func\tsite_rva\tret_rva\twrapper\tlog_id\tw1_src\tstatus_kind\tstatus_ctx\tstatus_value\tnext_branch	status_reg\n')
    for r in rows:
        f.write('\t'.join([r['func'],rv(r['site']),rv(r['ret']),r['w'],r['id'],r['w1'],r['st'][0],r['st'][1],r['st'][2],r['nb'],'w'+r['reg']])+'\n')
cnt=Counter(r['func'] for r in rows)
def ctx(a,b,fw):
    i=idx[a]
    return '\n'.join('%x: %s'%(addrs[k],txt[addrs[k]]) for k in range(i-b,i+fw+1))
random.seed(1)
with open(OUT+'samples.txt','w') as f:
    for r in random.sample(rows,5):
        f.write('=== site %x func %s id=%s st=%s\n%s\n\n'%(r['site'],r['func'],r['id'],r['st'],ctx(r['site'],8,2)))
with open(OUT+'summary.txt','w') as f:
    f.write('ranges: '+repr([(n,hex(s),hex(e)) for n,s,e in rr])+'\n')
    f.write('counts: '+repr(dict(cnt))+'\n')
    f.write('unknown id:\n'+'\n'.join('%s %s %s'%(r['func'],rv(r['site']),r['id']) for r in rows if r['id']=='?')+'\n')
    f.write('status other/none:\n'+'\n'.join('%s %s %s'%(r['func'],rv(r['site']),r['st']) for r in rows if r['st'][0] in ('other','none'))+'\n')
    f.write('DDI const C000000D/C0000001:\n'+'\n'.join('%x id=%s %s'%(r['site'],r['id'],r['st']) for r in rows if r['func']=='DDI' and r['st'][0] in ('lit','imm') and r['st'][2].lower() in ('0xc000000d','0xc0000001'))+'\n')
    f.write('callee-status sites:\n'+'\n'.join('%s %x id=%s %s'%(r['func'],r['site'],r['id'],r['st']) for r in rows if r['st'][0]=='callee')+'\n')
    cs={}
    for r in rows:
        if r['st'][0]=='callee': cs.setdefault(r['func'],Counter())[r['st'][1]]+=1
    for k,v in cs.items(): f.write('callees '+k+' '+repr(dict(v))+'\n')
print(open(OUT+'summary.txt').read()[:7000])
