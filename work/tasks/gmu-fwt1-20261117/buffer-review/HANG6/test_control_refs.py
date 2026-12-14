from pathlib import Path
import sys,json,struct,copy,tempfile,unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parent))
import capture_ib_ram as m
import control_refs as c
R=m.REPO/'work/runs/hang5-20261118-walk';M=json.loads((R/'manifest.json').read_text());TOP=(R/'active-ib.bin').read_bytes();CH=(R/'child-01-ib.bin').read_bytes();P=M['derived']['active']['ib'][0];C=M['depth1']['children'][0];ROOT=M['derived']['root']
def modify(b,i,v):
    a=bytearray(b);struct.pack_into('<I',a,i*4,v);return bytes(a)
class Tests(unittest.TestCase):
    def plan(self,top=TOP,ch=CH):return c.plan_controls(top,ch,P,C,ROOT)
    def test_real_plan(self):
        p=self.plan();self.assertEqual([(x['va'],x['bytes']) for x in p['targets']],[(0x2900000008,4),(0x2900110000,768)]);self.assertTrue(p['targets'][1]['body_zero'])
    def test_zero_body_is_metadata(self):self.assertFalse(self.plan()['targets'][1]['body_followed'])
    def test_tail_parity(self):
        with self.assertRaises(c.Depth1Error):self.plan(ch=modify(CH,452,0))
    def test_reserved(self):
        with self.assertRaises(c.Depth1Error):self.plan(ch=modify(CH,453,1))
    def test_reference_mismatch(self):
        with self.assertRaises(c.Depth1Error):self.plan(ch=modify(CH,456,7))
    def test_event_flags(self):
        with self.assertRaises(c.Depth1Error):self.plan(ch=modify(CH,441,0x8000001c))
    def test_prefix_caps(self):
        for i,v in [(156,0),(156,9),(159,0),(159,1024),(158,128)]:
            with self.subTest(i=i,v=v),self.assertRaises(c.Depth1Error):self.plan(top=modify(TOP,i,v))
    def test_two_page_bound(self):
        with self.assertRaises(c.Depth1Error):c.bounds(0x2900000ffc,4096+4)
    def test_full_tail_parsed(self):
        with self.assertRaises(c.Depth1Error):self.plan(ch=modify(CH,451,0))
    def test_ambiguous_wait(self):
        ch=CH+CH[452*4:];meta=copy.deepcopy(C);meta['bytes']=len(ch)
        with self.assertRaises(c.Depth1Error):c.plan_controls(TOP,ch,P,meta,ROOT)
    def test_ambiguous_prefix(self):
        top=TOP+TOP[155*4:161*4];parent={**P,'words':len(top)//4}
        with self.assertRaises(c.Depth1Error):c.plan_controls(top,CH,parent,C,ROOT)
    def fake(self):
        class B:
            translate=lambda s,r,va:va
            def page(s,pa):
                s.man['walks'].append({'va':pa});return bytes(4096)
        b=B();b.out=Path(self.tmp.name);b.man={'active_ib':{'sha256':c.digest(TOP)},'depth1':{'children':[copy.deepcopy(C)]},'walks':[]}
        (b.out/'active-ib.bin').write_bytes(TOP);(b.out/C['file']).write_bytes(CH);return b
    def setUp(self):self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
    def test_capture_exact_and_exclusive(self):
        b=self.fake();c.capture_controls(b,ROOT,P,m.Abort,m.Hold);self.assertEqual((b.out/'control-wait.bin').stat().st_size,4);self.assertEqual((b.out/'control-prefix.bin').stat().st_size,768);self.assertFalse(b.man['controls']['targets'][0]['condition_at_capture'])
        with self.assertRaises(FileExistsError):c.capture_controls(b,ROOT,P,m.Abort,m.Hold)
    def test_source_hash_before_reads(self):
        b=self.fake();b.man['depth1']['children'][0]['sha256']='0'*64
        with self.assertRaises(m.Abort):c.capture_controls(b,ROOT,P,m.Abort,m.Hold)
        self.assertEqual(b.man['walks'],[])
    def test_optional_abort_persisted(self):
        b=self.fake();b.translate=lambda *a:(_ for _ in ()).throw(m.Abort('invalid PTE'))
        with self.assertRaises(m.Abort):c.capture_controls(b,ROOT,P,m.Abort,m.Hold)
        self.assertEqual(json.loads((b.out/'control-wait.json').read_text())['status'],'optional_aborted')
    def test_pending_propagates(self):
        b=self.fake();b.translate=lambda *a:(_ for _ in ()).throw(m.Hold('pending'))
        with self.assertRaises(m.Hold):c.capture_controls(b,ROOT,P,m.Abort,m.Hold)
        self.assertEqual(b.man['controls']['status'],'hold')
    def test_write_error_propagates(self):
        b=self.fake()
        with patch.object(Path,'open',side_effect=OSError('disk')):
            with self.assertRaises(OSError):c.capture_controls(b,ROOT,P,m.Abort,m.Hold)
    def test_real_source_full_mock_broker_nine_pages_twenty_calls(self):
        import test_capture_ib_ram as old
        pages={p['pa']:(R/f"page-{p['pa']:x}.bin").read_bytes() for p in M['pages']}
        l3=bytearray(4096);struct.pack_into('<Q',l3,0,0x00400001f0000c6b);struct.pack_into('<Q',l3,0x110*8,0x00400001f0001c6b)
        pages[0x18b62d000]=bytes(l3);data=bytearray(4096);struct.pack_into('<I',data,8,6);pages[0x1f0000000]=bytes(data);pages[0x1f0001000]=bytes(4096)
        reg=json.loads((R/'transport-002.json').read_text())['response']['FullOutput'];calls=[]
        class T:
            def call(s,cmd,left):
                calls.append(cmd);text=reg if cmd.startswith('r ') else old.pfn(int(cmd.split()[1],16)) if cmd.startswith('!pfn ') else old.page(int(cmd.split()[2],16),pages[int(cmd.split()[2],16)]) if cmd.startswith('!dq ') else ''
                return {'AdapterStatus':'ok','Status':{'Verdict':'ok','EffectiveState':'break','BootId':1},'FullOutput':text,'Sender':{'BootId':1,'State':'acknowledged','TargetState':'break','ExitCode':0,'Consumed':True,'Ack':'__KD_ACK_mock_END__'}}
        b=m.Broker(T(),Path(self.tmp.name),1);epoch=json.loads((R/'source-epoch.json').read_text());src=[(R/f'source-{n}.bin').read_bytes() for n in ['H','gpuring','mmu-readback']]
        rc=b.run(*src,epoch);self.assertEqual(rc,0);self.assertEqual(b.man['status'],'completed');self.assertEqual(len(calls),20);self.assertEqual(len(b.cache),9);self.assertTrue(b.man['controls']['targets'][0]['condition_at_capture'])
if __name__=='__main__':unittest.main(verbosity=2)
