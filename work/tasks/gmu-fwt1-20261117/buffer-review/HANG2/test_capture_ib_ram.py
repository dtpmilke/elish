"""All tests use local HANG1 and synthetic responses; no PowerShell/KD invocation."""
import importlib.util,json,struct,tempfile,unittest,subprocess,shutil
from pathlib import Path
from unittest.mock import patch
spec=importlib.util.spec_from_file_location('broker',Path(__file__).with_name('capture_ib_ram.py'));m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
RUN=m.REPO/'work/runs';TAG='hang1-20261118'
SRC=[(RUN/f'{TAG}-{n}.bin').read_bytes() for n in ['H','gpuring','mmu-readback']]
EPOCH={'tag':TAG,'BootId':7,'HAddress':'0xffffe58f34f70000','ModuleBase':'0xfffff80157f20000','StopPC':'0xfffff80157f3b798','sha256':{n:m.sha(b) for n,b in zip(['H','gpuring','mmu-readback'],SRC)}}
REG='pc=fffff80157f3b798\nx20=ffffe58f34f70000\nw21=00000012\nw22=00000011\n'
def pfn(n,cache='WriteComb',state='Active',refs='0002'):
    return f'PFN {n:08X} at address FFFF8C0000000000\n reference count {refs} used entry count 0000 {cache} color 0 Priority 5\n restore pte 00000038 containing page 123 {state} P\n'
def page(pa,data):
    w=struct.unpack('<512Q',data)
    q=lambda n:f'{n>>32:08x}`{n&0xffffffff:08x}'
    return '\n'.join(f'#{pa+i*8:x} {q(w[i])} {q(w[i+1])}' for i in range(0,512,2))
def pt(entries):
    a=[0]*512
    for i,v in entries.items():a[i]=v
    return struct.pack('<512Q',*a)
PAGES={0x1e2454000:pt({0xa4:0x100003}),0x100000:pt({3:0x101003,4:0x102003}),0x101000:pt({0x1d0:0x200443,0x1d1:0x201443}),0x102000:pt({0:0x202443}),0x200000:b'A'*4096,0x201000:b'B'*4096,0x202000:b'C'*4096}
class Mock:
    def __init__(self,change=None):self.commands=[];self.change=change
    def call(self,cmd,remaining):
        self.commands.append(cmd);text=''
        if cmd.startswith('r '):text=REG
        elif cmd.startswith('!pfn '):text=pfn(int(cmd.split()[1],16))
        elif cmd.startswith('!dq '):pa=int(cmd.split()[2],16);text=page(pa,PAGES[pa])
        s={'Verdict':'ok','EffectiveState':'break','BootId':7}
        v={'AdapterStatus':'ok','Status':s,'FullOutput':text,'Sender':{'BootId':7,'State':'acknowledged','TargetState':'break','ExitCode':0,'Consumed':True,'Ack':'__KD_ACK_test_END__'}}
        if self.change:self.change(cmd,v)
        return v
