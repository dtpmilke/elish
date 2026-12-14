"""Saved actual H7/H6 sources and mocked KD responses only; no live transport."""
from pathlib import Path
import sys,json,struct,copy,tempfile,unittest,ast
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parent))
import capture_ib_ram as m
import adjacent_children as sel
from depth1 import Depth1Error,parse_pm4
HERE=Path(__file__).resolve().parent;R=m.REPO/'work/runs/hang7-20261118-walk';M=json.loads((R/'manifest.json').read_text());E=json.loads((R/'source-epoch.json').read_text());SRC={n:(R/f'source-{n}.bin').read_bytes() for n in E['sha256']};TOP=(R/'active-ib.bin').read_bytes();P=M['derived']['active']['ib'][0];ROOT=M['derived']['root'];REG=json.loads((R/'transport-002.json').read_text())['response']['FullOutput'];CHILD_PA=0x1988ee000
def h7(op,n):return 0x70000000|(op<<16)|n|((1^(n.bit_count()&1))<<15)|((1^(op.bit_count()&1))<<23)
def words(w):return struct.pack('<%dI'%len(w),*w)
def nop(n):return words([h7(0x10,n-1)]+[0]*(n-1))
def calls(seq):return words(sum(([h7(0x3f,3),va&0xffffffff,va>>32,n] for va,n in seq),[]))
def plan(seq):
    data=calls(seq);return sel.plan_children(data,{'va':0x2907000000,'words':len(data)//4},0x1000)
def mod(b,i,v):
    out=bytearray(b);struct.pack_into('<I',out,i*4,v);return bytes(out)
def pfn(n):return f'PFN {n:08X} at address FFFF8C0000000000\nreference count 0002 used entry count 0000 WriteComb color 0 Priority 5\nrestore pte 00000038 containing page 123 Active P\n'
def dump(pa,b):
    w=struct.unpack('<512Q',b);hx=lambda v:f'{v>>32:08x}`{v&0xffffffff:08x}'
    return '\n'.join(f'#{pa+8*i:x} {hx(w[i])} {hx(w[i+1])}' for i in range(0,512,2))
def graph_blob(n,edges):
    raw=[]
    for va,count in edges:raw += [h7(0x3f,3),va&0xffffffff,va>>32,count]
    left=n-len(raw)
    assert left>=1
    return words(raw)+nop(left)
class Mock:
    def __init__(self,change=None,top=TOP,c1=None,c2=None):
        self.change=change;self.commands=[];self.pages={p['pa']:(R/f"page-{p['pa']:x}.bin").read_bytes() for p in M['pages']}
        pp=next(w['pa'] for w in M['walks'] if w['va']==P['va']);b=bytearray(self.pages[pp&~4095]);b[pp&4095:(pp&4095)+len(top)]=top;self.pages[pp&~4095]=bytes(b)
        b=bytearray(4096);b[:0x41c]=c1 if c1 is not None else nop(0x107);b[0x41c:0x828]=c2 if c2 is not None else nop(0x103);self.pages[CHILD_PA]=bytes(b)
    def call(self,c,left):
        self.commands.append(c);text=''
        if c.startswith('r '):text=REG
        elif c.startswith('!pfn '):text=pfn(int(c.split()[1],16))
        elif c.startswith('!dq '):pa=int(c.split()[2],16);text=dump(pa,self.pages[pa])
        v={'AdapterStatus':'ok','Status':{'Verdict':'ok','EffectiveState':'break','BootId':1},'FullOutput':text,'Sender':{'BootId':1,'State':'acknowledged','TargetState':'break','ExitCode':0,'Consumed':True,'Ack':'__KD_ACK_mock_END__'}}
        if self.change:self.change(c,v)
        return v
class Tests(unittest.TestCase):
    def broker(self,tr=None,cap=12,seconds=25,precreate=None,epoch=None):
        tmp=tempfile.TemporaryDirectory(dir=HERE);self.addCleanup(tmp.cleanup);out=Path(tmp.name);tr=tr or Mock();b=m.Broker(tr,out,1,seconds,cap)
        if precreate:(out/precreate).write_bytes(b'KEEP')
        rc=b.run(SRC['H'],SRC['gpuring'],SRC['mmu-readback'],epoch or E,memstore=SRC['memstore'],faultinfo=SRC['faultinfo']);return rc,b,tr,out
    def test_real_H7_first_encoded_adjacent_pair(self):
        p=sel.plan_children(TOP,P,ROOT);self.assertEqual(p['selection_mode'],'adjacent_first_encoded_pair');self.assertEqual(p['selected_unique_indices'],[1,4]);self.assertEqual([(c['va'],c['words']) for c in p['children']],[(0x29001a0000,0x107),(0x29001a041c,0x103)]);self.assertEqual(p['eligible_adjacent_pair_count'],3);self.assertEqual(p['adjacent_pair_candidates'][0]['union_bytes'],2088)
    def test_real_H6_fallback_first_two(self):
        r=m.REPO/'work/runs/hang6-20261118-walk';a=json.loads((r/'manifest.json').read_text());p=sel.plan_children((r/'active-ib.bin').read_bytes(),a['derived']['active']['ib'][0],a['derived']['root']);self.assertEqual(p['selection_mode'],'first_two_unique_fallback');self.assertEqual(p['selected_unique_indices'],[0,1]);self.assertEqual(p['unique_children'][0]['va'],p['children'][0]['va'])
    def test_real_full_capture_5pages_12calls(self):
        rc,b,tr,o=self.broker();self.assertEqual(rc,0);self.assertEqual(b.man['status'],'completed');self.assertEqual((len(b.cache),len(tr.commands)),(5,12));p=b.man['depth1'];self.assertEqual(p['status'],'completed');self.assertEqual(len(p['children']),2);self.assertEqual([len((o/f'child-{i:02}-ib.bin').read_bytes()) for i in [1,2]],[0x41c,0x40c]);self.assertEqual(tr.commands.count(f'!pfn {CHILD_PA>>12:x}'),1);self.assertEqual(tr.commands.count(f'!dq [wc] {CHILD_PA:x} L200'),1);self.assertNotIn('prefix_sizes',b.man)
    def test_encoded_order_not_numeric_sort(self):
        p=plan([(0x2900600000,4),(0x2900200000,4),(0x2900600010,4),(0x2900200010,4)]);self.assertEqual(p['selected_unique_indices'],[0,2]);self.assertEqual(p['eligible_adjacent_pair_count'],2)
    def test_reverse_VA_keeps_encoded_output_order(self):
        p=plan([(0x2900200010,4),(0x2900200000,4)]);self.assertEqual([c['va'] for c in p['children']],[0x2900200010,0x2900200000])
    def test_exact_duplicate_dedup_before_selection(self):
        p=plan([(0x2900200000,4),(0x2900200000,4),(0x2900200010,4)]);self.assertEqual(p['unique_count'],2);self.assertEqual(p['children'][0]['occurrences'],[0,4]);self.assertEqual(p['selected_unique_indices'],[0,1])
    def test_conflicting_lengths_anywhere_reject(self):
        with self.assertRaises(Depth1Error):plan([(0x2900200000,4),(0x2900200010,4),(0x2900200000,5)])
    def test_distinct_overlap_after_eligible_rejects(self):
        with self.assertRaises(Depth1Error):plan([(0x2900200000,4),(0x2900200010,4),(0x2900300000,8),(0x2900300010,8)])
    def test_union_too_large_skips_to_later_pair(self):
        p=plan([(0x2900200000,0x200),(0x2900200800,0x200),(0x2900400000,4),(0x2900400010,4)]);self.assertEqual(p['selected_unique_indices'],[2,3]);self.assertFalse(p['adjacent_pair_candidates'][0]['eligible'])
    def test_union_limit_exact_and_cross_page(self):
        p=plan([(0x2900200800,0x100),(0x2900200c00,0x200)]);self.assertEqual(p['adjacent_pair_candidates'][0]['union_bytes'],0xc00);self.assertEqual(p['adjacent_pair_candidates'][0]['union_pages'],2)
    def test_no_pair_and_single_fallback(self):
        self.assertEqual(plan([(0x2900200000,4),(0x2900400000,4)])['selected_unique_indices'],[0,1]);self.assertEqual(plan([(0x2900200000,4)])['selected_unique_indices'],[0])
    def test_allrefs_validate_bounds_not_only_selected(self):
        for va,n in [(0x2900200001,4),(1<<39,4),(0x2900300000,0),(0x2900300000,0x401),((1<<39)-4,2)]:
            with self.subTest(va=va,n=n),self.assertRaises(Depth1Error):plan([(0x2900200000,4),(0x2900200010,4),(va,n)])
    def test_parent_overlap_cycle_reject(self):
        data=calls([(0x2900200000,4),(0x2900200010,4),(0x2907000000,4)])
        with self.assertRaises(Depth1Error):sel.plan_children(data,{'va':0x2907000000,'words':len(data)//4},ROOT)
    def test_full_parent_tail_and_unknown_opcode_reject(self):
        for tail in [words([0]),words([h7(0x7f,0)])]:
            data=calls([(0x2900200000,4),(0x2900200010,4)])+tail
            with self.assertRaises(Depth1Error):sel.plan_children(data,{'va':0x2907000000,'words':len(data)//4},ROOT)
    def test_unsupported_3f_count_reject(self):
        data=calls([(0x2900200000,4)])+words([h7(0x3f,2),0,0x29])
        with self.assertRaises(Depth1Error):sel.plan_children(data,{'va':0x2907000000,'words':len(data)//4},ROOT)
    def test_no_deeper_read_and_report_only(self):
        edge=(0x2901230000,4);rc,b,tr,o=self.broker(Mock(c1=graph_blob(0x107,[edge])));self.assertEqual(rc,0);c=b.man['depth1']['children'][0];self.assertEqual(c['deeper_calls'][0]['va'],edge[0]);self.assertFalse(c['deeper_calls'][0]['followed']);self.assertEqual(len(tr.commands),12)
    def test_deeper_observed_cycle_optional_abort(self):
        rc,b,tr,o=self.broker(Mock(c1=graph_blob(0x107,[(P['va'],P['words'])])));self.assertEqual(rc,0);self.assertEqual(b.man['status'],'optional_aborted');self.assertEqual(len(tr.commands),12)
    def test_malformed_child_saved_decode_finding(self):
        rc,b,tr,o=self.broker(Mock(c1=bytes(0x41c)));self.assertEqual(rc,0);self.assertEqual(b.man['depth1']['status'],'completed_with_decode_findings');self.assertTrue((o/'child-01-ib.bin').exists())
    def test_nonRAM_and_unknown_pfn_no_dq(self):
        for text in ['unknown',pfn(CHILD_PA>>12).replace('Active','Standby')]:
            def change(c,v):
                if c==f'!pfn {CHILD_PA>>12:x}':v['FullOutput']=text
            rc,b,tr,o=self.broker(Mock(change));self.assertEqual(rc,0);self.assertEqual(b.man['status'],'optional_aborted');self.assertNotIn(f'!dq [wc] {CHILD_PA:x} L200',tr.commands)
    def test_gap_in_physical_dump_abort(self):
        def change(c,v):
            if c==f'!dq [wc] {CHILD_PA:x} L200':v['FullOutput']=v['FullOutput'].replace(f'#{CHILD_PA+16:x}',f'#{CHILD_PA+24:x}',1)
        rc,b,tr,o=self.broker(Mock(change));self.assertEqual(rc,0);self.assertEqual(b.man['status'],'optional_aborted')
    def test_pending_and_staleBoot_hold(self):
        for mode in ['pending','stale']:
            def change(c,v):
                if c==f'!pfn {CHILD_PA>>12:x}':
                    if mode=='pending':v['AdapterStatus']='pending'
                    else:v['Status']['BootId']=2
            rc,b,tr,o=self.broker(Mock(change));self.assertEqual(rc,2)
    def test_source_hash_or_stop_epoch_gate_no_physical_read(self):
        with tempfile.TemporaryDirectory(dir=HERE) as td:
            p=Path(td);log=p/'kd/log';log.mkdir(parents=True);(p/'work/runs').mkdir(parents=True);ep=copy.deepcopy(E);ep['tag']='fixture';ep['sha256']['H']='0'*64
            for n,b in SRC.items():(log/f'fixture-{n}.bin').write_bytes(b)
            (log/'fixture-capture-epoch.json').write_text(json.dumps(ep));tr=Mock()
            with patch.object(m,'REPO',p),patch.object(m,'RealTransport',return_value=tr),patch.object(sys,'argv',['capture_ib_ram.py','--kd-dir',str(p/'kd'),'--tag','fixture','--boot-id','1']):rc=m.main()
            self.assertEqual(rc,0);self.assertFalse(tr.commands)
            result=json.loads((p/'work/runs/fixture-walk/manifest.json').read_text());self.assertIn('source hash mismatch',result['reason'])
    def test_budget_exhausted_before_child_no_newcommand(self):
        rc,b,tr,o=self.broker(cap=4);self.assertEqual(rc,0);self.assertEqual(len(b.cache),4);self.assertEqual(len(tr.commands),10);self.assertEqual(b.man['status'],'optional_aborted')
    def test_time_budget_no_command(self):
        rc,b,tr,o=self.broker(seconds=0);self.assertEqual(rc,0);self.assertFalse(tr.commands)
    def test_exclusive_persistence_failure_hold(self):
        rc,b,tr,o=self.broker(precreate='child-02-ib.bin');self.assertEqual(rc,2);self.assertEqual((o/'child-02-ib.bin').read_bytes(),b'KEEP')
    def test_crosspage_child_partial_saved_before_invalid_leaf(self):
        top=mod(mod(mod(mod(TOP,0x41,0x1a0ff0),0x43,8),0xb1,0x1a1010),0xb3,4);tr=Mock(top=top)
        table=bytearray(tr.pages[0x16c8c1000]);struct.pack_into('<Q',table,0x1a1*8,0);tr.pages[0x16c8c1000]=bytes(table)
        data=bytearray(tr.pages[CHILD_PA]);data[0xff0:]=nop(8)[:16];tr.pages[CHILD_PA]=bytes(data)
        rc,b,tr,o=self.broker(tr);self.assertEqual(rc,0);self.assertEqual(b.man['status'],'optional_aborted');c=b.man['depth1']['children'][0];self.assertEqual(c['captured_bytes'],16);self.assertEqual(len((o/c['partial_file']).read_bytes()),16);self.assertEqual(c['partial_sha256'],m.sha((o/c['partial_file']).read_bytes()));self.assertFalse(c['data_complete'])
    def test_engine_methods_and_adapter_unchanged(self):
        prev=HERE.parent/'HANG7';f=lambda p:{n.name:ast.dump(n,include_attributes=False) for n in ast.walk(ast.parse(p.read_text())) if isinstance(n,ast.FunctionDef)}
        old,new=f(prev/'capture_ib_ram.py'),f(HERE/'capture_ib_ram.py');self.assertEqual([k for k in old if old[k]!=new[k]],['run'])
        for n in ['depth1.py','transport.ps1','ring_selector.py']:self.assertEqual((prev/n).read_bytes(),(HERE/n).read_bytes())
if __name__=='__main__':unittest.main(verbosity=2)
