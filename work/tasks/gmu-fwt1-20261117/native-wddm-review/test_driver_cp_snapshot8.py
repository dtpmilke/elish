"""Production script exercised with an explicit fake sender; never accesses KD."""
from pathlib import Path
import tempfile,subprocess,json,hashlib,struct,unittest,os
P=Path(__file__).parent
SOURCE=P/'driver-cp-snapshot8.ps1'
MOCK=r'''
$script:MockCalls=0
$script:GenChecks=0;$script:CtimeChecks=0
function Test-KdCommandLine {param($Line,[switch]$AllowDanger);return @{Ok=$true}}
function Get-KdStatus {param($Dir);return @{Alive=$true;EffectiveState='break';BootId=1}}
function Get-KdLogGen {param($Dir);$script:GenChecks++;if($env:CP_SNAPSHOT_TEST_CASE -eq 'current_rotated_before' -or ($env:CP_SNAPSHOT_TEST_CASE -eq 'current_rotated_after' -and $script:GenChecks -gt 1)){return 1};return 0}
function Get-KdLogCtime {param($Dir);$script:CtimeChecks++;if($env:CP_SNAPSHOT_TEST_CASE -eq 'ctime_before' -or ($env:CP_SNAPSHOT_TEST_CASE -eq 'ctime_after' -and $script:CtimeChecks -gt 1)){return 2};return 1}
function Invoke-KdSend {
 param($KdDir,$Command,[switch]$AllowDanger,$TimeoutSeconds,$LockWaitSeconds)
 if($TimeoutSeconds -ne 7 -or $LockWaitSeconds -ne 1){throw 'Mock detected unbounded sender'}
 $script:MockCalls++
 $case=$env:CP_SNAPSHOT_TEST_CASE
 $id='mock'+$script:MockCalls;$ack='__KD_ACK_'+$id+'_END__'
 $out=Join-Path $KdDir 'out.log';$start=0
 if(Test-Path $out){$start=(Get-Item $out).Length}
 $text=''
 if($Command.Contains('[DRIVER-CP-PREFLIGHT-END]')) {
  $text="0: kd> [DRIVER-CP-PREFLIGHT]`n"
  if($case -eq 'collision'){$text+="0: kd> 16 e fffff800100190a4 0001 (0001)`n"}
  $text+="0: kd> [DRIVER-CP-PREFLIGHT-END]`n"
 } elseif($Command.Contains('bp16 /1')) {
  $text="0: kd> 1: kd> 16 e fffff800100190a4 0001 (0001)`n0: kd> [DRIVER-CP-ARM-END]`n"
  if($case -eq 'wrong_bp'){$text=$text.Replace('100190a4','100190a8')}
 } else {
  $text="[DRIVER-CP-CAPTURE]`n[DRIVER-CP-CAPTURE-END]`n"
  foreach($item in @(@('cp-state',0x38),@('cp-H',0x1c00),@('cp-ring-l0',0x2800))){
   $n=$item[1];if($case -eq 'wrong_size' -and $item[0] -eq 'cp-state'){$n--}
   [IO.File]::WriteAllBytes((Join-Path $KdDir ('log/test-'+$item[0]+'.bin')),(New-Object byte[] $n))
  }
 }
 if($case -eq 'named_refusal'){$text="0: kd> [DRIVER-CP-INSTALL-UNAVAILABLE]`n0: kd> [CP-PREFLIGHT-FAIL:CP_OPCODE]`n"}
 if($case -eq 'echoed_refusal'){$text=">>> .echo [CP-PREFLIGHT-FAIL:CP_OPCODE]`n"}
 if($case -eq 'echo_only'){$text='>>> '+$text.Replace("`n"," ")+"`n"}
 if($Command.Contains('[DRIVER-CP-PREFLIGHT-END]') -and $case -in @('smmu_node_nonzero','smmu_ctx_mismatch','smmu_derived_h_mismatch','smmu_adapter_unreadable')){
  # Simulate a refused target-side guard, preserving the acknowledged transport.
  if(-not $Command.Contains('@pc == qcdxkm8250+0x3bac') -or -not $Command.Contains('dwo(@x21+0x38) == 0') -or -not $Command.Contains('$vvalid(poi(@x21+0x20),0x640)')){throw 'Missing SMMU guard in generated command'}
  $text="[DRIVER-CP-INSTALL-UNAVAILABLE]`n"
 }
 if($case -ne 'missing_ack'){$text+=$ack+"`n"}
 if($case -eq 'duplicate_ack'){$text+=$ack+"`n"}
 [IO.File]::AppendAllText($out,$text,[Text.UTF8Encoding]::new($false))
 $end=(Get-Item $out).Length
 $r=[pscustomobject]@{RequestId=$id;State='acknowledged';ExitCode=0;Consumed=$true;BootId=1;TargetState='break';Ack=$ack;LogPos=('0:'+$start+':1');LogPosEnd=('0:'+$end+':1');Output='sender intentionally stripped ACK and truncated output'}
 switch($case){
  'sender_state'{$r.State='dispatched_not_completed'}
  'sender_error'{$r.ExitCode=2}
  'boot_change'{$r.BootId=2}
  'not_consumed'{$r.Consumed=$false}
  'running'{$r.TargetState='running'}
  'ack_token'{$r.Ack='__KD_ACK_foreign_END__'}
  'rotated'{$r.LogPosEnd='1:'+ $end+':2'}
  'oversize'{$r.LogPosEnd='0:'+($start+131073)+':1'}
 }
 return $r
}
'''

