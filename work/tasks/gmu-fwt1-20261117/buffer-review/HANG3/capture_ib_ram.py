"""Versioned bounded first-SMMU RAM broker. HANG uses accepted HANG2 unchanged.
No continue/reset/breakpoint/register writes. See README.md for source epoch contract.
"""
from pathlib import Path
import argparse,hashlib,json,re,struct,subprocess,time,sys

HERE=Path(__file__).resolve().parent
REPO=HERE.parents[4]
class Abort(Exception): pass
class Hold(Exception): pass
def integer(v): return int(v,0) if isinstance(v,str) else int(v)
def sha(b): return hashlib.sha256(b).hexdigest()
def hx(s): return int(s.replace('`',''),16)
def strip_prompt(s): return re.sub(r'^\s*(?:(?:\d+:\s*)?kd>\s*)*','',s)
def dump_json(p,v): p.write_text(json.dumps(v,indent=2)+'\n',encoding='utf-8')
def validate_epoch(epoch):
    if not isinstance(epoch,dict) or not isinstance(epoch.get('BootId'),int) or epoch['BootId']<1: raise Abort('invalid source epoch BootId')
    if epoch.get('StopKind')!='SMMU':raise Abort('HANG3 broker supports StopKind=SMMU only')
    for key in ['StopPC','ModuleBase','HAddress','ContextAddress']:
        if not isinstance(epoch.get(key),str) or not re.fullmatch(r'0x[0-9a-fA-F]{1,16}',epoch[key]):raise Abort('invalid epoch '+key)
    for key in ['H','gpuring','mmu-readback','memstore','faultinfo']:
        if not re.fullmatch(r'[0-9a-f]{64}',epoch.get('sha256',{}).get(key,'')):raise Abort('invalid source hash schema')

def parse_json(text):
    # PowerShell may prefix WARNING lines; arbitrary prefixes/suffixes are rejected.
    lines=text.lstrip('\ufeff').splitlines()
    while lines and (not lines[0].strip() or lines[0].startswith('WARNING:')): lines.pop(0)
    try: v=json.loads('\n'.join(lines))
    except (ValueError,TypeError) as e: raise Hold('malformed transport JSON') from e
    if not isinstance(v,dict): raise Hold('transport JSON is not object')
    return v

def parse_pfn(text,pfn):
    headers=re.findall(r'\bPFN\s+([0-9a-fA-F]+)\s+at address\s+[0-9a-fA-F`]+',text)
    refs=re.findall(r'\breference count\s+([0-9a-fA-F]+)\b',text)
    caches=re.findall(r'\b(Cached|WriteComb|WriteCombined|NonCached)\s+color\b',text)
    if len(headers)!=1 or int(headers[0],16)!=pfn: raise Abort('PFN identity missing/mismatch')
    if len(refs)!=1 or int(refs[0],16)==0 or not re.search(r'\bActive\b',text): raise Abort('PFN not referenced Active OS RAM')
    if len(caches)!=1: raise Abort('PFN cache attribute unknown/ambiguous')
    return {'PFN':pfn,'reference_count':int(refs[0],16),'state':'Active','cache':caches[0],
            'flag':{'Cached':'c','WriteComb':'wc','WriteCombined':'wc','NonCached':'uc'}[caches[0]]}

def parse_page(text,pa):
    words=[]
    for raw in text.splitlines():
        line=strip_prompt(raw)
        if not line.lstrip().startswith('#'): continue
        m=re.fullmatch(r'\s*#\s*([0-9a-fA-F`]+)\s+([0-9a-fA-F]{8}`[0-9a-fA-F]{8}|[0-9a-fA-F]{16})\s+([0-9a-fA-F]{8}`[0-9a-fA-F]{8}|[0-9a-fA-F]{16})\s*',line)
        if not m: raise Abort('malformed physical memory row')
        if hx(m[1])!=pa+len(words)*8: raise Abort('physical memory address gap/duplicate/mismatch')
        words.extend((hx(m[2]),hx(m[3])))
    if len(words)!=512: raise Abort(f'physical page incomplete: {len(words)}/512 qwords')
    return struct.pack('<512Q',*words)

def parse_regs(text):
    text='\n'.join(strip_prompt(line) for line in text.splitlines())
    regs={}
    for name in ['pc','x21','$t18']:
        vals=re.findall(r'(?m)^\s*'+re.escape(name)+r'=([0-9a-fA-F`]+)\s*$',text)
        if len(vals)!=1: raise Abort('register response missing/ambiguous '+name)
        regs[name]=hx(vals[0])
    return regs

