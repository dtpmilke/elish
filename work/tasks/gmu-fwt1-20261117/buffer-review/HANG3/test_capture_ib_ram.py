"""Versioned SMMU broker tests. Saved real HANG2 fault + adjusted HANG1 RAM, no live KD."""
import importlib.util,json,re,struct,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
spec=importlib.util.spec_from_file_location('smmu_broker',Path(__file__).with_name('capture_ib_ram.py'));m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
RUN=m.REPO/'work/runs';log=(RUN/'hang2-20261118-kd.log').read_text(errors='replace')
tail=log[log.rfind('\n0: kd> [FWT2-SMMU-CAPTURE]\n'):]
rows=re.findall(r'(?m)^[0-9a-f]{8}`[0-9a-f]{8}\s+([0-9a-f]{8}`[0-9a-f]{8})\s+([0-9a-f]{8}`[0-9a-f]{8})\s*$',tail)
REAL_FAULT=struct.pack('<10Q',*[m.hx(x) for row in rows[:5] for x in row])
REG=m.parse_regs(tail);BASE=REG['pc']-0x3bac
H=(RUN/'hang1-20261118-H.bin').read_bytes();RING=(RUN/'hang1-20261118-gpuring.bin').read_bytes();RB=(RUN/'hang1-20261118-mmu-readback.bin').read_bytes()
MS=struct.pack('<3I',0x12,0,0x11)
F=bytearray(REAL_FAULT);struct.pack_into('<Q',F,0x28,struct.unpack_from('<Q',RB)[0]);F=bytes(F)
SRC=[H,RING,RB,MS,F]
EPOCH={'tag':'offline-synthetic-hang3','BootId':7,'StopKind':'SMMU','HAddress':hex(REG['$t18']),'ContextAddress':hex(REG['x21']),'ModuleBase':hex(BASE),'StopPC':hex(REG['pc']),'sha256':{n:m.sha(b) for n,b in zip(['H','gpuring','mmu-readback','memstore','faultinfo'],SRC)}}
REGTEXT='\n'.join(f'{k}={v:x}' for k,v in REG.items())+'\n'
def pt(entries):
    w=[0]*512
    for k,v in entries.items():w[k]=v
    return struct.pack('<512Q',*w)
PAGES={0x1e2454000:pt({0xa4:0x100003}),0x100000:pt({3:0x101003,4:0x102003}),0x101000:pt({0x1d0:0x200443,0x1d1:0x201443}),0x102000:pt({0:0x202443}),0x200000:b'A'*4096,0x201000:b'B'*4096,0x202000:b'C'*4096}
def page(pa,b):
    w=struct.unpack('<512Q',b);q=lambda x:f'{x>>32:08x}`{x&0xffffffff:08x}'
    return '\n'.join(f'#{pa+8*i:x} {q(w[i])} {q(w[i+1])}' for i in range(0,512,2))
class Mock:
    def __init__(self,change=None):self.commands=[];self.change=change
    def call(self,c,left):
        self.commands.append(c);text=''
        if c.startswith('r '):text='0: kd> kd> '+REGTEXT
        elif c.startswith('!pfn '):text=f"PFN {int(c.split()[1],16):08X} at address FFFF8C0000000000\nreference count 0002 used entry count 0000 WriteComb color 0 Priority 5\nrestore pte 00000038 containing page 123 Active P\n"
        elif c.startswith('!dq '):pa=int(c.split()[2],16);text='0: kd> kd> '+page(pa,PAGES[pa])
        v={'AdapterStatus':'ok','Status':{'Verdict':'ok','EffectiveState':'break','BootId':7},'FullOutput':text,'Sender':{'BootId':7,'State':'acknowledged','TargetState':'break','ExitCode':0,'Consumed':True,'Ack':'__KD_ACK_mock_END__'}}
        if self.change:self.change(c,v)
        return v
