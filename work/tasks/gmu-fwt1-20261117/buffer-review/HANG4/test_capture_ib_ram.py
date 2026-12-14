"""Offline HANG4 selector + dual broker tests; synthetic transport only."""
from pathlib import Path
import ast,importlib.util,json,shutil,struct,subprocess,sys,tempfile,unittest
from unittest.mock import patch
HERE=Path(__file__).resolve().parent;sys.path.insert(0,str(HERE))
import capture_ib_ram as m
import ring_selector as rs
RUN=m.REPO/'work/runs'
def fixture(tag,start,done,pc,haddr):
    v={n:(RUN/f'{tag}-{n}.bin').read_bytes() for n in ['H','gpuring','mmu-readback']}
    e={'tag':tag,'BootId':7,'HAddress':hex(haddr),'ModuleBase':hex(pc-0x1b798),'StopPC':hex(pc),'sha256':{n:m.sha(b) for n,b in v.items()}}
    reg=f'pc={pc:x}\nx20={haddr:x}\nw21={start:x}\nw22={done:x}\n'
    return v,e,reg
H1,E1,R1=fixture('hang1-20261118',0x12,0x11,0xfffff80157f3b798,0xffffe58f34f70000)
H3,E3,R3=fixture('hang3-20261118',0xb66,0xb65,0xfffff801a9bfb798,0xffffdb8f16021000)
def words(b):return list(struct.unpack('<16384I',b))
def binary(w):return struct.pack('<16384I',*w)
def h7(op,n):return 0x70000000|(op<<16)|n|((1^(n.bit_count()&1))<<15)|((1^(op.bit_count()&1))<<23)
def pt(entries):
    w=[0]*512
    for i,v in entries.items():w[i]=v
    return struct.pack('<512Q',*w)
def page(pa,b):
    w=struct.unpack('<512Q',b);q=lambda x:f'{x>>32:08x}`{x&0xffffffff:08x}'
    return '\n'.join(f'#{pa+8*i:x} {q(w[i])} {q(w[i+1])}' for i in range(0,512,2))
def pfn(n,cache='WriteComb',state='Active',refs='0002'):
    return f'PFN {n:08X} at address FFFF8C0000000000\nreference count {refs} used entry count 0000 {cache} color 0 Priority 5\nrestore pte 00000038 containing page 123 {state} P\n'
class Mock:
    def __init__(self,reg=R1,root=0x1e2454000,wrapped=False,change=None):
        self.commands=[];self.reg=reg;self.change=change
        if wrapped:
            self.pages={root:pt({0xa4:0x100003}),0x100000:pt({1:0x101003}),0x101000:pt({0xf0:0x200443}),0x200000:b'A'*4096,
                        0xff7d7000:pt({0xa4:0x110003}),0x110000:pt({4:0x111003}),0x111000:pt({0:0x202443}),0x202000:b'C'*4096}
        else:self.pages={root:pt({0xa4:0x100003}),0x100000:pt({3:0x101003,4:0x102003}),0x101000:pt({0x1d0:0x200443,0x1d1:0x201443}),0x102000:pt({0:0x202443}),0x200000:b'A'*4096,0x201000:b'B'*4096,0x202000:b'C'*4096}
    def call(self,c,left):
        self.commands.append(c);txt=''
        if c.startswith('r '):txt='0: kd> kd> '+self.reg
        elif c.startswith('!pfn '):txt=pfn(int(c.split()[1],16))
        elif c.startswith('!dq '):pa=int(c.split()[2],16);txt='0: kd> kd> '+page(pa,self.pages[pa])
        v={'AdapterStatus':'ok','Status':{'Verdict':'ok','EffectiveState':'break','BootId':7},'FullOutput':txt,'Sender':{'BootId':7,'State':'acknowledged','TargetState':'break','ExitCode':0,'Consumed':True,'Ack':'__KD_ACK_mock_END__'}}
        if self.change:self.change(c,v)
        return v

