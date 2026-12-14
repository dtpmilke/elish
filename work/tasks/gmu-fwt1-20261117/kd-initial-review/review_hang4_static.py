from pathlib import Path
import ast, hashlib, json
H=Path(__file__).resolve().parent.parent
read=lambda p:(H/p).read_text(encoding='utf-8-sig')
def funcs(s):
 out={}
 for n in ast.parse(s).body:
  if isinstance(n,ast.FunctionDef):out[n.name]=n
  elif isinstance(n,ast.ClassDef):
   for f in n.body:
    if isinstance(f,ast.FunctionDef):out[n.name+'.'+f.name]=f
 return out
a=funcs(read('buffer-review/HANG2/capture_ib_ram.py'));b=funcs(read('buffer-review/HANG4/capture_ib_ram.py'))
same=['integer','sha','hx','strip_prompt','dump_json','parse_json','parse_pfn','parse_page','RealTransport.__init__','RealTransport.call','Broker.__init__','Broker.command','Broker.page','Broker.translate','Broker.ib']
for n in same:assert ast.dump(a[n])==ast.dump(b[n]),n
jobs=[('capture-hang2.ps1','capture-hang4-hang.ps1',[("'buffer-review/HANG2/capture_ib_ram.py'","'buffer-review/HANG4/capture_ib_ram.py'")]),('capture-hang3.ps1','capture-hang4.ps1',[("'capture-hang2.ps1'","'capture-hang4-hang.ps1'"),("'buffer-review/HANG3/capture_ib_ram.py'","'buffer-review/HANG4/capture_ib_ram.py'")]),('observe-hang3.ps1','observe-hang4.ps1',[("'capture-hang3.ps1'","'capture-hang4.ps1'")]),('run-hang3.ps1','run-hang4.ps1',[("'observe-hang3.ps1'","'observe-hang4.ps1'")])]
for src,dst,changes in jobs:
 s=read(src)
 for old,new in changes:
  assert s.count(old)==1
  s=s.replace(old,new)
 assert s==read(dst),dst
t2=read('buffer-review/HANG2/transport.ps1');t4=read('buffer-review/HANG4/transport.ps1')
assert t4==t2.replace('r pc; r x20; r w21; r w22',r'r pc; r x20; r w21; r w22|r pc; r x21; r \$t18')
paths=[d for _,d,_ in jobs]+['prepare_hang4.py','preset-hang1.kd','capture-smmu3.ps1','write_smmu_epoch.py','write_capture_epoch.py']+['buffer-review/HANG4/'+n for n in ['capture_ib_ram.py','ring_selector.py','transport.ps1','test_capture_ib_ram.py']]
result={'result':'PASS','unchanged_critical_functions':same,'exact_wiring_transforms':4,'adapter_change':'only second fixed register query','sha256':{p:hashlib.sha256((H/p).read_bytes()).hexdigest() for p in paths}}
out=Path(__file__).with_name('HANG4-MANIFEST.json');out.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
print(json.dumps(result,indent=2))
