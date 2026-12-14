import json, subprocess, re, time, sys
LOG=r'C:\kd\out.log'
KD_TOOLS=r'C:\elish-pc\tools\kd-v3'
# kickloop19: наблюдатель D3D-теста (E1by). usage: kickloop19.py <секунд> <delay s после KICK до проверки fence>
# На КАЖДОМ KICK: R, fence-страница F, декодирование нового сегмента кольца (пакеты type7/type4, IB). Через delay: break-in, F+8 != F+0 => STALL:
# снимок регистров CP (RBBM_INT_0/STATUS, CP_HW_FAULT/INT/PROTECT_STATUS, RPTR/WPTR, CP_IB1_BASE/REM_SIZE, CP_IB2_*), чтение IB через обход таблиц страниц.
# Кольцо НЕ правится; записей в цель нет.
OUT=r'C:\elish-pc\work\tasks\gpu-ring-probe-20261111\E1by-d3d-observe.log'
DELAY=float(sys.argv[2])
boot_id = None

def tail(k=60000):
    with open(LOG, 'rb') as log_file:
        log_file.seek(max(0, log_file.seek(0, 2) - k))
        return log_file.read().decode('utf-8', 'ignore').replace('\r', '')

def request(script, arguments, accepted_codes, timeout):
    result = subprocess.run(
        ['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File',
         f'{KD_TOOLS}\\{script}', '-KdDir', 'C:/kd', *arguments],
        capture_output=True, text=True, timeout=timeout,
    )
    try:
        reply = json.loads(result.stdout)
    except json.JSONDecodeError as error:
        raise RuntimeError(f'{script} exited {result.returncode}: {result.stderr.strip()}') from error
    if result.returncode not in accepted_codes:
        raise RuntimeError(f'{script}: {reply.get("Message")} {reply.get("Errors", [])}')
    if reply.get('BootId', boot_id) != boot_id and boot_id is not None:
        raise RuntimeError(f'KD boot changed from {boot_id} to {reply["BootId"]}')
    return reply

def state():
    global boot_id
    reply = request('kd-status.ps1', ['-Json'], {0}, timeout=10)
    if boot_id is None and reply['EffectiveState'] == 'break':
        boot_id = reply['BootId']
    return reply['EffectiveState']

def kd(cmd, wait=40):
    args = ['-Command', cmd, '-TimeoutSeconds', str(wait), '-LockWaitSeconds', '5']
    if re.search(r'(^|;\s*)(ed|eq|eb|ew)\s', cmd):
        args.append('-AllowDanger')
    reply = request('kd-send.ps1', args, {0}, timeout=wait + 15)
    if not reply['Ack'] or reply['State'] != 'acknowledged':
        raise RuntimeError(f'KD command was not acknowledged: {reply["State"]}')
    if reply['Output'].endswith('...[cut]'):
        raise RuntimeError('KD command output was truncated')
    return reply['Output']

def resume():
    request('kd-send.ps1', ['-Continue', '-TimeoutSeconds', '15', '-LockWaitSeconds', '5'], {3}, timeout=30)
def dwords(s):
    d=[]
    for l in s.split('\n'):
        m=re.match(r'\s*(?:\d+:\s*kd>\s*)?[0-9a-f]{8}`[0-9a-f]{8}\s+((?:[0-9a-f]{8}\s*)+)$',l)
        if m: d+=[int(x,16) for x in m.group(1).split()]
    return d
def par(x): return (0x9669>>((x^(x>>4)^(x>>8)^(x>>12))&0xf))&1
def nop(cnt): return 0x70000000|(cnt&0x7fff)|(par(cnt)<<15)|(0x10<<16)|(par(0x10)<<23)
def t7(op,cnt): return 0x70000000|cnt|(par(cnt)<<15)|(op<<16)|(par(op)<<23)
def t4(reg,cnt): return 0x40000000|cnt|(par(cnt)<<7)|(reg<<8)|(par(reg)<<27)
def qwords(s):
    q=[]
    for l in s.split('\n'):
        m=re.match(r'\s*(?:\d+:\s*kd>\s*)?[0-9a-f]{8}`[0-9a-f]{8}\s+((?:[0-9a-f]{8}`[0-9a-f]{8}\s*)+)$',l)
        if m: q+=[int(x.replace('`',''),16) for x in m.group(1).split()]
    return q
