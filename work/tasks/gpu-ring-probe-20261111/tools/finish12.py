import json, subprocess, re, time, sys
# Дозавершение kickloop12 на той же загрузке: цель удержана в break на пользовательском KICK, хвост кольца уже записан и проверен.
# Continue -> DELAY -> break-in -> снимок (как в конце kickloop12) + чтения только из CX-домена (GMU 0x1e340, GPUCC 0x100c) - не GX-регистры.
KD_TOOLS=r'C:\elish-pc\tools\kd-v3'
OUT=r'C:\elish-pc\work\tasks\gpu-ring-probe-20261111\E1bq-finish.log'
H=sys.argv[1]            # ctx из [KICK] x0, hex без 0x
DELAY=float(sys.argv[2]) if len(sys.argv)>2 else 1.0
boot_id=None
log=open(OUT,'w',encoding='utf-8')
def P(*a):
    s=' '.join(str(x) for x in a); print(s,flush=True); log.write(s+'\n'); log.flush()
def request(script, arguments, accepted, timeout):
    r=subprocess.run(['powershell','-NoProfile','-ExecutionPolicy','Bypass','-File',f'{KD_TOOLS}\\{script}','-KdDir','C:/kd',*arguments],capture_output=True,text=True,timeout=timeout)
    try: reply=json.loads(r.stdout)
    except json.JSONDecodeError as e: raise RuntimeError(f'{script} exited {r.returncode}: {r.stderr.strip()}') from e
    if r.returncode not in accepted: raise RuntimeError(f'{script}: {reply.get("Message")} {reply.get("Errors",[])}')
    if boot_id is not None and reply.get('BootId',boot_id)!=boot_id: raise RuntimeError('KD boot changed')
    return reply
def state():
    global boot_id
    r=request('kd-status.ps1',['-Json'],{0},10)
    if boot_id is None: boot_id=r['BootId']
    return r['EffectiveState']
def kd(cmd,wait=40):
    r=request('kd-send.ps1',['-Command',cmd,'-TimeoutSeconds',str(wait),'-LockWaitSeconds','5'],{0},wait+15)
    if not r['Ack'] or r['State']!='acknowledged': raise RuntimeError(f'not acknowledged: {r["State"]}')
    if r['Output'].endswith('...[cut]'): raise RuntimeError('output truncated')
    return r['Output']
st=state(); P('state before:',st)
if st!='break': raise RuntimeError('target is not held in break; refusing')
pre=kd(f'dd @$t8 L4; dd @$t9+164 L1')
P('pre R/size:',' | '.join(l.strip() for l in pre.split(chr(10)) if l.strip() and not l.startswith('[')))
request('kd-send.ps1',['-Continue','-TimeoutSeconds','15','-LockWaitSeconds','5'],{3},30)
time.sleep(DELAY)
request('kd-break.ps1',['-TimeoutSeconds','40'],{0},55)
if state()!='break': raise RuntimeError('no break for snapshot')
s=kd(f'r $t7 = poi({H}+0x298); dq @$t7 L0x14; dd @$t8 L4; dd {H}+0x1a88 L2; dq poi({H}+0x1378) L0x12')
P('SNAPSHOT after',DELAY,'s:\n'+s)
# CX-домен: окна GMU/GPUCC, отображённые драйвером
def qptr(off):
    o=kd(f'dq {H}+{off:#x} L1'); m=re.findall(r'[0-9a-f]{8}`[0-9a-f]{8}\s+([0-9a-f]{8})`([0-9a-f]{8})',o)
    v=int(m[-1][0]+m[-1][1],16) if m else 0
    return v if (v>>48)==0xffff else None
g=qptr(0x18); c=qptr(0x58)
if g: P('POST GMU STATUS 0x1e340 / RPMH 0x1e3b0:',' | '.join(x.strip() for x in kd(f'dd {g+0x1e340:#x} L1; dd {g+0x1e3b0:#x} L1').split(chr(10)) if x.strip() and not x.startswith('[')))
if c: P('POST GPUCC GX_GDSCR 0x100c:',' | '.join(x.strip() for x in kd(f'dd {c+0x100c:#x} L1').split(chr(10)) if x.strip() and not x.startswith('[')))
P('done; target held in break (no Continue sent after snapshot)')
