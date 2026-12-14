
# --- snap: ОДНОРАЗОВЫЙ снимок. usage: snap.py <delay s до break-in> [tag]. Предусловие: цель running, точек останова нет, H = последний x0 из [KICK] в out.log (этой загрузки).
tag=sys.argv[2] if len(sys.argv)>2 else 'SNAP'
time.sleep(float(sys.argv[1]))
Hs=re.findall(r'\[KICKL?\]\r?\nx0=([0-9a-f]+)',open(LOG,'rb').read().decode('utf-8','ignore'))
if not Hs: raise SystemExit('no [KICK]/[KICKL] x0 in out.log - H unknown')
H=Hs[-1]; P(f'{tag}: H={H} (последний [KICK]/[KICKL] x0 в out.log)')
request('kd-break.ps1', ['-TimeoutSeconds','40'], {0}, timeout=55)
if state()!='break': raise RuntimeError('no break')
try:
    R=dwords(kd(f'r $t8 = poi({H}+0x12c8); r $t9 = poi({H}+0x12d8); dd @$t8 L4'))
    size,prev,wptr,gen=R
    F=fpage(H)
    P(f'{tag}: R=[size {size:#x} prev {prev:#x} wptr {wptr:#x} gen {gen:#x}] F=' + (' '.join(f'{x:x}' for x in F) if F else 'n/a'))
    if F: P(f'{tag}: fence F+0={F[0]:x} F+8={F[1]:x} F+0x18(RPTR shadow)={F[3]:x} stall={F[1]!=F[0]}')
    n=(wptr-prev)%size
    seg=[]; ibs=[]; ttbr=None
    if 0<n<=0x300 and prev+n<=size:
        seg=dwords(kd(f'dd @$t9+{prev*4:x} L{n:x}'))
        if len(seg)==n:
            lines,ibs,ttbr=decode(seg,prev); P(f'{tag}: последний батч кольца [{prev:#x}..{wptr:#x}):'); [P(l) for l in lines]
        else: P('segment short',len(seg),n)
    regs=None   # MMIO GPU/GMU НЕ читаем: вне KICK-контекста это вешает SoC (E1ca). Только RAM: fence-страница, кольцо, IB.
    # дополнительно — предыдущий кусок кольца для контекста (RAM)
    if prev>=0x80 and seg:
        ctx=dwords(kd(f'dd @$t9+{(prev-0x60)*4:x} L60'))
        if len(ctx)==0x60:
            cl,_,_=decode(ctx,prev-0x60); P(f'{tag}: предыдущие 0x60 dw кольца [{prev-0x60:#x}..{prev:#x}) (разбор может начаться с середины пакета):'); [P(l) for l in cl]
    root=((ttbr or 0)&0x0000fffffffff000)
    if ibs and root:
        for k,(va,sz) in enumerate(ibs[:4]):
            P(f'{tag}: IB#{k} VA={va:#x} size={sz:#x} root={root:#x}')
            ib=read_ib(root,va,sz)
            if ib:
                l2,_,_=decode(ib,0); [P('   '+x) for x in l2]
                if regs and regs.get('CP_IB1_BASE') is not None:
                    base=regs['CP_IB1_BASE']|(regs['CP_IB1_BASE_HI']<<32); rem=regs['CP_IB1_REM_SIZE']
                    if base==va: P(f'   >>> CP стоит в IB#{k}: осталось {rem:#x} из {sz:#x} dw, позиция ~ dword {sz-rem:#x}')
finally:
    resume()
P('snap done')