def batches(data):
    if len(data)!=65536: raise Abort('GPU ring must be exactly 64KiB')
    w=struct.unpack('<16384I',data);starts=[i for i,x in enumerate(w) if x==0x70c48006];out=[]
    if not starts: raise Abort('no batch headers')
    # No speculative circular order: refuse wrapped/stale ring layouts in this bounded version.
    if w[0]!=0x70c8000b or starts[0]!=0x25: raise Abort('ring epoch/prefix layout not supported')
    for n,s in enumerate(starts):
        end=starts[n+1] if n+1<len(starts) else min(s+0x200,len(w));i=s;b={'offset':s,'root':None,'ib':[]};prev=False
        while i<end:
            h=w[i];typ=h>>28
            if typ!=7: raise Abort('unexpected raw/type4 packet in bounded batch layout')
            op=(h>>16)&127;cnt=h&0x7fff
            if op not in {0x44,0x10,0x3d,0x65,0x5f,0x26,0x13,0x53,0x43,0x46,0x3e,0x55,0x56,0x3f,0x6b}:raise Abort('unknown type7 opcode in bounded batch')
            if op==0x10 and prev: i+=1;prev=False;continue
            if i+1+cnt>end: raise Abort('packet crosses bounded batch')
            p=w[i+1:i+1+cnt];prev=(op==0x44)
            if op==0x3d and cnt==3:
                if 'fence' in b: raise Abort('multiple MEM_WRITE in batch')
                b['fence']=p[2];b['fence_addr']=p[0]|p[1]<<32
            if op==0x53:
                if cnt!=3 or b['root'] is not None: raise Abort('unsupported TABLE_UPDATE shape')
                b['root']=p[0]|p[1]<<32
            if op==0x3f:
                if cnt!=3: raise Abort('unsupported IB shape')
                b['ib'].append({'va':p[0]|p[1]<<32,'words':p[2]})
            if op==0x46 and cnt==4 and p[0]==0x80000004: b['done']=p[3];b['done_addr']=p[1]|p[2]<<32
            i+=1+cnt
            if op==0x6b:
                if cnt!=4: raise Abort('bad yield')
                break
        else: raise Abort('batch missing yield')
        if not {'fence','done','done_addr','fence_addr'}<=b.keys() or b['done']!=b['fence'] or len(b['ib'])!=1: raise Abort('batch structure unsupported')
        if out and b['fence']!=out[-1]['fence']+1: raise Abort('nonmonotonic/wrapped fence layout')
        out.append(b)
    return out

def derive(h,ring,readback,memstore,faultinfo,regs,epoch):
    if len(h)!=0x1c00 or len(readback)!=24 or len(memstore)!=12 or len(faultinfo)!=0x50: raise Abort('source size mismatch')
    if regs['pc']!=integer(epoch['StopPC']) or regs['pc']!=integer(epoch['ModuleBase'])+0x3bac or regs['x21']!=integer(epoch['ContextAddress']) or regs['$t18']!=integer(epoch['HAddress']): raise Abort('SMMU stop/site/context/H mismatch')
    if struct.unpack_from('<I',h,0x78)[0]!=0xdeadbeef or not struct.unpack_from('<I',h,0x7c)[0]&1:raise Abort('H receiver signature/liveness flag absent')
    fsr=struct.unpack_from('<I',faultinfo,0)[0]
    if not fsr&0xfffff9ff:raise Abort('faultinfo does not contain supported nonzero SMMU fault')
    fault_ttbr0=struct.unpack_from('<Q',faultinfo,0x28)[0]
    start=struct.unpack_from('<I',memstore,0)[0];done=struct.unpack_from('<I',memstore,8)[0]
    if start!=done+1: raise Abort('requires exactly one started incomplete fence, no wrap')
    bs=batches(ring);found=[i for i,b in enumerate(bs) if b['fence']==start]
    if len(found)!=1: raise Abort('active batch ambiguous/absent')
    ix=found[0]
    if ix==0 or bs[ix-1]['fence']!=done: raise Abort('previous completed batch unavailable')
    roots=[b['root'] for b in bs[:ix+1] if b['root'] is not None]
    if not roots: raise Abort('no prior TABLE_UPDATE')
    root=roots[-1];q=lambda o:struct.unpack_from('<Q',h,o)[0]
    rb=struct.unpack('<3Q',readback);tcr=rb[2]&0xffffffff
    if tcr&63!=25 or (tcr>>14)&3: raise Abort('TTBCR does not support 39bit/4KiB gate')
    if root!=q(0x13e0) or root!=rb[0]: raise Abort('emitted/requested/readback root mismatch')
    if fault_ttbr0!=root:raise Abort(f'fault TTBR0 {fault_ttbr0:x} differs from emitted/requested/readback {root:x}; no physical read')
    pa=root&0x0000fffffffff000
    if root&0xfff or not pa: raise Abort('root alignment/address invalid')
    for b in [bs[ix],bs[ix-1]]:
        ib=b['ib'][0]
        if not 0<ib['words']<=0x800 or ib['va']&3 or not 0<=ib['va']<1<<39 or ib['va']+ib['words']*4>1<<39: raise Abort('IB range exceeds bounded supported shape')
        if b['fence_addr']!=0x8000000000 or b['done_addr']!=0x8000000008: raise Abort('memstore destination differs from verified shape')
    previous_roots=[b['root'] for b in bs[:ix] if b['root'] is not None]
    return {'StopKind':'SMMU','active':bs[ix],'previous':bs[ix-1],'previous_root':(previous_roots[-1]&0x0000fffffffff000) if previous_roots else None,'root':pa,'ttbr0':root,'fault_ttbr0':fault_ttbr0,'ttbr1_startup':rb[1],'ttbcr_startup':tcr,'start':start,'completed':done,
            'epoch_limits':'Fences from captured memstore, not SMMU GPRs. Fault bank TTBR0 agrees with emitted/requested/readback, not proof of faulting transaction context. TTBR1/TTBCR startup snapshot. CPU stop does not freeze GPU; no TTBCR2 or current-IB PC proof.'}