class Tests(unittest.TestCase):
    def run_broker(self,v=H1,e=E1,tr=None,previous=False,seconds=25,maxpages=12):
        tmp=tempfile.TemporaryDirectory(dir=HERE);self.addCleanup(tmp.cleanup);out=Path(tmp.name);tr=tr or Mock();b=m.Broker(tr,out,7,seconds,maxpages)
        rc=b.run(v['H'],v['gpuring'],v['mmu-readback'],e,previous,memstore=v.get('memstore'),faultinfo=v.get('faultinfo'));return rc,b,tr,out
    def test_initial_hang1_selector(self):
        s=rs.select(H1['gpuring'],0x12,0x11);self.assertEqual(s['audit']['layout'],'initial');self.assertEqual(s['active']['offset'],0x3ed);self.assertEqual(s['root'],0x1e2454000);self.assertEqual(s['audit']['needed_chain'],[0x10,0x11,0x12])
    def test_wrapped_hang3_selector(self):
        s=rs.select(H3['gpuring'],0xb66,0xb65);self.assertEqual(len(s['audit']['valid']),200);self.assertEqual(s['audit']['layout'],'wrapped');self.assertEqual(s['active']['offset'],0x1370);self.assertEqual(s['active']['end'],0x13d6);self.assertEqual(s['root'],0x154ff1000);self.assertEqual(s['previous_root'],0xff7d7000);self.assertEqual(s['active']['ib'],[{'va':0x29002f0000,'words':0x127}]);self.assertEqual(s['audit']['tail_nop_candidates'],[0x3fc8])
    def test_wrap_bridge_is_required_for_cross_end_predecessor(self):
        s=rs.select(H3['gpuring'],0xb2a,0xb29);self.assertTrue(any(e['kind']=='verified_tail_NOP_bridge' for e in s['audit']['verified_edges']))
    def test_hang1_mock_walk(self):
        rc,b,tr,out=self.run_broker();self.assertEqual(rc,0);self.assertEqual(b.man['status'],'completed');self.assertEqual((out/'active-ib.bin').read_bytes(),b'A'*4096+b'B'*0x214)
    def test_hang3_mock_walk_one_page(self):
        rc,b,tr,out=self.run_broker(H3,E3,Mock(R3,0x154ff1000,True));self.assertEqual(rc,0);self.assertEqual(b.man['status'],'completed');self.assertEqual((out/'active-ib.bin').read_bytes(),b'A'*0x49c);self.assertEqual(len(b.cache),4)
    def test_hang3_previous_uses_its_own_root(self):
        rc,b,tr,out=self.run_broker(H3,E3,Mock(R3,0x154ff1000,True),True);self.assertEqual(rc,0);self.assertIn('!pfn ff7d7',tr.commands);self.assertEqual((out/'previous-ib.bin').read_bytes(),b'C'*40)
    def test_duplicate_valid_fence(self):
        w=words(H1['gpuring']);s=rs.select(H1['gpuring'],18,17);a=s['active'];w[0x3000:0x3000+a['length']]=w[a['offset']:a['end']]
        with self.assertRaisesRegex(rs.SelectionError,'duplicate'):rs.select(binary(w),18,17)
    def test_duplicate_invalid_active_hint_not_hidden(self):
        w=words(H1['gpuring']);a=rs.select(H1['gpuring'],18,17)['active'];w[0x3000:0x3000+a['length']]=w[a['offset']:a['end']];w[0x3000+12]=h7(0x7f,1)
        with self.assertRaisesRegex(rs.SelectionError,'ambiguous active'):rs.select(binary(w),18,17)
    def test_needed_chain_hole(self):
        w=words(H1['gpuring']);w[0x39d]=0
        with self.assertRaisesRegex(rs.SelectionError,'predecessor fence missing'):rs.select(binary(w),0x13,0x12)
    def test_numeric_consecutive_fence_not_physical_proof(self):
        w=words(H1['gpuring']);s=rs.select(H1['gpuring'],18,17);a=s['previous'];w[0x3000:0x3000+a['length']]=w[a['offset']:a['end']];w[a['offset']]=0
        with self.assertRaisesRegex(rs.SelectionError,'not physically adjacent'):rs.select(binary(w),18,17)
    def test_bad_tail_nop(self):
        for off,val in [(0x3fc8,h7(0x10,0x36)),(0x3ffe,0),(0x3fff,0)]:
            w=words(H3['gpuring']);w[off]=val
            with self.subTest(off=off),self.assertRaisesRegex(rs.SelectionError,'NOP-to-end'):rs.select(binary(w),0xb66,0xb65)
    def test_tail_nop_inside_valid_batch_not_accepted(self):
        w=words(H3['gpuring']);w[0x3fc8]=0;w[0x13d0]=h7(0x10,0x4000-0x13d0-1)
        with self.assertRaises(rs.SelectionError):rs.select(binary(w),0xb66,0xb65)
    def test_unknown_active_opcode(self):
        w=words(H3['gpuring']);w[0x13aa]=h7(0x7f,3)
        with self.assertRaisesRegex(rs.SelectionError,'unsupported/partial/ambiguous'):rs.select(binary(w),0xb66,0xb65)
    def test_partial_future_is_recorded_and_skipped(self):
        w=words(H3['gpuring']);w[0x13d6+7]=h7(0x10,0x3ff);s=rs.select(binary(w),0xb66,0xb65)
        self.assertEqual(s['active']['fence'],0xb66);self.assertEqual(len(s['audit']['invalid_candidates']),1);self.assertEqual(s['audit']['invalid_candidates'][0]['fence_hint'],0xb67)
    def test_partial_eof_future_no_read_past_ring(self):
        w=words(H1['gpuring']);a=rs.select(H1['gpuring'],18,17)['active'];s=0x3ff4;w[s:s+12]=w[a['offset']:a['offset']+12];w[s+11]=0x14
        out=rs.select(binary(w),18,17);self.assertEqual(out['audit']['invalid_candidates'][0]['fence_hint'],0x14);self.assertIn('EOF',out['audit']['invalid_candidates'][0]['reason'])
    def test_invalid_active_count_and_parity(self):
        for pos in [0x1377,0x13aa,0x13d1]:
            w=words(H3['gpuring']);w[pos]^=0x8000
            with self.subTest(pos=pos),self.assertRaises(rs.SelectionError):rs.select(binary(w),0xb66,0xb65)
    def test_no_root_fallback_to_readback(self):
        w=words(H1['gpuring'])
        for b in rs.select(H1['gpuring'],18,17)['audit']['valid']:
            if b['root'] is not None:w[b['offset']]=0
        with self.assertRaises(rs.SelectionError):rs.select(binary(w),18,17)
    def test_mixed_source_epochs_no_pfn(self):
        v={**H1,'gpuring':H3['gpuring'],'mmu-readback':H3['mmu-readback']};reg=R1.replace('w21=12','w21=b66').replace('w22=11','w22=b65')
        rc,b,tr,_=self.run_broker(v,E1,Mock(reg));self.assertEqual(rc,0);self.assertIn('root mismatch',b.man['reason']);self.assertFalse(any(c.startswith('!pfn') for c in tr.commands));self.assertIn('selector_audit',b.man)
    def smmu(self,matching=True):
        h=bytearray(H1['H']);base=0xfffff80149400000;struct.pack_into('<Q',h,0x1b38,base+0x19e568)
        fault=bytearray(80);struct.pack_into('<I',fault,0,0x402);struct.pack_into('<Q',fault,8,0x901260000);struct.pack_into('<Q',fault,0x28,0x1e2454000 if matching else 0x16aaa1000)
        v={**H1,'H':bytes(h),'memstore':struct.pack('<3I',18,0,17),'faultinfo':bytes(fault)}
        e={**E1,'StopKind':'SMMU','ModuleBase':hex(base),'StopPC':hex(base+0x3bac),'ContextAddress':'0xffffcb0581c75aa0','HAddress':'0xffffcb0583fb4000','sha256':{n:m.sha(b) for n,b in v.items()}}
        reg=f"pc={base+0x3bac:x}\nx21=ffffcb0581c75aa0\n$t18=ffffcb0583fb4000\n";return v,e,reg
    def test_smmu_dual_query_and_memstore(self):
        v,e,r=self.smmu();rc,b,tr,out=self.run_broker(v,e,Mock(r));self.assertEqual(rc,0);self.assertEqual(b.man['status'],'completed');self.assertIn('r pc; r x21; r $t18',tr.commands);self.assertFalse(any('w21' in c for c in tr.commands))
    def test_smmu_fault_root_mismatch(self):
        v,e,r=self.smmu(False);rc,b,tr,_=self.run_broker(v,e,Mock(r));self.assertEqual(rc,0);self.assertIn('fault TTBR0',b.man['reason']);self.assertFalse(any(c.startswith('!pfn') for c in tr.commands))
    def test_smmu_source_sizes(self):
        for key in ['memstore','faultinfo']:
            v,e,r=self.smmu();v[key]=b'';rc,b,tr,_=self.run_broker(v,e,Mock(r));self.assertEqual(rc,0);self.assertFalse(any(c.startswith('!pfn') for c in tr.commands))
    def test_stale_source_boot_hold(self):
        rc,b,tr,_=self.run_broker(e={**E1,'BootId':8});self.assertEqual(rc,2);self.assertEqual(tr.commands,[''])
    def test_stale_transport_boot_hold(self):
        def f(c,v):v['Status']['BootId']=8
        rc,b,tr,_=self.run_broker(tr=Mock(change=f));self.assertEqual(rc,2);self.assertEqual(len(tr.commands),1)
    def test_pending_holds_without_next_command(self):
        def f(c,v):
            if c.startswith('!pfn'):v['AdapterStatus']='hold'
        rc,b,tr,_=self.run_broker(tr=Mock(change=f));self.assertEqual(rc,2);self.assertFalse(any(c.startswith('!dq') for c in tr.commands))
    def test_nonram_pfn_no_physical_read(self):
        def f(c,v):
            if c.startswith('!pfn'):v['FullOutput']='not a valid PFN'
        rc,b,tr,_=self.run_broker(tr=Mock(change=f));self.assertEqual(rc,0);self.assertFalse(any(c.startswith('!dq') for c in tr.commands))
    def test_pfn_identity_state_ref_cache(self):
        for txt in [pfn(8),pfn(7,state='Modified'),pfn(7,refs='0'),pfn(7,cache='Unknown'),pfn(7)+pfn(7)]:
            with self.assertRaises(m.Abort):m.parse_pfn(txt,7)
        for cache,flag in [('Cached','c'),('WriteComb','wc'),('NonCached','uc')]:self.assertEqual(m.parse_pfn(pfn(7,cache),7)['flag'],flag)
    def test_address_gap_aborts(self):
        def f(c,v):
            if c.startswith('!dq'):v['FullOutput']=v['FullOutput'].replace('#1e2454010 ','#1e2454020 ')
        rc,b,tr,_=self.run_broker(tr=Mock(change=f));self.assertEqual(rc,0);self.assertEqual(len(tr.commands),4)
    def test_disk_after_request_holds(self):
        original=m.dump_json
        def save(p,v):
            if p.name.startswith('transport-'):raise OSError('mock disk full')
            original(p,v)
        with patch.object(m,'dump_json',side_effect=save):rc,b,tr,_=self.run_broker()
        self.assertEqual(rc,2)
    def test_timeout_holds(self):
        class T(Mock):
            def call(self,c,r):raise m.Hold('mock pending timeout')
        self.assertEqual(self.run_broker(tr=T())[0],2)
    def test_short_budget_and_page_cap(self):
        rc,b,tr,_=self.run_broker(seconds=3);self.assertEqual(rc,0);self.assertFalse(tr.commands)
        rc,b,tr,_=self.run_broker(maxpages=2);self.assertEqual(rc,0);self.assertEqual(len(b.cache),2)
    def test_fence_wrap_rejected(self):
        with self.assertRaises(rs.SelectionError):rs.select(H1['gpuring'],0,0xffffffff)
    def test_engine_source_unchanged_from_accepted_hang2(self):
        old=ast.parse((HERE.parent/'HANG2/capture_ib_ram.py').read_text());new=ast.parse((HERE/'capture_ib_ram.py').read_text())
        def func(tree,name,cls=None):
            body=tree.body if cls is None else next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name==cls).body
            return ast.dump(next(n for n in body if isinstance(n,ast.FunctionDef) and n.name==name),include_attributes=False)
        for name in ['parse_pfn','parse_page']:self.assertEqual(func(old,name),func(new,name))
        for name in ['command','page','translate','ib']:self.assertEqual(func(old,name,'Broker'),func(new,name,'Broker'))
        self.assertEqual(func(old,'call','RealTransport'),func(new,'call','RealTransport'))
    def test_main_hash_gate_no_transport(self):
        with tempfile.TemporaryDirectory(dir=HERE) as td:
            root=Path(td);kd=root/'fake-kd';(kd/'log').mkdir(parents=True);(root/'work/runs').mkdir(parents=True)
            for n,b in H1.items():(kd/'log'/f"{E1['tag']}-{n}.bin").write_bytes(b)
            e={**E1,'sha256':{**E1['sha256'],'H':'0'*64}};(kd/'log'/f"{e['tag']}-capture-epoch.json").write_text(json.dumps(e))
            tr=Mock()
            with patch.object(m,'REPO',root),patch.object(m,'RealTransport',return_value=tr),patch.object(sys,'argv',['broker','--kd-dir',str(kd),'--tag',e['tag'],'--boot-id','7']):rc=m.main()
            self.assertEqual(rc,0);self.assertFalse(tr.commands);self.assertEqual(json.loads((root/'work/runs'/f"{e['tag']}-walk/manifest.json").read_text())['resume_policy'],'no_KD_command_sent')
    @unittest.skipUnless(shutil.which('powershell.exe'),'Windows PowerShell needed for inert adapter fixture')
    def test_adapter_fake_repo_both_queries_and_large_ack(self):
        # Adapter is copied to a fake repo containing only inert stubs, never real C:/kd.
        with tempfile.TemporaryDirectory(dir=HERE) as td:
            repo=Path(td)/'repo';adapter=repo/'work/tasks/gmu/buffer/HANG4/transport.ps1';adapter.parent.mkdir(parents=True);adapter.write_bytes((HERE/'transport.ps1').read_bytes());tools=repo/'tools/kd-v3';tools.mkdir(parents=True);kd=repo/'fake-kd';kd.mkdir()
            (tools/'kdv3-lib.ps1').write_text("function Get-KdStatus { param($Root) [pscustomobject]@{Verdict='ok';Alive=$true;EffectiveState='break';BootId=7} }\nfunction Get-KdLogGen { param($Root) 1 }\nfunction Get-KdLogCtime { param($Root) 99 }\n",encoding='ascii')
            (tools/'kd-send.ps1').write_text("param($KdDir,$Command,$TimeoutSeconds,$LockWaitSeconds)\nGet-Content -Raw (Join-Path $PSScriptRoot 'reply.json')\nexit 0\n",encoding='ascii')
            for query,body in [('r pc; r x20; r w21; r w22',R1),('r pc; r x21; r $t18',self.smmu()[2]),('!dq [wc] 1000 L200',page(0x1000,b'A'*4096))]:
                raw='>>> '+query+'\n0: kd> kd> '+body+'\n0: kd> kd> __KD_ACK_fixture_END__\n';(kd/'out.log').write_bytes(raw.encode())
                sender={'ExitCode':0,'State':'acknowledged','BootId':7,'TargetState':'break','Consumed':True,'Ack':'__KD_ACK_fixture_END__','LogPos':'1:0:99','LogPosEnd':f'1:{len(raw.encode())}:99','Output':raw[:8000]+'...[cut]'};(tools/'reply.json').write_text(json.dumps(sender),encoding='utf-8')
                args=['powershell.exe','-NoProfile','-NonInteractive','-ExecutionPolicy','Bypass','-File',str(adapter),'-KdDir',str(kd),'-ExpectedBoot','7','-Command',query]
                r=subprocess.run(args,capture_output=True,text=True,timeout=10,shell=False,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0));self.assertEqual(r.returncode,0,r.stdout+r.stderr);v=m.parse_json(r.stdout);self.assertEqual(v['FullOutput'],raw)

if __name__=='__main__':unittest.main(verbosity=2)
