import subprocess,re,time,sys,os
LOG=r'C:\kd\out.log'; SEND=r'C:\elish-pc\tools\kd-v3\kd-send.ps1'
BASH='C:/Program Files/Git/bin/bash.exe'
OUT=r'C:\elish-pc\work\tasks\gpu-ring-probe-20261111\E1bk-kickloop.log'
NOPSET=[int(x,16) for x in sys.argv[2].split(',')]   # opcodes to NOP in first user batch
DELAY=float(sys.argv[3])
n=[0]
def tail(k=60000): return open(LOG,'rb').read()[-k:].decode('utf-8','ignore').replace('\r','')
def state():
    r=subprocess.run([BASH,'/c/elish-pc/tools/kd-v3/kd-cmd.sh','status'],capture_output=True,text=True).stdout
    m=re.search(r'state=(\w+)',r); return m.group(1) if m else '?'
def send(cmd=None,cont=False):
    a=['powershell','-NoProfile','-ExecutionPolicy','Bypass','-File',SEND,'-Force','-KdDir','C:/kd','-TimeoutSeconds','60']
    a+= ['-Continue'] if cont else ['-Command',cmd]
    if (not cont) and re.search(r'(^|;\s*)(ed|eq|eb|ew)\s',cmd): a.append('-AllowDanger')
    return subprocess.run(a,capture_output=True,text=True).stdout
def kd(cmd,wait=40):
    n[0]+=1; t=f'Z{n[0]}'
    send(f'.echo [{t}]; {cmd}; .echo [{t}END]')
    end=time.time()+wait
    while time.time()<end:
        s=tail(); i=s.rfind(f'[{t}]\n'); j=s.rfind(f'[{t}END]\n')
        if i>=0 and j>i: return s[i:j]
        time.sleep(1)
    return ''
def dwords(s):
    d=[]
    for l in s.split('\n'):
        m=re.match(r'\s*[0-9a-f]{8}`[0-9a-f]{8}\s+((?:[0-9a-f]{8}\s*)+)$',l)
        if m: d+=[int(x,16) for x in m.group(1).split()]
    return d
def par(x): return (0x9669>>((x^(x>>4)^(x>>8)^(x>>12))&0xf))&1
def nop(cnt): return 0x70000000|(cnt&0x7fff)|(par(cnt)<<15)|(0x10<<16)|(par(0x10)<<23)
log=open(OUT,'w',encoding='utf-8')
def P(*a):
    s=' '.join(str(x) for x in a); print(s,flush=True); log.write(s+'\n'); log.flush()
patched=0; start=time.time()
while time.time()-start<float(sys.argv[1]):
    st=state()
    if st in('target_fatal','no_debuggee'): P('final state',st); break
    if st!='break': time.sleep(2); continue
    t=tail(3000)
    if '[KICK]' in t[-700:]:
        H=re.findall(r'\[KICK\]\nx0=([0-9a-f]+)',tail(6000))[-1]
        s=kd(f'r $t8 = poi({H}+0x12c8); r $t9 = poi({H}+0x12d8); dd @$t8 L4; dd @$t9 L0xe0')
        d=dwords(s); R=d[:4]; ring=d[4:]; prev,wptr=R[1],R[2]
        P('KICK R=',[hex(x) for x in R])
        cb=kd(f'dq poi({H}+0x1378) L4'); P('CBBUF:',' | '.join(x.strip() for x in cb.split(chr(10)) if x.strip() and not x.startswith('[')))
        ttbr=(ring[0x38]<<32|ring[0x37]) if len(ring)>0x38 else 0; P('ring ttbr@0x36=',hex(ttbr))
        if not patched and wptr>0x40:
            i=prev
            if (ring[i]>>16)&0x7f==0x44 and (ring[i+7]>>16)&0x7f==0x10: i=prev+8   # skip COND_EXEC + NOP hdr
            exp={0x3a:0x703e8003,0x40:0x70d58003,0x44:0x70d6800f,0x56:0x70bf8003,0x73:0x70d58003}
            ok=all(len(ring)>k and ring[k]==v for k,v in exp.items())
            P('layout check',ok,[hex(ring[k]) if len(ring)>k else None for k in exp])
            if ok:
                slots=[0x3a,0x40,0x44,0x48,0x4c,0x50,0x56,0x73]
                P('marker map',{hex(i):hex(0x80000060+8*j) for j,i in enumerate(slots)})
                for j,idx in enumerate(slots):
                    lo=0x60+8*j; val=0xA000+idx
                    c='; '.join(f'ed @$t9+{(idx+off)*4:x} {v:x}' for off,v in enumerate([0x703d8003,lo,0x80,val]))
                    r=kd(c,wait=30)
                    P('patch slot',hex(idx),'resp_len',len(r),'ERR' if ('error' in r.lower() or 'unable' in r.lower()) else 'ok')
                chk=kd('dd @$t9+e8 L1; dd @$t9+100 L1; dd @$t9+110 L1; dd @$t9+120 L1; dd @$t9+130 L1; dd @$t9+140 L1; dd @$t9+158 L1; dd @$t9+1cc L1')
                P('verify slots (expect 703d8003 each):',' | '.join(l.strip() for l in chk.split(chr(10)) if l.strip() and not l.startswith('[')))
            patched=1
            send(cont=True)
            time.sleep(DELAY)
            open(r'C:\kd\break','w').write('x')
            for _ in range(40):
                time.sleep(1)
                if state()=='break' and 'Break instruction' in tail(1500): break
            s=kd(f'r $t7 = poi({H}+0x298); dq @$t7 L0x14; dd @$t8 L4; dd {H}+0x1a88 L2; dq poi({H}+0x1378) L4')
            P('SNAPSHOT after',DELAY,'s:\n'+s)
        send(cont=True); time.sleep(3)
    else:
        P('other break:',tail(400).strip().split('\n')[-1][:100]); send(cont=True); time.sleep(3)
P('done patched=',patched)