def phys(cmd):   # !dq/!dd по физическому адресу: строки '#<pa> v v v v'
    vals=[]
    for l in kd(cmd).split('\n'):
        m=re.search(r'#([0-9a-f]+)\s+((?:[0-9a-f`]+\s*)+)$',l)
        if m: vals+=[int(x.replace('`',''),16) for x in m.group(2).split()]
    return vals
def walk(root,va):   # 3 уровня, 39-битный VA, 4К-страницы (как walk.py); None если не удалось
    i1=(va>>30)&0x1ff; i2=(va>>21)&0x1ff; i3=(va>>12)&0x1ff
    def ent(tbl,i):
        e=phys(f'!dq {(tbl+i*8)&~0xf:x} L2')
        return e[(i*8&0xf)//8] if len(e)>=2 else None
    v1=ent(root,i1)
    if v1 is None or (v1&3)!=3: return None
    v2=ent(v1&0x0000fffffffff000,i2)
    if v2 is None or (v2&3)!=3: return None
    v3=ent(v2&0x0000fffffffff000,i3)
    if v3 is None or (v3&3)!=3: return None
    return (v3&0x0000fffffffff000)|(va&0xfff)
def read_ib(root,va,ndw):   # ndw dwords по VA процесса; потолок 0x200
    out=[]; ndw=min(ndw,0x200); cur=va
    while len(out)<ndw:
        pa=walk(root,cur)
        if pa is None: P('  IB walk failed at VA',hex(cur),'after',len(out),'dw'); break
        take=min(ndw-len(out),(0x1000-(cur&0xfff))//4,0x40)
        d=phys(f'!dd {pa:x} L{take:x}')
        if len(d)!=take: P('  IB read short at VA',hex(cur),len(d),'of',take); out+=d; break
        out+=d; cur+=take*4
    return out
def decode(seg,base):   # декодер пакетов; возвращает (строки, список IB(addr,size), ttbr или None)
    lines=[]; ibs=[]; ttbr=None; i=0
    while i<len(seg):
        w=seg[i]; k=w>>28
        if k==7:
            op=(w>>16)&0x7f; cnt=w&0x3fff; pay=seg[i+1:i+1+cnt]
            lines.append(f'  {base+i:04x} T7 op={op:#04x} cnt={cnt} '+' '.join(f'{x:08x}' for x in pay[:6])+(' ...' if cnt>6 else ''))
            if op==0x3f and len(pay)>=3: ibs.append((pay[0]|(pay[1]<<32),pay[2]&0xfffff))
            if op==0x53 and len(pay)>=2: ttbr=pay[0]|(pay[1]<<32)
            i+=1+cnt
        elif k==4:
            reg=(w>>8)&0x3ffff; cnt=w&0x7f; pay=seg[i+1:i+1+cnt]
            lines.append(f'  {base+i:04x} T4 reg={reg:#06x} cnt={cnt} '+' '.join(f'{x:08x}' for x in pay[:6])+(' ...' if cnt>6 else ''))
            i+=1+cnt
        else:
            lines.append(f'  {base+i:04x} ?? {w:08x}'); i+=1
    return lines,ibs,ttbr
def fpage(H):
    q=qwords(kd(f'dq poi({H}+0x298) L6'))
    return q if len(q)==6 else None
log=open(OUT,'w',encoding='utf-8')
def P(*a):
    s=' '.join(str(x) for x in a); print(s,flush=True); log.write(s+'\n'); log.flush()
def qptr(off,H):
    o=kd(f'dq {H}+{off:#x} L1')
    m=re.findall(r'[0-9a-f]{8}`[0-9a-f]{8}\s+([0-9a-f]{8})`([0-9a-f]{8})',o)
    v=int(m[-1][0]+m[-1][1],16) if m else 0
    return v if (v>>48)==0xffff else None
REGS=[('RBBM_INT_0_STATUS',0x804),('RBBM_STATUS',0x840),('CP_HW_FAULT',0x2084),('CP_INT',0x208c),('CP_PROTECT_STATUS',0x2090),('RB_RPTR',0x2018),('RB_WPTR',0x201c),
      ('RBBM_STATUS3',0x84c),('CP_STATUS_1',0x2094),('CP_APRIV_CNTL',0x2110),('CP_IB1_BASE',0x24a0),('CP_IB1_BASE_HI',0x24a4),('CP_IB1_REM_SIZE',0x24a8),
      ('CP_IB2_BASE',0x24ac),('CP_IB2_BASE_HI',0x24b0),('CP_IB2_REM_SIZE',0x24b4),('CP_PROTECT_CNTL',0x213c),('CP_AHB_CNTL',0x2634),('RBBM_INT_0_MASK',0xe0)]
def hw_snapshot(H,tag):
    g=qptr(0x18,H); c=qptr(0x58,H); gb=qptr(0x0,H)
    if not (g and c and gb): P(f'{tag} HW: указатели ctx не распознаны, пропуск'); return
    gv=dwords(kd(f'dd {g+0x1e340:#x} L1; dd {c+0x100c:#x} L1'))
    on=len(gv)==2 and (gv[0]&0xc0)==0 and ((gv[1]>>31)&1)==1
    P(f'{tag} GX-gate: {[hex(x) for x in gv]} GX_ON={on}')
    if not on: return
    vals=dwords(kd('; '.join(f'dd {gb+off:#x} L1' for _,off in REGS)))
    if len(vals)!=len(REGS): P(f'{tag} HW чтение неполное {len(vals)}/{len(REGS)}'); return
    P(f'{tag} HW: '+' '.join(f'{n}={v:08x}' for (n,_),v in zip(REGS,vals)))
    return dict((n,v) for (n,_),v in zip(REGS,vals))
start=time.time(); nstall=0; nkick=0; lastR=None; ttbr_seen=None
while time.time()-start<float(sys.argv[1]):
    st=state()
    if st in('target_fatal','no_debuggee'): P('final state',st); break
    if st!='break': time.sleep(1); continue
    t=tail(3000)
    if '[KICK]' not in t[-700:]:
        P('other break:',t.strip().split('\n')[-1][:100]); resume(); time.sleep(2); continue
    H=re.findall(r'\[KICK\]\nx0=([0-9a-f]+)',tail(6000))[-1]; nkick+=1
    R=dwords(kd(f'r $t8 = poi({H}+0x12c8); r $t9 = poi({H}+0x12d8); dd @$t8 L4'))
    if len(R)!=4: raise RuntimeError(f'R snapshot incomplete: {R}')
    size,prev,wptr,gen=R
    F=fpage(H)
    n=(wptr-prev)%size
    P(f'KICK#{nkick} t={time.time()-start:.0f}s R=[size {size:#x} prev {prev:#x} wptr {wptr:#x} gen {gen:#x}] new={n:#x} F=' + (' '.join(f'{x:x}' for x in F) if F else 'n/a'))
    seg=[]; ibs=[]; ttbr=None
    if 0<n<=0x300 and prev+n<=size:
        seg=dwords(kd(f'dd @$t9+{prev*4:x} L{n:x}'))
        if len(seg)==n:
            lines,ibs,ttbr=decode(seg,prev)
            if n>0x30 or ibs:
                P(' ring segment decode:'); [P(l) for l in lines]
        else: P(' ring segment read short',len(seg),'of',n)
    if ttbr: ttbr_seen=ttbr
    if n>0x20:
        resume(); time.sleep(DELAY)
        request('kd-break.ps1', ['-TimeoutSeconds','40'], {0}, timeout=55)
        if state()!='break': raise RuntimeError('no normal break for snapshot; target held in KD')
        F2=fpage(H)
        stall = bool(F2) and F2[1]!=F2[0]
        P(f' +{DELAY}s F=' + (' '.join(f'{x:x}' for x in F2) if F2 else 'n/a') + f' stall={stall}')
        if stall and nstall<4:
            nstall+=1
            P(f' *** STALL#{nstall}: fence не дошёл (F+8 != F+0) ***')
            regs=hw_snapshot(H,' STALL')
            root=((ttbr or ttbr_seen or 0)&0x0000fffffffff000)
            if ibs and root:
                for k,(va,sz) in enumerate(ibs[:3]):
                    P(f' IB#{k} VA={va:#x} size={sz:#x} root={root:#x}')
                    ib=read_ib(root,va,sz)
                    if ib:
                        l2,_,_=decode(ib,0); [P('   '+x) for x in l2]
                        if regs and regs.get('CP_IB1_BASE') is not None:
                            base=regs['CP_IB1_BASE']|(regs['CP_IB1_BASE_HI']<<32)
                            rem=regs['CP_IB1_REM_SIZE']
                            if base==va: P(f'   >>> CP стоит в IB#{k}: осталось {rem:#x} из {sz:#x} dw, позиция ~ dword {sz-rem:#x}')
            else: P(' (нет IB в сегменте или TTBR неизвестен — чтение IB пропущено)')
        resume(); time.sleep(1)
    else:
        resume(); time.sleep(1)
P('done kicks=',nkick,'stalls=',nstall)
