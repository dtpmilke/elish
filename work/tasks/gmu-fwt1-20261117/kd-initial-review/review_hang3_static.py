from pathlib import Path
import ast,hashlib,json

H=Path(__file__).resolve().parent.parent
read=lambda p:(H/p).read_text(encoding='utf-8-sig')
def functions(src):
    tree=ast.parse(src);out={}
    for node in tree.body:
        if isinstance(node,ast.FunctionDef):out[node.name]=node
        if isinstance(node,ast.ClassDef):
            for sub in node.body:
                if isinstance(sub,ast.FunctionDef):out[node.name+'.'+sub.name]=sub
    return out
f2=functions(read('buffer-review/HANG2/capture_ib_ram.py'))
f3=functions(read('buffer-review/HANG3/capture_ib_ram.py'))
same=['integer','sha','hx','strip_prompt','dump_json','parse_json','parse_pfn','parse_page','batches',
      'RealTransport.__init__','RealTransport.call','Broker.__init__','Broker.command','Broker.page','Broker.translate','Broker.ib']
for name in same:assert ast.dump(f2[name])==ast.dump(f3[name]),name
t2=read('buffer-review/HANG2/transport.ps1')
t3=read('buffer-review/HANG3/transport.ps1')
assert t3==t2.replace('r pc; r x20; r w21; r w22',r'r pc; r x21; r \$t18')
for name in ['observe','run']:
    a=read(name+'-hang2.ps1').replace("'capture-hang2.ps1'","'capture-hang3.ps1'").replace("'observe-hang2.ps1'","'observe-hang3.ps1'")
    assert a==read(name+'-hang3.ps1'),name
producer=read('capture-smmu3.ps1');wrapper=read('capture-hang3.ps1')
for token in ['dwo(@x21+0x38) == 0','poi(@x21+0x20) != 0','$vvalid(poi(@x21+0x20),0x640)',
              '0xdeadbeef','0x7c) & 1','@sp+0x20 L?0x50','0x298),0xc','0x12c8),0x10','ring-state.bin poi(@$t18+0x12c8) L?0x10',"'ring-state'=0x10"]:
    assert token in producer,token
assert '&&' not in producer
assert 'SMMU3_CORE_ONLY missing $name; no optional physical walk' in wrapper
assert "'capture-hang2.ps1'" in wrapper and "'buffer-review/HANG3/capture_ib_ram.py'" in wrapper
assert '$before.BootId -ne $sourceBoot.BootId' in wrapper
paths=['capture-smmu3.ps1','capture-hang3.ps1','write_smmu_epoch.py','observe-hang3.ps1','run-hang3.ps1','prepare_hang3.py',
       'preset-hang1.kd','buffer-review/HANG2/capture_ib_ram.py','buffer-review/HANG2/transport.ps1',
       'buffer-review/HANG3/capture_ib_ram.py','buffer-review/HANG3/transport.ps1']
print(json.dumps({'result':'ACCEPT_STATIC_HANG3_WIRING','unchanged_engine_functions':same,
    'adapter_change':'only SMMU register-query allowlist',
    'sha256':{p:hashlib.sha256((H/p).read_bytes()).hexdigest() for p in paths}},indent=2))
