"""Saved H6 fixtures + synthetic size table/data and mocked transport only."""
from pathlib import Path
from depth1 import parse_pm4
import json,struct,sys,tempfile,copy,unittest,ast,hashlib
from unittest.mock import patch
HERE=Path(__file__).resolve().parent;sys.path.insert(0,str(HERE))
import capture_ib_ram as m
import prefix_sizes as s
R=m.REPO/'work/runs/hang6-20261118-walk';M=json.loads((R/'manifest.json').read_text());E=json.loads((R/'source-epoch.json').read_text());SRC={n:(R/f'source-{n}.bin').read_bytes() for n in ['H','gpuring','mmu-readback']};TOP=(R/'active-ib.bin').read_bytes();PRE=(R/'control-prefix.bin').read_bytes();P=M['derived']['active']['ib'][0];ROOT=M['derived']['root'];REG=json.loads((R/'transport-002.json').read_text())['response']['FullOutput'];SIZE_TABLE=0x17b075000;SIZE_DATA=0x100000000
def mod(b,i,v):
    a=bytearray(b);struct.pack_into('<I',a,i*4,v);return bytes(a)
def h7(op,n):return 0x70000000|(op<<16)|n|((1^(n.bit_count()&1))<<15)|((1^(op.bit_count()&1))<<23)
def dump(pa,b):
    w=struct.unpack('<512Q',b);hx=lambda x:f'{x>>32:08x}`{x&0xffffffff:08x}'
    return '\n'.join(f'#{pa+8*i:x} {hx(w[i])} {hx(w[i+1])}' for i in range(0,512,2))
def pfn(n):return f'PFN {n:08X} at address FFFF8C0000000000\nreference count 0002 used entry count 0000 WriteComb color 0 Priority 5\nrestore pte 00000038 containing page 123 Active P\n'
class Mock:
    def __init__(self,change=None,top=TOP,prefix=PRE):
        self.commands=[];self.change=change;self.pages={p['pa']:(R/f"page-{p['pa']:x}.bin").read_bytes() for p in M['pages']}
        for va,blob in [(P['va'],top),(0x2900110000,prefix)]:
            pa=next(w['pa'] for w in M['walks'] if w['va']==va);a=bytearray(self.pages[pa&~4095]);a[pa&4095:(pa&4095)+len(blob)]=blob;self.pages[pa&~4095]=bytes(a)
        t=bytearray(4096);struct.pack_into('<Q',t,0xe8*8,SIZE_DATA|0x0040000000000c6b);self.pages[SIZE_TABLE]=bytes(t)
        d=bytearray(4096);struct.pack_into('<6I',d,0x800,1,2,3,4,5,6);self.pages[SIZE_DATA]=bytes(d)
    def call(self,c,left):
        self.commands.append(c);text=''
        if c.startswith('r '):text=REG
        elif c.startswith('!pfn '):text=pfn(int(c.split()[1],16))
        elif c.startswith('!dq '):pa=int(c.split()[2],16);text=dump(pa,self.pages[pa])
        v={'AdapterStatus':'ok','Status':{'Verdict':'ok','EffectiveState':'break','BootId':1},'FullOutput':text,'Sender':{'BootId':1,'State':'acknowledged','TargetState':'break','ExitCode':0,'Consumed':True,'Ack':'__KD_ACK_mock_END__'}}
        if self.change:self.change(c,v)
        return v