class RealTransport:
    def __init__(self,kd,boot): self.kd,self.boot=kd,boot
    def call(self,command,remaining):
        argv=['powershell.exe','-NoProfile','-NonInteractive','-ExecutionPolicy','Bypass','-File',str(HERE/'transport.ps1'),'-KdDir',str(self.kd),'-ExpectedBoot',str(self.boot),'-TimeoutSeconds',str(max(1,min(3,int(remaining)-1)))]
        if command: argv+=['-Command',command]
        try: r=subprocess.run(argv,capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=remaining,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0),shell=False)
        except subprocess.TimeoutExpired as e: raise Hold('transport subprocess timeout: request may remain pending; HOLD, do not send another command') from e
        v=parse_json(r.stdout);v['_process']={'returncode':r.returncode,'stderr':r.stderr,'argv':argv}
        return v

class Broker:
    def __init__(self,transport,out,boot,seconds=25,max_pages=12):
        self.tr,self.out,self.boot=transport,out,boot;self.deadline=time.monotonic()+min(seconds,30);self.max_pages=min(max_pages,12);self.cache={};self.calls=0
        self.man={'status':'initializing','resume_policy':'hold_until_result','boot_id':boot,'pages':[],'walks':[]}
    def command(self,cmd):
        left=self.deadline-time.monotonic()
        if left<4: raise Abort('less than four seconds remain; no new command sent/pending')
        self.calls+=1
        try: v=self.tr.call(cmd,left)
        except Hold as e:
            dump_json(self.out/f'transport-{self.calls:03}.json',{'command':cmd,'error':str(e)});raise
        dump_json(self.out/f'transport-{self.calls:03}.json',{'command':cmd,'response':v})
        if v.get('_process',{}).get('returncode',0)!=0:raise Hold('transport process failed; HOLD')
        if v.get('AdapterStatus')!='ok': raise Hold('transport not acknowledged/stopped/expected boot; HOLD')
        st=v.get('Status',{})
        if st.get('Verdict')!='ok' or st.get('EffectiveState')!='break' or st.get('BootId')!=self.boot: raise Hold('stale/unknown transport boot or stop; HOLD')
        if cmd:
            s=v.get('Sender',{})
            if s.get('BootId')!=self.boot or s.get('State')!='acknowledged' or s.get('TargetState')!='break' or s.get('ExitCode')!=0 or not s.get('Consumed') or not s.get('Ack'): raise Hold('incomplete/epoch-mismatched sender result; HOLD')
        return v.get('FullOutput','')
    def page(self,pa):
        if pa&4095 or not 0<pa<1<<48: raise Abort('invalid physical page address')
        if pa in self.cache: return self.cache[pa]
        if len(self.cache)>=self.max_pages: raise Abort('physical page budget exhausted')
        pfn=pa>>12;txt=self.command(f'!pfn {pfn:x}');(self.out/f'pfn-{pfn:x}.txt').write_text(txt,encoding='utf-8')
        info=parse_pfn(txt,pfn) # No !dq is sent unless this passes.
        txt=self.command(f"!dq [{info['flag']}] {pa:x} L200")
        (self.out/f'page-{pa:x}.txt').write_text(txt,encoding='utf-8');data=parse_page(txt,pa)
        (self.out/f'page-{pa:x}.bin').write_bytes(data);self.cache[pa]=data
        self.man['pages'].append({**info,'pa':pa,'sha256':sha(data),'bytes':4096});return data
    def translate(self,root,va):
        table=root;trace=[]
        for lev,shift in [(1,30),(2,21),(3,12)]:
            data=self.page(table);index=(va>>shift)&511;e=struct.unpack_from('<Q',data,index*8)[0]
            trace.append({'level':lev,'table':table,'index':index,'entry':e})
            if not e&1: self.man['walks'].append({'va':va,'trace':trace,'status':'invalid'});raise Abort(f'invalid L{lev} descriptor for {va:x}')
            addr=e&0x0000fffffffff000
            if lev<3 and e&2: table=addr;continue
            if lev==3 and not e&2: raise Abort('reserved L3 descriptor')
            if not e&(1<<10): raise Abort('leaf access flag absent')
            if addr&((1<<shift)-1): raise Abort('misaligned block/page output address')
            pa=addr+(va&((1<<shift)-1));self.man['walks'].append({'va':va,'trace':trace,'pa':pa,'status':'leaf'});return pa
        raise Abort('walk did not terminate')
    def ib(self,root,ib,label):
        va=ib['va'];left=ib['words']*4;data=bytearray()
        while left:
            pa=self.translate(root,va);page=self.page(pa&~4095);n=min(left,4096-(pa&4095));data+=page[pa&4095:(pa&4095)+n];va+=n;left-=n
        (self.out/f'{label}-ib.bin').write_bytes(data);return {'sha256':sha(data),'bytes':len(data),**ib}
    def run(self,h,ring,rb,memstore,faultinfo,epoch,previous=False):
        try:
            validate_epoch(epoch)
            self.command('')
            if epoch.get('BootId')!=self.boot: raise Hold('source capture BootId differs: HOLD')
            self.man['fault_summary']={'FSR':struct.unpack_from('<I',faultinfo,0)[0],'FAR_reported':struct.unpack_from('<Q',faultinfo,8)[0],'TTBR0':struct.unpack_from('<Q',faultinfo,0x28)[0]} if len(faultinfo)==0x50 else {'invalid_size':len(faultinfo)}
            regs=parse_regs(self.command('r pc; r x21; r $t18'));d=derive(h,ring,rb,memstore,faultinfo,regs,epoch);self.man['derived']=d
            self.man['active_ib']=self.ib(d['root'],d['active']['ib'][0],'active')
            if previous:
                if not d['previous_root']:raise Abort('previous batch root not captured; active IB already saved')
                self.man['previous_ib']=self.ib(d['previous_root'],d['previous']['ib'][0],'previous')
            self.man.update(status='completed',resume_policy='optional_walk_finished_no_pending_command');rc=0
        except Abort as e:self.man.update(status='optional_aborted',reason=str(e),resume_policy='optional_walk_finished_no_pending_command');rc=0
        except Hold as e:self.man.update(status='unsafe_transport_pending_or_stale_epoch',reason=str(e),resume_policy='HOLD_do_not_resume_or_send_more_commands');rc=2
        except Exception as e:
            self.man.update(status='unsafe_transport_pending_or_stale_epoch',reason='unexpected broker failure: '+str(e),resume_policy='HOLD_do_not_resume_or_send_more_commands');rc=2
        self.man['transport_calls']=self.calls
        try:dump_json(self.out/'manifest.json',self.man)
        except Exception as e:
            print('HOLD: manifest persistence failed: '+str(e),file=sys.stderr);return 2
        return rc

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--kd-dir',type=Path,required=True);ap.add_argument('--tag',required=True);ap.add_argument('--boot-id',type=int,required=True);ap.add_argument('--seconds',type=float,default=25);ap.add_argument('--previous',action='store_true');a=ap.parse_args()
    if not re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9_-]{0,79}',a.tag) or a.boot_id<1 or not 1<=a.seconds<=30:ap.error('invalid tag/boot/time bound')
    out=REPO/'work/runs'/f'{a.tag}-walk';out.mkdir(exist_ok=False)
    broker=Broker(RealTransport(a.kd_dir,a.boot_id),out,a.boot_id,a.seconds)
    try:
        src=a.kd_dir/'log';epoch=json.loads((src/f'{a.tag}-capture-epoch.json').read_text(encoding='utf-8-sig'))
        validate_epoch(epoch)
        if epoch.get('tag')!=a.tag:raise Abort('source tag mismatch')
        vals=[]
        for name in ['H','gpuring','mmu-readback','memstore','faultinfo']:
            b=(src/f'{a.tag}-{name}.bin').read_bytes()
            if sha(b)!=epoch['sha256'][name]:raise Abort('source hash mismatch '+name)
            (out/f'source-{name}.bin').write_bytes(b);vals.append(b)
        dump_json(out/'source-epoch.json',epoch)
    except (OSError,ValueError,KeyError,Abort) as e:
        broker.man.update(status='optional_aborted',reason='source gate: '+str(e),resume_policy='no_KD_command_sent');dump_json(out/'manifest.json',broker.man);return 0
    return broker.run(*vals,epoch,previous=a.previous)

if __name__=='__main__': raise SystemExit(main())