class Tests(unittest.TestCase):
    def run_broker(self,mock=None,src=SRC,epoch=EPOCH,previous=False,max_pages=12):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup);out=Path(tmp.name);tr=mock or Mock();b=m.Broker(tr,out,7,25,max_pages)
        rc=b.run(*src,epoch,previous);return rc,b,tr,out
    def test_hang1_derive(self):
        d=m.derive(*SRC,m.parse_regs(REG),EPOCH);self.assertEqual(d['root'],0x1e2454000);self.assertEqual(d['active']['ib'][0],{'va':0x29007d0000,'words':0x485})
    def test_complete_two_ib_pages(self):
        rc,b,tr,out=self.run_broker();self.assertEqual(rc,0);self.assertEqual(b.man['status'],'completed');self.assertEqual((out/'active-ib.bin').read_bytes(),b'A'*4096+b'B'*0x214);self.assertEqual(len(b.cache),5)
        for i,c in enumerate(tr.commands):
            if c.startswith('!dq '):self.assertEqual(tr.commands[i-1],f"!pfn {int(c.split()[2],16)>>12:x}")
    def test_previous_optional(self):
        rc,b,tr,out=self.run_broker(previous=True);self.assertEqual(rc,0);self.assertEqual(len(b.cache),7);self.assertEqual((out/'previous-ib.bin').read_bytes(),b'C'*0x578)
    def test_nonram_aborts_before_physical_read(self):
        def f(c,v):
            if c.startswith('!pfn'):v['FullOutput']='not a valid PFN'
        rc,b,tr,_=self.run_broker(Mock(f));self.assertEqual(rc,0);self.assertEqual(b.man['status'],'optional_aborted');self.assertFalse(any(c.startswith('!dq') for c in tr.commands))
    def test_pfn_identity_and_state(self):
        for text in [pfn(8),pfn(7,state='Modified'),pfn(7,refs='0000'),pfn(7,cache='Unknown'),pfn(7)+pfn(7)]:
            with self.subTest(text=text),self.assertRaises(m.Abort):m.parse_pfn(text,7)
    def test_recognized_cache_flags(self):
        for name,flag in [('Cached','c'),('NonCached','uc'),('WriteComb','wc'),('WriteCombined','wc')]:self.assertEqual(m.parse_pfn(pfn(7,name),7)['flag'],flag)
    def test_full_page_strict(self):
        txt=page(0x1000,b'A'*4096);self.assertEqual(m.parse_page(txt,0x1000),b'A'*4096)
        for bad in [txt.replace('#1010 ','#1020 ',1),txt+'\n'+txt.splitlines()[0],txt[:-40],txt.replace('41414141`41414141','????????`????????',1)]:
            with self.subTest(),self.assertRaises(m.Abort):m.parse_page(bad,0x1000)
    def test_stale_source_boot_holds(self):
        rc,b,tr,_=self.run_broker(epoch={**EPOCH,'BootId':8});self.assertEqual(rc,2);self.assertEqual(tr.commands,[''])
    def test_stale_transport_boot_holds_no_next_command(self):
        def f(c,v):v['Status']['BootId']=8
        rc,b,tr,_=self.run_broker(Mock(f));self.assertEqual(rc,2);self.assertEqual(len(tr.commands),1)
    def test_pending_holds_no_next_command(self):
        def f(c,v):
            if c.startswith('!pfn'):v.update(AdapterStatus='hold');v['Sender'].update(State='input_pending',ExitCode=11)
        rc,b,tr,_=self.run_broker(Mock(f));self.assertEqual(rc,2);self.assertFalse(any(c.startswith('!dq') for c in tr.commands))
    def test_timeout_hold(self):
        class Timeout(Mock):
            def call(self,c,r):raise m.Hold('timeout pending')
        rc,b,tr,_=self.run_broker(Timeout());self.assertEqual(rc,2);self.assertIn('HOLD',b.man['resume_policy'])
    def test_source_root_mismatch_no_physical_read(self):
        rb=struct.pack('<3Q',0x12345000,1,0x90191059);rc,b,tr,_=self.run_broker(src=[*SRC[:2],rb]);self.assertEqual(rc,0);self.assertFalse(any(c.startswith('!pfn') for c in tr.commands))
    def test_wrong_tcr_aborts(self):
        rb=bytearray(SRC[2]);struct.pack_into('<I',rb,16,0x90195059);rc,b,tr,_=self.run_broker(src=[*SRC[:2],rb]);self.assertEqual(rc,0);self.assertFalse(any(c.startswith('!pfn') for c in tr.commands))
    def test_page_budget(self):
        rc,b,tr,_=self.run_broker(max_pages=2);self.assertEqual(rc,0);self.assertEqual(b.man['status'],'optional_aborted');self.assertEqual(len(b.cache),2)
    def test_malformed_page_stops_followups(self):
        def f(c,v):
            if c.startswith('!dq'):v['FullOutput']=v['FullOutput'].replace('#1e2454010 ','#1e2454020 ')
        rc,b,tr,_=self.run_broker(Mock(f));self.assertEqual(rc,0);self.assertEqual(len(tr.commands),4)
    def test_invalid_descriptor(self):
        def f(c,v):
            if c.startswith('!dq'):v['FullOutput']=page(0x1e2454000,bytes(4096))
        rc,b,tr,_=self.run_broker(Mock(f));self.assertEqual(rc,0);self.assertEqual(b.man['walks'][0]['status'],'invalid')
    def test_parse_transport_json(self):
        self.assertEqual(m.parse_json('WARNING: HELD\n{"x":1}')['x'],1)
        for x in ['noise\n{}','{}\nnoise','[]','...']:
            with self.assertRaises(m.Hold):m.parse_json(x)
    def test_repeated_kd_prompts(self):
        self.assertEqual(m.parse_regs('0: kd> kd> '+REG),m.parse_regs(REG))
        text='0: kd> kd> '+page(0x1000,b'A'*4096)
        self.assertEqual(m.parse_page(text,0x1000),b'A'*4096)
    def test_short_remaining_budget_sends_nothing(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup);tr=Mock();b=m.Broker(tr,Path(tmp.name),7,3)
        with self.assertRaises(m.Abort):b.command('!pfn 1')
        self.assertFalse(tr.commands)
    def test_unknown_batch_opcode(self):
        data=bytearray(SRC[1]);struct.pack_into('<I',data,0x31*4,0x707f0001)
        with self.assertRaises(m.Abort):m.batches(data)
    def test_raw_type4_batch_aborts(self):
        data=bytearray(SRC[1]);struct.pack_into('<I',data,0x31*4,0x40000001)
        with self.assertRaises(m.Abort):m.batches(data)
    def test_nonzero_process_with_json_holds(self):
        def f(c,v):v['_process']={'returncode':2}
        rc,b,tr,_=self.run_broker(Mock(f));self.assertEqual(rc,2);self.assertEqual(len(tr.commands),1)
    def test_transport_persistence_failure_cannot_be_safe_abort(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup);tr=Mock();b=m.Broker(tr,Path(tmp.name),7)
        original=m.dump_json
        def save(p,v):
            if p.name.startswith('transport-'):raise OSError('disk full after request')
            return original(p,v)
        with patch.object(m,'dump_json',side_effect=save):rc=b.run(*SRC,EPOCH)
        self.assertEqual(rc,2);self.assertEqual(b.man['status'],'unsafe_transport_pending_or_stale_epoch');self.assertEqual(len(tr.commands),1)
    def test_real_transport_argv_mocked_only(self):
        result=type('Result',(),{'stdout':'{"AdapterStatus":"ok"}','stderr':'','returncode':0})()
        with patch.object(m.subprocess,'run',return_value=result) as call:
            m.RealTransport(Path('C:/mock'),7).call('!pfn 123',10)
            a,k=call.call_args;self.assertIsInstance(a[0],list);self.assertFalse(k['shell']);self.assertNotIn('-Force',a[0]);self.assertNotIn('-Continue',a[0]);self.assertEqual(a[0][-1],'!pfn 123')
    def test_saved_real_pfn_and_full_page(self):
        text=(RUN/'e1cy-kd.log').read_text(errors='replace');start=text.index('>>> !pfn cfdbc\n');end=text.index('>>> !dq cfdbc000 L200',start)
        self.assertEqual(m.parse_pfn(text[start:end],0xcfdbc)['flag'],'wc')
        s=text.index('0: kd> #cfdbc000',end);e=text.index('__KD_ACK_',s)
        self.assertEqual(len(m.parse_page(text[s:e].rsplit('0: kd>',1)[0],0xcfdbc000)),4096)
    @unittest.skipUnless(shutil.which('powershell.exe'),'Windows PowerShell required for isolated adapter fixture')
    def test_powershell_adapter_isolated_fake_tools_only(self):
        # Copy adapter into its expected five-level repository layout; tools here are
        # inert stubs, never the real tools/kd-v3. No C:/kd file is read or written.
        with tempfile.TemporaryDirectory(dir=m.HERE) as td:
            repo=Path(td)/'fixture';adapter=repo/'work/tasks/gmu/buffer/HANG2/transport.ps1';adapter.parent.mkdir(parents=True)
            adapter.write_bytes((m.HERE/'transport.ps1').read_bytes());tools=repo/'tools/kd-v3';tools.mkdir(parents=True);kd=repo/'fake-kd';kd.mkdir()
            raw='>>> !dq [wc] 1000 L200\n0: kd> kd> '+page(0x1000,b'A'*4096)+'\n0: kd> kd> __KD_ACK_fixture_END__\n'
            (kd/'out.log').write_bytes(raw.encode())
            sender={'ExitCode':0,'State':'acknowledged','BootId':7,'TargetState':'break','Consumed':True,'Ack':'__KD_ACK_fixture_END__','LogPos':'1:0:99','LogPosEnd':f'1:{len(raw.encode())}:99','Output':raw[:8000]+'...[cut]'}
            (tools/'reply.json').write_text(json.dumps(sender),encoding='utf-8')
            (tools/'kdv3-lib.ps1').write_text("function Get-KdStatus { param($Root) [pscustomobject]@{Verdict='ok';Alive=$true;EffectiveState='break';BootId=7} }\nfunction Get-KdLogGen { param($Root) 1 }\nfunction Get-KdLogCtime { param($Root) 99 }\n",encoding='ascii')
            (tools/'kd-send.ps1').write_text("param($KdDir,$Command,$TimeoutSeconds,$LockWaitSeconds)\nGet-Content -Raw (Join-Path $PSScriptRoot 'reply.json')\nexit 0\n",encoding='ascii')
            args=['powershell.exe','-NoProfile','-NonInteractive','-ExecutionPolicy','Bypass','-File',str(adapter),'-KdDir',str(kd),'-ExpectedBoot','7','-Command','!dq [wc] 1000 L200']
            result=subprocess.run(args,capture_output=True,text=True,timeout=10,shell=False,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
            self.assertEqual(result.returncode,0,result.stdout+result.stderr);v=m.parse_json(result.stdout)
            self.assertEqual(m.parse_page(v['FullOutput'],0x1000),b'A'*4096)
if __name__=='__main__':unittest.main(verbosity=2)
