"""Real saved HANG4 top/PT fixtures + synthetic children/transport only. No live KD."""
from pathlib import Path
import ast,copy,hashlib,json,struct,sys,tempfile,unittest
from unittest.mock import patch
HERE=Path(__file__).resolve().parent;sys.path.insert(0,str(HERE))
import capture_ib_ram as m
import depth1 as d1
RUN=m.REPO/'work/runs/hang4-20261118-walk'
MAN=json.loads((RUN/'manifest.json').read_text());EPOCH=json.loads((RUN/'source-epoch.json').read_text())
SRC={n:(RUN/f'source-{n}.bin').read_bytes() for n in ['H','gpuring','mmu-readback']}
TOP=(RUN/'active-ib.bin').read_bytes();PARENT=MAN['derived']['active']['ib'][0];ROOT=MAN['derived']['root'];PARENT_PA=MAN['walks'][0]['pa']
REG=json.loads((RUN/'transport-002.json').read_text())['response']['FullOutput']
CHILD1=0x1b0bb1000;CHILD2=0x1ad1b9000
def h7(op,n):return 0x70000000|(op<<16)|n|((1^(n.bit_count()&1))<<15)|((1^(op.bit_count()&1))<<23)
def bwords(w):return struct.pack('<%dI'%len(w),*w)
def ib_fixture(words,calls=(),bad=False):
    seq=[]
    for va,n in calls:seq += [h7(0x3f,3),va&0xffffffff,va>>32,n]
    remaining=words-len(seq);seq += [h7(0x10,remaining-1)]+[0]*(remaining-1)
    if bad:seq[0]=0
    return bwords(seq)
def page(pa,b):
    w=struct.unpack('<512Q',b);q=lambda x:f'{x>>32:08x}`{x&0xffffffff:08x}'
    return '\n'.join(f'#{pa+8*i:x} {q(w[i])} {q(w[i+1])}' for i in range(0,512,2))
def pfn(n):return f'PFN {n:08X} at address FFFF8C0000000000\nreference count 0002 used entry count 0000 WriteComb color 0 Priority 5\nrestore pte 00000038 containing page 123 Active P\n'
class Mock:
    def __init__(self,change=None,top=TOP,c1=None,c2=None):
        self.commands=[];self.change=change;self.pages={p['pa']:(RUN/f"page-{p['pa']:x}.bin").read_bytes() for p in MAN['pages']}
        bp=bytearray(self.pages[PARENT_PA]);bp[:len(top)]=top;self.pages[PARENT_PA]=bytes(bp)
        for pa,blob,n in [(CHILD1,c1,0x1c9),(CHILD2,c2,0x2c9)]:
            raw=blob if blob is not None else ib_fixture(n);self.pages[pa]=raw+bytes(4096-len(raw))
    def call(self,c,left):
        self.commands.append(c);txt=''
        if c.startswith('r '):txt=REG
        elif c.startswith('!pfn '):txt=pfn(int(c.split()[1],16))
        elif c.startswith('!dq '):pa=int(c.split()[2],16);txt='0: kd> kd> '+page(pa,self.pages[pa])
        v={'AdapterStatus':'ok','Status':{'Verdict':'ok','EffectiveState':'break','BootId':1},'FullOutput':txt,'Sender':{'BootId':1,'State':'acknowledged','TargetState':'break','ExitCode':0,'Consumed':True,'Ack':'__KD_ACK_mock_END__'}}
        if self.change:self.change(c,v)
        return v
