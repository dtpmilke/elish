import json, subprocess, re, time, sys
LOG=r'C:\kd\out.log'
KD_TOOLS=r'C:\elish-pc\tools\kd-v3'
OUT=r'C:\elish-pc\work\tasks\gpu-ring-probe-20261111\E1bt-kickloop.log'
NOPSET=[int(x,16) for x in sys.argv[2].split(',')]   # opcodes to NOP in first user batch
DELAY=float(sys.argv[3])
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
log=open(OUT,'w',encoding='utf-8')
def P(*a):
    s=' '.join(str(x) for x in a); print(s,flush=True); log.write(s+'\n'); log.flush()
patched=0; wtest=0; ctxseen=set(); start=time.time()
while time.time()-start<float(sys.argv[1]):
    pass_=0
    st=state()
    if st in('target_fatal','no_debuggee'): P('final state',st); break
    if st!='break': time.sleep(2); continue
    t=tail(3000)
    if '[KICK]' in t[-700:]:
        H=re.findall(r'\[KICK\]\nx0=([0-9a-f]+)',tail(6000))[-1]
        s=kd(f'r $t8 = poi({H}+0x12c8); r $t9 = poi({H}+0x12d8); dd @$t8 L4; dd @$t9 L0xe0')
        d=dwords(s)
        if len(d) != 4 + 0xe0:
            raise RuntimeError(f'Incomplete ring snapshot: {len(d)} DWORDs')
        R=d[:4]; ring=d[4:]; prev,wptr=R[1],R[2]
        P('KICK R=',[hex(x) for x in R])
        if wptr not in ctxseen and len(ctxseen)<3:   # чтения (не правки) на каждом из первых KICK, с меткой wptr: 0x25 = init, >0x40 = первый пользовательский батч
            ctxseen.add(wptr)
            lab='wptr=%x'%wptr
            fl=kd(f'dd {H}+0x1078 L1; dq {H}+0x1080 L1; dd {H}+0x1138 L1; dd {H}+0x1164 L1; dd {H}+0x15c8 L1')
            P(f'[{lab}] CTX 1078,1080(q),1138,1164,15c8:',' | '.join(x.strip() for x in fl.split(chr(10)) if x.strip() and not x.startswith('[')))
            def qptr(off):   # qword-указатель из ctx; None если не похож на kernel VA
                o=kd(f'dq {H}+{off:#x} L1')
                m=re.findall(r'[0-9a-f]{8}`[0-9a-f]{8}\s+([0-9a-f]{8})`([0-9a-f]{8})',o)
                v=int(m[-1][0]+m[-1][1],16) if m else 0
                return v if (v>>48)==0xffff else None
            def rd(lab2,base,items):   # только чтения через окна, уже отображённые драйвером (VA), НЕ !dd по физическому адресу
                values = dwords(kd('; '.join(f'dd {base+offset:#x} L1' for _, offset in items)))
                if len(values) != len(items):
                    raise RuntimeError(f'Incomplete {lab2} snapshot')
                for (name, _), value in zip(items, values):
                    P(f'[{lab}] {lab2} {name}: {value:08x}')
            g=qptr(0x18)   # GMU-окно
            if g: rd('GMU',g,(('STATUS 0x1e340 (bit2 SPTPRAC off, bit3 ack, bit4 SP clk off, bit6/7 GX pwr/clk off)',0x1e340),('RPMH_PWR 0x1e3b0',0x1e3b0),('SP_CLKCTL 0xa200 (bit0)',0xa200)))
            else: P(f'[{lab}] [ctx+0x18] не похож на kernel VA, GMU не читаем')
            c=qptr(0x58)   # GPUCC-окно
            if c: rd('GPUCC',c,(('GX_GDSCR 0x100c',0x100c),('CX_GDSCR 0x106c',0x106c),('CX_GMU_CBCR 0x1098',0x1098)))
            else: P(f'[{lab}] [ctx+0x58] не похож на kernel VA, GPUCC не читаем')
            # CP_PROTECT (GX-регистры!) читаем ТОЛЬКО при включённом GX: GMU 0x1e340 bit6/7 == 0 и GPUCC GX_GDSCR bit31 == 1
            gate=False
            if g and c:
                gv=dwords(kd(f'dd {g+0x1e340:#x} L1; dd {c+0x100c:#x} L1'))
                gate=len(gv)==2 and (gv[0]&0xc0)==0 and ((gv[1]>>31)&1)==1
                P(f'[{lab}] GX-gate: GMU STATUS={gv[0]:08x} GX_GDSCR={gv[1]:08x} -> GX_ON={gate}' if len(gv)==2 else f'[{lab}] GX-gate: не прочитано')
            if gate:
                gb=qptr(0x0)
                if gb:
                    tv=dwords(kd(f'dd {gb+0x213c:#x} L1; dd {gb+0x2140:#x} L30'))
                    if len(tv)==49:
                        P(f'[{lab}] CP_PROTECT_CNTL={tv[0]:#x}; REG +0..+47:',' '.join(f'{x:08x}' for x in tv[1:]))
                        P(f'[{lab}] слоты +32,+33,+47 =',f'{tv[33]:08x} {tv[34]:08x} {tv[48]:08x}','(ожидалось при init: bffcec00 7ffcfc00 90011c00)')
                    else: P(f'[{lab}] таблица CP_PROTECT прочитана неполно: {len(tv)} dw')
            else: P(f'[{lab}] GX выключен/неизвестен - GX-регистры НЕ читаем')
        cb=kd(f'dq poi({H}+0x1378) L4'); P('CBBUF:',' | '.join(x.strip() for x in cb.split(chr(10)) if x.strip() and not x.startswith('[')))
        ttbr=(ring[0x38]<<32|ring[0x37]) if len(ring)>0x38 else 0; P('ring ttbr@0x36=',hex(ttbr))
        if (not wtest) and wptr==0x25:
            kd(f'ed @$t9+340 12345678')
            rr=kd('dd @$t9+340 L1'); wtest=1
            P('WRITE TEST (ring+0x340):','OK' if '12345678' in rr else 'PATCH FAILED (ed not applied)')
            if dwords(rr) != [0x12345678]:
                raise RuntimeError('Ring write test failed; target held in KD')
        if not patched and wptr>0x40:
            i=prev
            if (ring[i]>>16)&0x7f==0x44 and (ring[i+7]>>16)&0x7f==0x10: i=prev+8   # skip COND_EXEC + NOP hdr
            NEWSIZE=int(sys.argv[4],16) if len(sys.argv)>4 else 0x19f
            exp={0x56:0x70bf8003,0x59:0x1b9,0x3a:0x703e8003,0x40:0x70d58003,0x44:0x70d6800f}
            ok=all(len(ring)>k and ring[k]==v for k,v in exp.items())
            P('layout check',ok,[hex(ring[k]) if len(ring)>k else None for k in exp])
            if ok:
                kd('ed @$t9+164 3',wait=30)
                MW=lambda a,v:[0x703d8003,a,0x80,v]
                WFI=[t7(0x26,0)]
                SPM=lambda on:[t7(0x5f,1),on]     # CP_SET_PROTECTED_MODE (0x5f)
                KG=[335282176, 1312001, 198182155, 2147484942, 2147484944, 2147484980, 2181564416, 2149583008, 2156923051, 49285328, 2167671040, 2311588237, 2147749376, 2150632963, 2198617088, 2147237060, 2268890672, 2147520000, 2147520008, 2155646544, 2315030144, 2272040484, 2151980640, 2250022520, 2268898864, 2147528194, 2361175632, 2147530244, 2149365256, 2147794434, 3749494304, 2952589312, 2147286016]      # kgsl A650 (a620_protected_regs) слоты +0..+32
                QC=[335282176, 1312001, 198182155, 2147484942, 2147484944, 2147484980, 2181564416, 2149583008, 2156923051, 49285328, 2167671040, 2311588237, 2147749376, 2150632963, 2198617088, 2147237060, 2268890672, 2147520000, 2147520008, 2155646544, 2315030144, 2272040484, 2151980640, 2250022520, 2268898864, 2147528194, 2226957904, 2147530244, 2149103112, 2147794434, 2239544864, 2549927936, 3221023744, 2147286016]          # qcdx A690 (живой дамп E1br) слоты +0..+33
                probe=lambda mk,v:SPM(1)+WFI+[t4(0x8e04,1),0x100000]+MW(mk,v)   # запись 0x8e04 В защищённом режиме
                dws=MW(0x22018,0xB0FF)                                                           # M0
                # S0: все 48 слотов = 0, последний диапазон (+47) как у kgsl 0x80011c00
                dws+=WFI+SPM(0)+[t4(0x850,48)]+[0]*48+[t4(0x87f,1),0x80011c00]+probe(0x22020,0xB101)
                # S1: таблица kgsl A650 (+0..+32, +47)
                dws+=SPM(0)+[t4(0x850,33)]+KG+probe(0x22028,0xB102)
                # S2: таблица qcdx A690 как была (+0..+33, +47 = 0x90011c00) — ожидаем повтор зависания E1br
                dws+=SPM(0)+[t4(0x850,34)]+QC+[t4(0x87f,1),0x90011c00]+probe(0x22030,0xB103)
                base=0x82
                cmds=[f'ed @$t9+{(base+j)*4:x} '+' '.join(f'{v:x}' for v in dws[j:j+12]) for j in range(0,len(dws),12)]
                for j in range(0,len(cmds),4):
                    kd('; '.join(cmds[j:j+4]),wait=40)
                newwptr=base+len(dws)
                kd(f'ed @$t8+8 {newwptr:x}',wait=30)
                chk=kd('dd @$t8 L4; dd @$t9+164 L1')
                P('verify R/size:',' | '.join(l.strip() for l in chk.split(chr(10)) if l.strip() and not l.startswith('[')))
                back=[]
                for j in range(0,len(dws),16):
                    cnt=min(16,len(dws)-j)
                    back+=dwords(kd(f'dd @$t9+{(base+j)*4:x} L{cnt:x}'))   # счётчик L в kd — HEX
                P('tail written :',' '.join(f'{x:08x}' for x in dws))
                P('tail readback:',' '.join(f'{x:08x}' for x in back))
                good = back == dws and dwords(chk) == [R[0], prev, newwptr, R[3], 3]
                P('PATCH OK new wptr=%x'%newwptr if good else 'PATCH FAILED')
                if not good:
                    raise RuntimeError('Patch readback failed; target held in KD')
            else:
                raise RuntimeError('Unexpected first user ring layout; target held in KD')
            patched=1
            resume()
            time.sleep(DELAY)
            request('kd-break.ps1', ['-TimeoutSeconds', '40'], {0}, timeout=55)
            if state() != 'break':
                raise RuntimeError('Target did not stop in a normal break for the snapshot')
            s=kd(f'r $t7 = poi({H}+0x298); dq @$t7 L0x14; dd @$t8 L4; dd {H}+0x1a88 L2; dq poi({H}+0x1378) L0x12')
            P('SNAPSHOT after',DELAY,'s:\n'+s)
            try:
                g2=qptr(0x18); c2=qptr(0x58); gb2=qptr(0x0)
                if g2 and c2 and gb2:
                    gv=dwords(kd(f'dd {g2+0x1e340:#x} L1; dd {c2+0x100c:#x} L1'))
                    on=len(gv)==2 and (gv[0]&0xc0)==0 and ((gv[1]>>31)&1)==1
                    P(f'POST GX-gate: {gv} GX_ON={on}')
                    if on:
                        r1=dwords(kd(f'dd {gb2+0x804:#x} L1; dd {gb2+0x840:#x} L1; dd {gb2+0x2084:#x} L1; dd {gb2+0x208c:#x} L1; dd {gb2+0x2090:#x} L1; dd {gb2+0x2018:#x} L2; dd {gb2+0x84c:#x} L1; dd {gb2+0x2094:#x} L1; dd {gb2+0x2110:#x} L1'))
                        P('POST RBBM_INT0,RBBM_STATUS,CP_HW_FAULT,CP_INT,CP_PROTECT_STATUS,RB_RPTR,RB_WPTR,RBBM_STATUS3,CP_STATUS_1,CP_APRIV_CNTL:',' '.join(f'{x:08x}' for x in r1))
                        tv=dwords(kd(f'dd {gb2+0x213c:#x} L1; dd {gb2+0x2140:#x} L30'))
                        if len(tv)==49: P('POST CP_PROTECT_CNTL=%#x; REG +0..+47:'%tv[0],' '.join(f'{x:08x}' for x in tv[1:]))
            except Exception as e: P('POST чтения не выполнены:',repr(e))
        resume(); time.sleep(3)
    else:
        P('other break:',tail(400).strip().split('\n')[-1][:100]); resume(); time.sleep(3)
P('done patched=',patched)
