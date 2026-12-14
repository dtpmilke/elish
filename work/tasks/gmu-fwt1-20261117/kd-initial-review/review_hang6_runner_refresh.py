from pathlib import Path
import hashlib,json,ast
repo=Path(__file__).resolve().parents[4]
h=Path(__file__).resolve().parent.parent
old=repo/'work/runs/hang6-20261118-artifacts-before-runner-refresh.json'
seal=json.loads(old.read_text(encoding='utf-8-sig'))
current={p:hashlib.sha256((h/p).read_bytes()).hexdigest() for p in seal['sha256']}
changed={p:{'sealed':v,'current':current[p]} for p,v in seal['sha256'].items() if v!=current[p]}
assert set(changed)=={'buffer-review/HANG6/run_regression.py'},changed
s=(h/'buffer-review/HANG6/run_regression.py').read_text(encoding='utf-8-sig')
t=ast.parse(s)
assert 'unittest.mock' not in s and 'patch' not in s
assert '.discover(' in s and "'test_*.py'" in s
assert not any(isinstance(n,ast.Import) and any(a.name=='capture_ib_ram' for a in n.names) for n in ast.walk(t))
result={'result':'PASS_TEST_ENTRYPOINT_ONLY','baseline_manifest':str(old),'changed':changed,'all_other_sealed_entries_identical':True,'live_input_changes':False}
Path(__file__).with_name('HANG6-RUNNER-REFRESH.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
print(json.dumps(result,indent=2))