class Tests(unittest.TestCase):
    def run_broker(self,tr=None,maxpages=12,seconds=25,precreate=None):
        tmp=tempfile.TemporaryDirectory(dir=HERE);self.addCleanup(tmp.cleanup);out=Path(tmp.name);tr=tr or Mock();b=m.Broker(tr,out,1,seconds,maxpages)
        if precreate:(out/precreate).write_bytes(b'KEEP')
        rc=b.run(SRC['H'],SRC['gpuring'],SRC['mmu-readback'],EPOCH);return rc,b,tr,out
    def test_real_hang4_plan(self):
        p=d1.plan_children(TOP,PARENT,ROOT);self.assertEqual(p['top_packet_count'],108);self.assertEqual(len(p['all_calls']),9);self.assertEqual(p['unique_count'],8);self.assertEqual([(c['va'],c['words']) for c in p['children']],[(0x2900200000,0x1c9),(0x29002c0000,0x2c9)]);self.assertFalse(p['command_tree_complete']);self.assertEqual(p['other_external_work_packets_not_followed'],[{'parent_word':0x9b,'opcode':0x50,'count':5,'followed':False}])
    def test_full_capture_two_synthetic_children(self):
        rc,b,tr,out=self.run_broker();self.assertEqual(rc,0);self.assertEqual(b.man['status'],'optional_aborted');self.assertEqual(b.man['controls']['status'],'optional_aborted');self.assertIn('wait/prefix absent or ambiguous',b.man['controls']['reason']);self.assertEqual(b.man['depth1']['status'],'completed');self.assertEqual(len(b.cache),6);self.assertEqual(len(tr.commands),14)
        for i,n in [(1,0x1c9),(2,0x2c9)]:
            child=b.man['depth1']['children'][i-1];raw=(out/f'child-{i:02}-ib.bin').read_bytes();self.assertEqual(len(raw),n*4);self.assertEqual(child['sha256'],m.sha(raw));self.assertTrue(child['data_complete']);self.assertEqual(json.loads((out/f'child-{i:02}.json').read_text())['status'],'captured')
    def test_exact_repeat_deduplicated_and_order_preserved(self):
        w=list(struct.unpack('<295I',TOP));w[0x25:0x28]=w[7:10];p=d1.plan_children(bwords(w),PARENT,ROOT)
        self.assertEqual(p['unique_count'],7);self.assertEqual(p['children'][0]['occurrences'],[6,0x24]);self.assertEqual(p['children'][1]['va'],0x2900320010)
    def test_fake_pointer_in_nop_payload_not_scanned(self):
        va1,va2=0x2900200000,0x29002c0000;w=[h7(0x10,4),h7(0x3f,3),0xdead0000,0x29,1,h7(0x3f,3),va1&0xffffffff,va1>>32,4,h7(0x3f,3),va2&0xffffffff,va2>>32,4]
        p=d1.plan_children(bwords(w),{'va':PARENT['va'],'words':len(w)},ROOT);self.assertEqual(len(p['all_calls']),2)
    def test_full_tail_checked_before_children(self):
        w=list(struct.unpack('<295I',TOP));w[-2]=h7(0x7f,1);rc,b,tr,out=self.run_broker(Mock(top=bwords(w)));self.assertEqual(rc,0);self.assertEqual(b.man['depth1']['status'],'optional_aborted');self.assertFalse(any(c==f'!pfn {CHILD1>>12:x}' for c in tr.commands));self.assertEqual(len(tr.commands),10)
    def test_invalid_type7_parity(self):
        w=list(struct.unpack('<295I',TOP));w[0x125]^=0x8000
        with self.assertRaises(d1.Depth1Error):d1.plan_children(bwords(w),PARENT,ROOT)
    def test_type4_parity_and_zero_count(self):
        for change in [0x80,1]:
            w=list(struct.unpack('<295I',TOP));w[0xa]^=change
            with self.assertRaises(d1.Depth1Error):d1.plan_children(bwords(w),PARENT,ROOT)
    def test_truncated_packet(self):
        with self.assertRaises(d1.Depth1Error):d1.parse_pm4(TOP[:-4])
    def test_unknown_packet_type(self):
        with self.assertRaises(d1.Depth1Error):d1.parse_pm4(struct.pack('<I',0x20000000))
    def test_bad_ib_payload_count(self):
        w=list(struct.unpack('<295I',TOP));w[6]=h7(0x3f,2)
        with self.assertRaises(d1.Depth1Error):d1.plan_children(bwords(w),PARENT,ROOT)
    def test_all_reference_ranges_validated_before_limit(self):
        w=list(struct.unpack('<295I',TOP));w[0xcf+3]=0x401
        with self.assertRaises(d1.Depth1Error):d1.plan_children(bwords(w),PARENT,ROOT)
    def test_conflicting_length_even_unselected(self):
        w=list(struct.unpack('<295I',TOP));w[0xb1+3]=0x80
        with self.assertRaisesRegex(d1.Depth1Error,'conflicting'):d1.plan_children(bwords(w),PARENT,ROOT)
    def test_parent_overlap_and_direct_cycle(self):
        for va in [PARENT['va'],PARENT['va']+4,PARENT['va']-4]:
            with self.subTest(va=va),self.assertRaises(d1.Depth1Error):d1.validate_child(va,4,PARENT)
    def test_va_alignment_count_overflow(self):
        for va,n in [(0x2900200001,1),(1<<39,1),((1<<39)-4,2),(0x2900200000,0),(0x2900200000,0x401)]:
            with self.subTest(va=va,n=n),self.assertRaises(d1.Depth1Error):d1.validate_child(va,n,PARENT)
    def test_two_page_child_allowed_within_count_bound(self):
        d1.validate_child(0x2900200ff0,0x400,PARENT)
    def test_depth2_recorded_not_followed(self):
        tr=Mock(c1=ib_fixture(0x1c9,[(0x2900e00000,16)]));rc,b,tr,out=self.run_broker(tr);self.assertEqual(rc,0);deeper=b.man['depth1']['children'][0]['deeper_calls'];self.assertEqual(deeper[0]['depth'],2);self.assertFalse(deeper[0]['followed']);self.assertEqual(len(tr.commands),14)
    def test_child_malformed_raw_kept_and_second_captured(self):
        rc,b,tr,out=self.run_broker(Mock(c1=ib_fixture(0x1c9,bad=True)));self.assertEqual(rc,0);self.assertEqual(b.man['depth1']['status'],'completed_with_decode_findings');self.assertEqual(b.man['depth1']['children'][0]['decode_status'],'malformed_or_unsupported');self.assertTrue((out/'child-02-ib.bin').exists())
    def test_deeper_self_cycle_rejected_after_raw_capture(self):
        rc,b,tr,out=self.run_broker(Mock(c1=ib_fixture(0x1c9,[(0x2900200000,0x1c9)])));self.assertEqual(rc,0);self.assertEqual(b.man['status'],'optional_aborted');self.assertTrue((out/'child-01-ib.bin').exists());self.assertFalse((out/'child-02-ib.bin').exists());self.assertEqual(b.man['depth1']['children'][1]['status'],'not_started')
    def test_deeper_mutual_cycle_rejected(self):
        tr=Mock(c1=ib_fixture(0x1c9,[(0x29002c0000,0x2c9)]),c2=ib_fixture(0x2c9,[(0x2900200000,0x1c9)]));rc,b,tr,out=self.run_broker(tr);self.assertEqual(rc,0);self.assertEqual(b.man['status'],'optional_aborted');self.assertTrue(all(c['data_complete'] for c in b.man['depth1']['children']))
    def test_deeper_parent_overlap_rejected(self):
        rc,b,tr,out=self.run_broker(Mock(c1=ib_fixture(0x1c9,[(PARENT['va'],PARENT['words'])])));self.assertEqual(rc,0);self.assertEqual(b.man['status'],'optional_aborted')
    def test_new_child_nonram_no_dq(self):
        def f(c,v):
            if c==f'!pfn {CHILD1>>12:x}':v['FullOutput']='invalid PFN'
        rc,b,tr,out=self.run_broker(Mock(f));self.assertEqual(rc,0);self.assertEqual(b.man['depth1']['children'][0]['captured_bytes'],0);self.assertFalse(any(c.startswith(f'!dq [wc] {CHILD1:x}') for c in tr.commands))
    def crossing(self,hold=False):
        w=list(struct.unpack('<295I',TOP));w[7]=0x200ff0;tr=Mock(top=bwords(w));l3=bytearray(tr.pages[0x1b090a000]);struct.pack_into('<2Q',l3,0,0x200443,0x201443);tr.pages[0x1b090a000]=bytes(l3);tr.pages[0x200000]=b'A'*4096
        def f(c,v):
            if c=='!pfn 201':
                if hold:v['AdapterStatus']='hold'
                else:v['FullOutput']='invalid PFN'
        tr.change=f;return tr
    def test_partial_child_saved_on_safe_abort(self):
        rc,b,tr,out=self.run_broker(self.crossing());self.assertEqual(rc,0);c=b.man['depth1']['children'][0];self.assertEqual(c['captured_bytes'],16);self.assertEqual((out/c['partial_file']).read_bytes(),b'A'*16);self.assertEqual(c['partial_sha256'],m.sha(b'A'*16));self.assertFalse(c['data_complete'])
    def test_partial_child_saved_but_pending_holds(self):
        rc,b,tr,out=self.run_broker(self.crossing(True));self.assertEqual(rc,2);self.assertEqual(b.man['depth1']['status'],'hold');self.assertEqual(tr.commands[-1],'!pfn 201');self.assertEqual(b.man['depth1']['children'][0]['captured_bytes'],16)
    def test_child_files_exclusive(self):
        rc,b,tr,out=self.run_broker(precreate='child-01-ib.bin');self.assertEqual(rc,2);self.assertEqual((out/'child-01-ib.bin').read_bytes(),b'KEEP');self.assertFalse((out/'child-02-ib.bin').exists())
    def test_child_metadata_write_failure_holds(self):
        original=Path.open
        def op(p,*a,**kw):
            if p.name=='child-01.json':raise OSError('mock child metadata disk full')
            return original(p,*a,**kw)
        with patch.object(Path,'open',op):rc,b,tr,out=self.run_broker()
        self.assertEqual(rc,2);self.assertFalse((out/'child-02-ib.bin').exists())
    def test_page_cap_applies_across_parent_and_children(self):
        rc,b,tr,out=self.run_broker(maxpages=5);self.assertEqual(rc,0);self.assertEqual(len(b.cache),5);self.assertTrue(b.man['depth1']['children'][0]['data_complete']);self.assertEqual(b.man['depth1']['children'][1]['status'],'optional_aborted')
    def test_budget_before_children_safe_abort(self):
        tr=Mock();original=m.Broker.capture_depth1
        def capture(b,*a):b.deadline=m.time.monotonic()+3;return original(b,*a)
        with patch.object(m.Broker,'capture_depth1',capture):rc,b,tr,out=self.run_broker(tr)
        self.assertEqual(rc,0);self.assertEqual(b.man['depth1']['children'][0]['status'],'optional_aborted');self.assertEqual(len(tr.commands),10)
    def test_engine_and_existing_functions_unchanged(self):
        old=ast.parse((HERE.parent/'HANG4/capture_ib_ram.py').read_text());new=ast.parse((HERE/'capture_ib_ram.py').read_text())
        def collect(t):
            out={}
            for n in t.body:
                if isinstance(n,ast.FunctionDef):out[n.name]=ast.dump(n,include_attributes=False)
                if isinstance(n,ast.ClassDef):
                    for f in n.body:
                        if isinstance(f,ast.FunctionDef):out[n.name+'.'+f.name]=ast.dump(f,include_attributes=False)
            return out
        a,b=collect(old),collect(new)
        for name,value in a.items():
            if name!='Broker.run':self.assertEqual(value,b[name],name)
        for name in ['transport.ps1','ring_selector.py']:self.assertEqual((HERE/name).read_bytes(),(HERE.parent/'HANG4'/name).read_bytes())
    def test_smmu_path_uses_same_child_extension(self):
        e=copy.deepcopy(EPOCH);e.update(StopKind='SMMU',ContextAddress='0xffff800000001000',StopPC=hex(int(e['ModuleBase'],16)+0x3bac));v={**SRC,'memstore':struct.pack('<3I',0xc0d,0,0xc0c),'faultinfo':bytes(80)};f=bytearray(v['faultinfo']);struct.pack_into('<I',f,0,0x402);struct.pack_into('<Q',f,0x28,ROOT);v['faultinfo']=bytes(f);e['sha256'].update({k:m.sha(v[k]) for k in ['memstore','faultinfo']})
        tr=Mock();reg=f"pc={int(e['StopPC'],16):x}\nx21={int(e['ContextAddress'],16):x}\n$t18={int(e['HAddress'],16):x}\n";orig=tr.call
        def call(c,left):
            x=orig(c,left)
            if c=='r pc; r x21; r $t18':x['FullOutput']=reg
            return x
        tr.call=call
        with tempfile.TemporaryDirectory(dir=HERE) as td:
            b=m.Broker(tr,Path(td),1);rc=b.run(v['H'],v['gpuring'],v['mmu-readback'],e,memstore=v['memstore'],faultinfo=v['faultinfo']);self.assertEqual(rc,0);self.assertEqual(b.man['depth1']['selected_count'],2)
if __name__=='__main__':unittest.main(verbosity=2)