class HelperTests(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory(prefix='cp-test-',dir=P)
  self.root=Path(self.temp.name);self.kd=self.root/'fake-kd';(self.kd/'log').mkdir(parents=True)
  self.mock=self.root/'mock.ps1';self.mock.write_text(MOCK)
  text=SOURCE.read_text()
  old=". (Join-Path $PSScriptRoot '../../../../tools/kd-v3/kdv3-lib.ps1')"
  assert text.count(old)==1
  self.runner=self.root/'fake-only-runner.ps1'
  self.runner.write_text(text.replace(old,". '"+str(self.mock).replace("'","''")+"'"))
  self.h=0xffff800000001000;self.d=0xffff800000003000;self.base=0xfffff80010000000
  b=bytearray(0x1c00);struct.pack_into('<Q',b,0x13b8,self.d)
  (self.kd/'log/test-H.bin').write_bytes(b)
  epoch={'tag':'test','BootId':1,'StopKind':'HANG','HAddress':hex(self.h),'ModuleBase':hex(self.base),'StopPC':hex(self.base+0x1b798),'sha256':{'H':hashlib.sha256(b).hexdigest()}}
  self.epoch=self.kd/'log/test-capture-epoch.json';self.epoch.write_text(json.dumps(epoch))
 def tearDown(self):self.temp.cleanup()
 def run_mode(self,mode='Install',case='success',ok=True):
  env=os.environ.copy();env['CP_SNAPSHOT_TEST_CASE']=case
  r=subprocess.run(['pwsh','-NoProfile','-File',str(self.runner),'-Mode',mode,'-Tag','test','-KdDir',str(self.kd)],capture_output=True,text=True,env=env)
  self.assertEqual(r.returncode==0,ok,r.stdout+r.stderr)
  return r
 def test_full_install_capture(self):
  self.run_mode();arm=json.loads((self.kd/'log/test-cp-arm.json').read_text())
  self.assertIs(arm['Armed'],True);self.assertEqual(arm['D'],hex(self.d));self.assertEqual(arm['H'],hex(self.h))
  self.run_mode('Capture');self.assertEqual((self.kd/'log/test-cp-state.bin').stat().st_size,0x38)
  self.assertEqual(json.loads((self.kd/'log/test-cp-arm.json').read_text())['State'],'captured')
 def test_sender_rejections(self):
  for case in ['sender_state','sender_error','boot_change','not_consumed','running','ack_token','missing_ack','duplicate_ack','echo_only','rotated','oversize','collision','wrong_bp','current_rotated_before','current_rotated_after','ctime_before','ctime_after']:
   with self.subTest(case=case):
    self.run_mode(case=case,ok=False)
    for f in (self.kd/'log').glob('test-cp-*'):f.unlink()
    if (self.kd/'out.log').exists():(self.kd/'out.log').unlink()
 def test_named_preflight_refusal_holds_without_install(self):
  r=self.run_mode(case='named_refusal',ok=False)
  self.assertIn('CP preflight refused: CP_OPCODE',r.stderr)
  self.assertFalse((self.kd/'log/test-cp-install-send.json').exists())
  arm=json.loads((self.kd/'log/test-cp-arm.json').read_text())
  self.assertIs(arm['Armed'],False)
  self.assertEqual(arm['State'],'preflight_pending')
 def test_echoed_reason_is_not_target_evidence(self):
  r=self.run_mode(case='echoed_refusal',ok=False)
  self.assertNotIn('CP preflight refused: CP_OPCODE',r.stderr)
  self.assertIn('anchored END absent',r.stderr)
  self.assertFalse((self.kd/'log/test-cp-install-send.json').exists())
 def test_source_hash_rejected_before_send(self):
  with (self.kd/'log/test-H.bin').open('ab') as f:f.write(b'x')
  self.run_mode(ok=False);self.assertFalse((self.kd/'out.log').exists())
 def test_wrong_epoch_stop_rejected(self):
  e=json.loads(self.epoch.read_text());e['StopPC']=hex(self.base+0x190a4);self.epoch.write_text(json.dumps(e))
  self.run_mode(ok=False);self.assertFalse((self.kd/'out.log').exists())
 def test_absent_d_rejected(self):
  f=self.kd/'log/test-H.bin';b=bytearray(f.read_bytes());struct.pack_into('<Q',b,0x13b8,0);f.write_bytes(b)
  e=json.loads(self.epoch.read_text());e['sha256']['H']=hashlib.sha256(b).hexdigest();self.epoch.write_text(json.dumps(e))
  self.run_mode(ok=False);self.assertFalse((self.kd/'out.log').exists())
 def test_exclusive_install(self):
  self.run_mode();before=(self.kd/'out.log').read_bytes();self.run_mode(ok=False);self.assertEqual((self.kd/'out.log').read_bytes(),before)
 def test_capture_wrong_size_hold(self):
  self.run_mode();self.run_mode('Capture','wrong_size',False)
  self.assertEqual(json.loads((self.kd/'log/test-cp-arm.json').read_text())['State'],'armed')
 def test_capture_unarmed_rejected(self):
  self.run_mode();f=self.kd/'log/test-cp-arm.json';a=json.loads(f.read_text());a['Armed']=False;f.write_text(json.dumps(a))
  before=(self.kd/'out.log').read_bytes();self.run_mode('Capture',ok=False);self.assertEqual((self.kd/'out.log').read_bytes(),before)
 def test_capture_string_true_rejected(self):
  self.run_mode();f=self.kd/'log/test-cp-arm.json';a=json.loads(f.read_text());a['Armed']='True';f.write_text(json.dumps(a))
  before=(self.kd/'out.log').read_bytes();self.run_mode('Capture',ok=False);self.assertEqual((self.kd/'out.log').read_bytes(),before)
 def test_production_validate_only_no_kd(self):
  nonexistent=self.root/'no-such-kd'
  r=subprocess.run(['pwsh','-NoProfile','-File',str(SOURCE),'-Mode','Capture','-Tag','test','-KdDir',str(nonexistent),'-ValidateOnly'],capture_output=True,text=True)
  self.assertEqual(r.returncode,0,r.stderr);obj=json.loads(r.stdout);self.assertFalse(nonexistent.exists())
  self.assertIn('bp16 /1',obj['InstallCommand']);self.assertNotIn('; g',obj['CaptureCommand'])
  self.assertIn('.if ($vvalid(0xffff800000001000,0x1c00)) { .if (dwo(',obj['CaptureCommand'])
  self.assertNotIn('.call',r.stdout);self.assertNotIn('!dd',r.stdout)
 def make_smmu(self):
  d=json.loads(self.epoch.read_text());d.update(StopKind='SMMU',StopPC=hex(self.base+0x3bac),ContextAddress='0xffff800000005000');self.epoch.write_text(json.dumps(d))
 def test_smmu_full_install_capture(self):
  self.make_smmu();self.run_mode();a=json.loads((self.kd/'log/test-cp-arm.json').read_text())
  self.assertEqual(a['SourceKind'],'SMMU');self.assertEqual(a['ContextAddress'],'0xffff800000005000')
  self.run_mode('Capture');self.assertEqual(json.loads((self.kd/'log/test-cp-arm.json').read_text())['State'],'captured')
 def test_smmu_guard_refusals(self):
  self.make_smmu()
  for case in ['smmu_node_nonzero','smmu_ctx_mismatch','smmu_derived_h_mismatch','smmu_adapter_unreadable']:
   with self.subTest(case=case):
    self.run_mode(case=case,ok=False);self.assertFalse((self.kd/'log/test-cp-install-send.json').exists())
    for f in (self.kd/'log').glob('test-cp-*'):f.unlink()
    if (self.kd/'out.log').exists():(self.kd/'out.log').unlink()
 def test_smmu_bad_source_cases(self):
  self.make_smmu();original=self.epoch.read_text()
  for field,value in [('StopKind','UNKNOWN'),('StopKind','smmu'),('StopPC',hex(self.base+0x1b798)),('ContextAddress','0x0'),('ContextAddress','0xffff800000005001')]:
   with self.subTest(field=field,value=value):
    d=json.loads(original);d[field]=value;self.epoch.write_text(json.dumps(d));self.run_mode(ok=False);self.assertFalse((self.kd/'out.log').exists())
  self.epoch.write_text(original)
  d=json.loads(original);del d['ContextAddress'];self.epoch.write_text(json.dumps(d));self.run_mode(ok=False)
 def test_explicit_kind_required(self):
  d=json.loads(self.epoch.read_text());del d['StopKind'];self.epoch.write_text(json.dumps(d));self.run_mode(ok=False);self.assertFalse((self.kd/'out.log').exists())
 def test_smmu_source_hash_rejection(self):
  self.make_smmu();d=json.loads(self.epoch.read_text());d['sha256']['H']='0'*64;self.epoch.write_text(json.dumps(d));self.run_mode(ok=False);self.assertFalse((self.kd/'out.log').exists())
 def test_smmu_generated_guard_order(self):
  r=subprocess.run(['pwsh','-NoProfile','-File',str(SOURCE),'-Mode','Install','-Tag','test','-KdDir',str(self.root/'no-kd'),'-SourceKind','SMMU','-ValidateOnly'],capture_output=True,text=True)
  self.assertEqual(r.returncode,0,r.stderr);d=json.loads(r.stdout);c=d['PreflightCommand']
  gates=['@pc == qcdxkm8250+0x3bac','@x21 == 0xffff800000005000','$vvalid(@x21,0x3c)','dwo(@x21+0x38) == 0','$vvalid(poi(@x21+0x20),0x640)','poi(poi(@x21+0x20)+0x638) == 0xffff800000001000','@$t18 == 0xffff800000001000','$vvalid(0xffff800000001000,0x1c00)','poi(0xffff800000001000+0x13b8) == 0xffff800000003000','$vvalid(0xffff800000003000,0x140)','poi(0xffff800000003000) == qcdxkm8250+0x14c270']
  positions=[c.index(x) for x in gates];self.assertEqual(positions,sorted(positions))
  self.assertNotIn('@x20',c);self.assertIn('@pc == qcdxkm8250+0x190a4',d['CaptureCommand'])
  for k,v in d.items():
   if k.endswith('Command'):self.assertLessEqual(len(v)+128,3900)
 def test_long_commands_rejected_without_io(self):
  path=str(self.root/'no-such-kd')+'x'*1300
  r=subprocess.run(['pwsh','-NoProfile','-File',str(SOURCE),'-Mode','Install','-Tag','test','-KdDir',path,'-ValidateOnly'],capture_output=True,text=True)
  self.assertNotEqual(r.returncode,0);self.assertIn('3900',r.stderr)

if __name__=='__main__':unittest.main(verbosity=2)
