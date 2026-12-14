import subprocess,re,time,sys,json
LOG=r'C:\kd\out.log'; SEND=r'C:\elish-pc\tools\kd-v3\kd-send.ps1'
STATUS=r'C:\kd'
n=[0]
def tail(k=60000):
    return open(LOG,'rb').read()[-k:].decode('utf-8','ignore').replace('\r','')
def state():
    r=subprocess.run(['C:/Program Files/Git/bin/bash.exe','/c/elish-pc/tools/kd-v3/kd-cmd.sh','status'],capture_output=True,text=True).stdout
    m=re.search(r'state=(\w+)',r); return m.group(1) if m else '?'
def send(cmd=None,cont=False):
    a=['powershell','-NoProfile','-ExecutionPolicy','Bypass','-File',SEND,'-Force','-KdDir','C:/kd','-TimeoutSeconds','60']
    a+= ['-Continue'] if cont else ['-Command',cmd]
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
patched=0; start=time.time(); log=open(r'C:\elish-pc\work\tasks\gpu-ring-probe-20261111\E1bf-kickloop.log','w',encoding='utf-8')
def P(*a):
    s=' '.join(str(x) for x in a); print(s,flush=True); log.write(s+'\n'); log.flush()
seen=0
while time.time()-start<float(sys.argv[1]):
    st=state()
    if st in('target_fatal','no_debuggee'): P('final state',st); break
    if st!='break': time.sleep(2); continue
    t=tail(3000)
    if '[KICK]' in t.split('Break instruction')[-1] or t.rstrip().split('\n')[-1].startswith('fffff') and '[KICK]' in t[-600:]:
        s=kd('r $t8 = poi(@x0+0x12c8)'.replace('@x0','@x0')) if False else None
        # x0 = H from last KICK output
        m=re.findall(r'\[KICK\]\nx0=([0-9a-f]+)',tail(6000))
        H=m[-1]
        s=kd(f'r $t8 = poi({H}+0x12c8); r $t9 = poi({H}+0x12d8); dd @$t8 L4; dd @$t9 L0xe0')
        d=dwords(s); R=d[:4]; ring=d[4:]
        prev,wptr,fence=R[1],R[2],R[3]
        P('KICK H=',H,'R=',[hex(x) for x in R])
        ibidx=[i for i in range(prev,min(wptr,len(ring))) if ring[i]==0x70bf8003]
        if ibidx and not patched:
            i=ibidx[0]
            P('IB at ring idx',hex(i),'addr',hex(ring[i+2]<<32|ring[i+1]),'size',hex(ring[i+3]),'-> NOP')
            kd(f'ed @$t9+{i*4:x} 70108003')
            patched=1
        send(cont=True)
        time.sleep(3)
    else:
        P('other break:',tail(400).strip().split('\n')[-1][:100]); send(cont=True); time.sleep(3)
P('done patched=',patched)
