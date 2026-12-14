import subprocess,re,time,sys,os
LOG=r'C:\kd\out.log'; SEND=r'C:\elish-pc\tools\kd-v3\kd-send.ps1'
BASH='C:/Program Files/Git/bin/bash.exe'
OUT=r'C:\elish-pc\work\tasks\gpu-ring-probe-20261111\E1bo-kickloop.log'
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
patched=0; wtest=0; start=time.time()
while time.time()-start<float(sys.argv[1]):
    pass_=0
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
        if (not wtest) and wptr==0x25:
            kd(f'ed @$t9+340 12345678')
            rr=kd('dd @$t9+340 L1'); wtest=1
            P('WRITE TEST (ring+0x340):','OK' if '12345678' in rr else 'PATCH FAILED (ed not applied)')
        if not patched and wptr>0x40:
            i=prev
            if (ring[i]>>16)&0x7f==0x44 and (ring[i+7]>>16)&0x7f==0x10: i=prev+8   # skip COND_EXEC + NOP hdr
            NEWSIZE=int(sys.argv[4],16) if len(sys.argv)>4 else 0x19f
            exp={0x56:0x70bf8003,0x59:0x1b9,0x3a:0x703e8003,0x40:0x70d58003,0x44:0x70d6800f}
            ok=all(len(ring)>k and ring[k]==v for k,v in exp.items())
            P('layout check',ok,[hex(ring[k]) if len(ring)>k else None for k in exp])
            if ok:
                kd('ed @$t9+164 3',wait=30)
                SIZES=[0x1b,0x1f,0xd6,0xea,0xee,0xf0,0xf4,0x104,0x111,0x115,0x139,0x153,0x174,0x178,0x193,0x19f]
                dws=[0x703d8003,0x22018,0x80,0xB0FF]
                for k,sz in enumerate(SIZES):
                    dws+=[0x70bf8003,0x411000,0,sz,0x703d8003,0x22020+8*k,0x80,0xB000+k]
                base=0x82
                cmds=[f'ed @$t9+{(base+i)*4:x} {v:x}' for i,v in enumerate(dws)]
                for j in range(0,len(cmds),8):
                    kd('; '.join(cmds[j:j+8]),wait=30)
                newwptr=base+len(dws)
                kd(f'ed @$t8+8 {newwptr:x}',wait=30)
                chk=kd('dd @$t8 L4; dd @$t9+164 L1; dd @$t9+208 L8; dd @$t9+%x L8'%((newwptr-8)*4))
                P('verify R/size/tail:',' | '.join(l.strip() for l in chk.split(chr(10)) if l.strip() and not l.startswith('[')))
                good=(f'{newwptr:08x}' in chk and '70bf8003' in chk)
                P('PATCH OK new wptr=%x'%newwptr if good else 'PATCH FAILED')
            patched=1
            send(cont=True)
            time.sleep(DELAY)
            open(r'C:\kd\break','w').write('x')
            for _ in range(40):
                time.sleep(1)
                if state()=='break' and 'Break instruction' in tail(1500): break
            s=kd(f'r $t7 = poi({H}+0x298); dq @$t7 L0x14; dd @$t8 L4; dd {H}+0x1a88 L2; dq poi({H}+0x1378) L0x12')
            P('SNAPSHOT after',DELAY,'s:\n'+s)
        send(cont=True); time.sleep(3)
    else:
        P('other break:',tail(400).strip().split('\n')[-1][:100]); send(cont=True); time.sleep(3)
P('done patched=',patched)