class Tests(unittest.TestCase):
    def broker(self,tr=None,src=SRC,epoch=EPOCH,previous=False):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup);out=Path(tmp.name);tr=tr or Mock();b=m.Broker(tr,out,7,25);rc=b.run(*src,epoch,previous);return rc,b,tr,out
    def test_real_fault_fixture(self):
        self.assertEqual(len(REAL_FAULT),80);self.assertEqual(struct.unpack_from('<Q',REAL_FAULT,8)[0],0x901260000);self.assertEqual(struct.unpack_from('<Q',REAL_FAULT,0x28)[0],0x16aaa1000);self.assertEqual(REG['pc'],0xfffff80149403bac);self.assertEqual(REG['x21'],0xffffcb0581c75aa0);self.assertEqual(REG['$t18'],0xffffcb0583fb4000)
    def test_adjusted_match_completes(self):
        rc,b,tr,out=self.broker();self.assertEqual(rc,0);self.assertEqual(b.man['status'],'completed');self.assertEqual((out/'active-ib.bin').read_bytes(),b'A'*4096+b'B'*0x214);self.assertEqual(len(b.cache),5)
        self.assertIn('r pc; r x21; r $t18',tr.commands);self.assertFalse(any('w21' in c for c in tr.commands))
    def test_real_fault_root_mismatch_aborts_before_pfn(self):
        rc,b,tr,_=self.broker(src=[*SRC[:4],REAL_FAULT]);self.assertEqual(rc,0);self.assertIn('fault TTBR0',b.man['reason']);self.assertFalse(any(c.startswith('!pfn') for c in tr.commands))
    def test_previous_uses_own_root(self):
        rc,b,tr,out=self.broker(previous=True);self.assertEqual(rc,0);self.assertEqual((out/'previous-ib.bin').read_bytes(),b'C'*0x578)
    def test_fences_from_memstore_not_smmu_gprs(self):
        d=m.derive(*SRC,REG,EPOCH);self.assertEqual(d['start'],0x12);self.assertEqual(d['completed'],0x11)
    def test_bad_memstore_size(self):
        rc,b,tr,_=self.broker(src=[*SRC[:3],MS[:8],F]);self.assertEqual(rc,0);self.assertFalse(any(c.startswith('!pfn') for c in tr.commands))
    def test_memstore_inconsistent(self):
        rc,b,tr,_=self.broker(src=[*SRC[:3],struct.pack('<3I',0x13,0,0x11),F]);self.assertEqual(rc,0);self.assertIn('one started',b.man['reason'])
    def test_faultinfo_size(self):
        rc,b,tr,_=self.broker(src=[*SRC[:4],F[:40]]);self.assertEqual(rc,0);self.assertFalse(any(c.startswith('!pfn') for c in tr.commands))
    def test_zero_fault(self):
        f=bytearray(F);struct.pack_into('<I',f,0,0);rc,b,tr,_=self.broker(src=[*SRC[:4],bytes(f)]);self.assertEqual(rc,0);self.assertFalse(any(c.startswith('!pfn') for c in tr.commands))
    def test_wrong_stop_kind(self):
        rc,b,tr,_=self.broker(epoch={**EPOCH,'StopKind':'HANG'});self.assertEqual(rc,0);self.assertFalse(tr.commands)
    def test_wrong_context_or_h_or_pc(self):
        for k in ['ContextAddress','HAddress','StopPC']:
            with self.subTest(k=k):
                rc,b,tr,_=self.broker(epoch={**EPOCH,k:'0x1234'});self.assertEqual(rc,0);self.assertFalse(any(c.startswith('!pfn') for c in tr.commands))
    def test_h_signature_liveness(self):
        for off in [0x78,0x7c]:
            h=bytearray(H);struct.pack_into('<I',h,off,0);rc,b,tr,_=self.broker(src=[bytes(h),*SRC[1:]]);self.assertEqual(rc,0);self.assertFalse(any(c.startswith('!pfn') for c in tr.commands))
    def test_stale_boot_hold(self):
        rc,b,tr,_=self.broker(epoch={**EPOCH,'BootId':8});self.assertEqual(rc,2);self.assertEqual(tr.commands,[''])
    def test_transport_pending(self):
        def f(c,v):
            if c.startswith('!pfn'):v['AdapterStatus']='hold'
        rc,b,tr,_=self.broker(Mock(f));self.assertEqual(rc,2);self.assertFalse(any(c.startswith('!dq') for c in tr.commands))
    def test_nonram_pfn(self):
        def f(c,v):
            if c.startswith('!pfn'):v['FullOutput']='not a valid PFN'
        rc,b,tr,_=self.broker(Mock(f));self.assertEqual(rc,0);self.assertFalse(any(c.startswith('!dq') for c in tr.commands))
    def test_bad_page_addresses(self):
        def f(c,v):
            if c.startswith('!dq'):v['FullOutput']=v['FullOutput'].replace('#1e2454010 ','#1e2454020 ')
        rc,b,tr,_=self.broker(Mock(f));self.assertEqual(rc,0);self.assertEqual(len(tr.commands),4)
    def test_disk_error_holds(self):
        original=m.dump_json
        def save(p,v):
            if p.name.startswith('transport-'):raise OSError('mock disk full')
            original(p,v)
        with patch.object(m,'dump_json',side_effect=save):rc,b,tr,_=self.broker()
        self.assertEqual(rc,2)
    def test_timeout_holds(self):
        class T(Mock):
            def call(self,c,left):raise m.Hold('mock pending timeout')
        self.assertEqual(self.broker(T())[0],2)
    def test_existing_pfns_flags_and_shape(self):
        for cache,flag in [('Cached','c'),('NonCached','uc'),('WriteComb','wc')]:
            text=f'PFN 7 at address FFFF800000000000\nreference count 2 used entry count 0 {cache} color 0\nrestore pte 0 containing page 123 Active'
            self.assertEqual(m.parse_pfn(text,7)['flag'],flag)
            with self.assertRaises(m.Abort):m.parse_pfn(text,8)
    def test_full_page_strict(self):
        text=page(0x1000,b'A'*4096);self.assertEqual(m.parse_page(text,0x1000),b'A'*4096)
        for bad in [text[:-40],text+'\n'+text.splitlines()[0],text.replace('#1010 ','#1020 ')]:
            with self.assertRaises(m.Abort):m.parse_page(bad,0x1000)
    def test_unknown_ring_shape(self):
        r=bytearray(RING);struct.pack_into('<I',r,0x31*4,0x707f0001);rc,b,tr,_=self.broker(src=[H,bytes(r),*SRC[2:]]);self.assertEqual(rc,0);self.assertFalse(any(c.startswith('!pfn') for c in tr.commands))
    def test_low_time_no_new_command(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup);tr=Mock();b=m.Broker(tr,Path(tmp.name),7,3)
        with self.assertRaises(m.Abort):b.command('!pfn 1')
        self.assertFalse(tr.commands)
    def test_no_far_guess_for_ib(self):
        f=bytearray(F);struct.pack_into('<Q',f,8,0xdead0000);d=m.derive(H,RING,RB,MS,bytes(f),REG,EPOCH);self.assertEqual(d['active']['ib'][0]['va'],0x29007d0000)
if __name__=='__main__':unittest.main(verbosity=2)