class Tests(unittest.TestCase):
    def prefix(self,top=TOP):return s.plan_prefix(top,P,ROOT)['targets'][0]
    def sizes(self,prefix=PRE):return s.plan_sizes(prefix,self.prefix(),P,ROOT)
    def broker(self,tr=None,cap=12,seconds=25,precreate=None):
        tmp=tempfile.TemporaryDirectory(dir=HERE);self.addCleanup(tmp.cleanup);out=Path(tmp.name);b=m.Broker(tr or Mock(),out,1,seconds,cap)
        if precreate:(out/precreate).write_bytes(b'KEEP')
        rc=b.run(SRC['H'],SRC['gpuring'],SRC['mmu-readback'],E);return rc,b,out
    def test_real_source_plans(self):
        p=self.prefix();self.assertEqual((p['va'],p['bytes']),(0x2900110000,768));z=self.sizes();self.assertEqual((z['va'],z['bytes']),(0x2900ce8800,24));self.assertTrue(all(not x['third_pair_followed'] for x in z['sources']))
    def test_full_happy_8pages_18calls(self):
        tr=Mock();rc,b,out=self.broker(tr);self.assertEqual(rc,0);self.assertEqual(b.man['status'],'completed');self.assertEqual((len(b.cache),len(tr.commands)),(8,18));self.assertNotIn('depth1',b.man);self.assertNotIn('controls',b.man);self.assertEqual(b.man['prefix_sizes']['targets'][1]['raw_dwords'],[1,2,3,4,5,6]);self.assertFalse(b.man['prefix_sizes']['targets'][1]['completion_inferred']);self.assertEqual(len((out/'control-sizes.bin').read_bytes()),24)
    def test_parent_tail_invalid(self):
        with self.assertRaises(s.Depth1Error):self.prefix(mod(TOP,parse_pm4(TOP,True)[-1]['word'],0))
    def test_ambiguous_startbin(self):
        t=TOP+TOP[155*4:161*4]
        with self.assertRaises(s.Depth1Error):s.plan_prefix(t,{**P,'words':len(t)//4},ROOT)
    def test_startbin_class(self):
        for i,v in [(156,0),(156,7),(159,31),(160,1),(158,128),(157,P['va']&0xffffffff)]:
            with self.subTest(i=i,v=v),self.assertRaises(s.Depth1Error):self.prefix(mod(TOP,i,v))
    def test_prefix_full_last_slot_tail(self):
        with self.assertRaises(s.Depth1Error):self.sizes(mod(PRE,5*32+29,0))
    def test_missing_2f(self):
        with self.assertRaises(s.Depth1Error):self.sizes(mod(PRE,2,h7(0x10,7)))
    def test_ambiguous_2f(self):
        b=bytearray(PRE);b[10*4:18*4]=PRE[2*4:10*4]
        with self.assertRaises(s.Depth1Error):self.sizes(b)
    def test_2f_class_and_contiguity(self):
        for i,v in [(3,0),(35,0x10001),(38,0xce8800),(38,0xce8808),(39,128),(6,0xce8802)]:
            with self.subTest(i=i,v=v),self.assertRaises(s.Depth1Error):self.sizes(mod(PRE,i,v))
    def test_size_overlap_prefix(self):
        b=PRE
        for slot in range(6):b=mod(b,slot*32+6,0x110000+slot*4)
        with self.assertRaises(s.Depth1Error):self.sizes(b)
    def test_no_child_or_wait_follow(self):
        tr=Mock();rc,b,o=self.broker(tr);self.assertFalse((o/'child-01-ib.bin').exists());self.assertFalse((o/'control-wait.bin').exists());self.assertFalse(any('192327' in c for c in tr.commands))
    def test_nonRAM_no_physical_read(self):
        def change(c,v):
            if c==f'!pfn {SIZE_DATA>>12:x}':v['FullOutput']=v['FullOutput'].replace('Active','Standby')
        tr=Mock(change);rc,b,o=self.broker(tr);self.assertEqual(rc,0);self.assertEqual(b.man['status'],'optional_aborted');self.assertNotIn(f'!dq [wc] {SIZE_DATA:x} L200',tr.commands)
    def test_malformed_pfn_no_read(self):
        def change(c,v):
            if c==f'!pfn {SIZE_DATA>>12:x}':v['FullOutput']='unknown'
        tr=Mock(change);rc,b,o=self.broker(tr);self.assertEqual(b.man['status'],'optional_aborted');self.assertNotIn(f'!dq [wc] {SIZE_DATA:x} L200',tr.commands)
    def test_address_gap_safe_abort(self):
        def change(c,v):
            if c==f'!dq [wc] {SIZE_DATA:x} L200':v['FullOutput']=v['FullOutput'].replace(f'#{SIZE_DATA+16:x}',f'#{SIZE_DATA+24:x}',1)
        rc,b,o=self.broker(Mock(change));self.assertEqual(rc,0);self.assertEqual(b.man['status'],'optional_aborted')
    def test_pending_hold(self):
        def change(c,v):
            if c==f'!pfn {SIZE_DATA>>12:x}':v['AdapterStatus']='pending'
        rc,b,o=self.broker(Mock(change));self.assertEqual(rc,2);self.assertIn('unsafe',b.man['status'])
    def test_staleboot_hold(self):
        def change(c,v):v['Status']['BootId']=2
        rc,b,o=self.broker(Mock(change));self.assertEqual(rc,2)
    def test_pagebudget_optional_abort(self):
        rc,b,o=self.broker(cap=7);self.assertEqual(rc,0);self.assertEqual(b.man['status'],'optional_aborted');self.assertEqual(len(b.cache),7)
    def test_timebudget_no_newcommand(self):
        tr=Mock();rc,b,o=self.broker(tr,seconds=0);self.assertEqual(len(tr.commands),0);self.assertEqual(rc,0)
    def test_persistence_failure_hold(self):
        rc,b,o=self.broker(precreate='control-sizes.bin');self.assertEqual(rc,2);self.assertEqual((o/'control-sizes.bin').read_bytes(),b'KEEP')
    def test_crosspage_partial_saved_before_invalid_next_leaf(self):
        prefix=PRE
        for slot in range(6):prefix=mod(prefix,slot*32+6,0xce8ff0+slot*4)
        rc,b,o=self.broker(Mock(prefix=prefix));self.assertEqual(rc,0);self.assertEqual(b.man['status'],'optional_aborted');t=b.man['prefix_sizes']['targets'][1];self.assertEqual(t['captured_bytes'],16);self.assertEqual(len((o/t['partial_file']).read_bytes()),16);self.assertEqual(t['partial_sha256'],m.sha((o/t['partial_file']).read_bytes()));self.assertFalse(t.get('data_complete',False))
    def test_engine_adapter_invariants(self):
        old=HERE.parent/'HANG6'
        funcs=lambda p:{n.name:ast.dump(n,include_attributes=False) for n in ast.walk(ast.parse(p.read_text())) if isinstance(n,ast.FunctionDef)}
        a,z=funcs(old/'capture_ib_ram.py'),funcs(HERE/'capture_ib_ram.py');self.assertEqual([k for k in a if a[k]!=z[k]],['run'])
        for n in ['transport.ps1','ring_selector.py','depth1.py']:self.assertEqual((old/n).read_bytes(),(HERE/n).read_bytes())
if __name__=='__main__':unittest.main(verbosity=2)
