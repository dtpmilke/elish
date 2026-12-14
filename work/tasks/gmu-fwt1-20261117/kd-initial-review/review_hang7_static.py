from pathlib import Path
import ast,hashlib,json,shutil,subprocess,sys
H=Path(__file__).resolve().parent.parent
read=lambda p:(H/p).read_text(encoding='utf-8-sig')
def functions(s):
 out={}
 for n in ast.parse(s).body:
  if isinstance(n,ast.FunctionDef):out[n.name]=n
  elif isinstance(n,ast.ClassDef):
   for f in n.body:
    if isinstance(f,ast.FunctionDef):out[n.name+'.'+f.name]=f
 return out
a=functions(read('buffer-review/HANG6/capture_ib_ram.py'));b=functions(read('buffer-review/HANG7/capture_ib_ram.py'))
same=[n for n in a if n!='Broker.run']
for n in same:assert ast.dump(a[n])==ast.dump(b[n]),n
assert set(a)==set(b)
class RemoveCalls(ast.NodeTransformer):
 def __init__(self,names):self.names=names;self.seen=[]
 def visit_Expr(self,node):
  if isinstance(node.value,ast.Call):
   f=node.value.func;name=f.id if isinstance(f,ast.Name) else f.attr if isinstance(f,ast.Attribute) else None
   if name in self.names:self.seen.append(name);return None
  return self.generic_visit(node)
old=RemoveCalls({'capture_depth1','capture_controls'});new=RemoveCalls({'capture_prefix_sizes'})
assert ast.dump(old.visit(a['Broker.run']))==ast.dump(new.visit(b['Broker.run']))
assert old.seen==['capture_depth1','capture_controls'] and new.seen==['capture_prefix_sizes']
for name in ['depth1.py','ring_selector.py','transport.ps1']:
 assert (H/'buffer-review/HANG6'/name).read_bytes()==(H/'buffer-review/HANG7'/name).read_bytes()
fixture=Path(__file__).with_name('hang7-generator-fixture');fixture.mkdir(exist_ok=True)
for name in ['prepare_hang7.py','capture-hang6-base.ps1','capture-hang6-hang.ps1','capture-hang6.ps1','observe-hang6.ps1','run-hang6.ps1']:
 shutil.copyfile(H/name,fixture/name)
r=subprocess.run([sys.executable,str(fixture/'prepare_hang7.py')],capture_output=True,text=True);assert r.returncode==0,r.stderr
outputs=['capture-hang7-base.ps1','capture-hang7-hang.ps1','capture-hang7.ps1','observe-hang7.ps1','run-hang7.ps1']
for name in outputs:assert (fixture/name).read_bytes()==(H/name).read_bytes(),name
base=read('capture-hang7-base.ps1')
for token in ['0x30b8','0x26a170','0x26a220','0x1bc010','0x1bbf90','@$t12 == @$t13','dwo(@$t12+0x0) == 0','dwo(@$t12+0x20) == 1','dwo(@$t12+0x40) == 2','@$t11+0x20b0','hfi-q120obj.bin @$t10+0x120 L?0x100','$extra.Length -gt 3900','[HFI-SUPPLEMENT-END]']:
 assert token in base,token
assert '&&' not in base and base.index('@$t12 == @$t13')<base.index('$vvalid(@$t12,0x60)')<base.index('dwo(@$t12+0x0)')
assert '-TimeoutSeconds 5 -LockWaitSeconds 1' in base
observer=read('observe-hang7.ps1')
assert observer.index("-Mode Install -Tag $Tag -KdDir $KdDir")<observer.index('-Command "bc 12; bc 15"')<observer.index('-Continue -TimeoutSeconds 10')
cp=read('native-wddm-review/driver-cp-snapshot.ps1')
for token in ["$r.State -ne 'acknowledged'",'$ackMatches.Count -ne 1','Get-KdLogGen $KdDir','Get-KdLogCtime $KdDir','$Command.Length+128 -gt 3900','bp16 /1 qcdxkm8250+0x190a4','@sp+0x78 L?0x38','poi(qcdxkm8250+0x1c6b80) L?0x2800']:
 assert token in cp,token
assert cp.count('Get-KdLogGen $KdDir')==2 and cp.count('Get-KdLogCtime $KdDir')==2
paths=outputs+['prepare_hang7.py','preset-hang1.kd','capture-smmu3.ps1','write_capture_epoch.py','write_smmu_epoch.py','native-wddm-review/HFI-OWNERSHIP-P1X.md','native-wddm-review/CP-POSITION-P1X.md','native-wddm-review/resource-adreno-pm4.xml','native-wddm-review/DRIVER-SNAPSHOT-P1X.md','native-wddm-review/driver-cp-snapshot.ps1','native-wddm-review/test_driver_cp_snapshot.py']+['buffer-review/HANG7/'+n for n in ['capture_ib_ram.py','prefix_sizes.py','depth1.py','ring_selector.py','transport.ps1','test_prefix_sizes.py']]
result={'result':'PASS_STATIC_ONLY','unchanged_engine_functions':same,'run_delta':'replace children+WAIT with prefix_sizes','isolated_generator_reproduces':outputs,'sha256':{p:hashlib.sha256((H/p).read_bytes()).hexdigest() for p in paths}}
Path(__file__).with_name('HANG7-MANIFEST.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
print(json.dumps(result,indent=2))
