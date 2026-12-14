from pathlib import Path
import runpy
# Reuse API definitions, without executing the old full-SYSTEM experiment.
HERE=Path(__file__).resolve().parent
base=(HERE/'build-lab-hive.py').read_text()
exec(compile(base.split('assert digest(SOURCE)==BASE_SHA',1)[0],str(HERE/'build-lab-hive.py'),'exec'))
from Registry import Registry
assert digest(SOURCE)==BASE_SHA and digest(PLAN)==PLAN_SHA
OUTPUT=HERE/'LAB-ONLY-PIL.projection.hiv'
if OUTPUT.exists():raise ValueError('refuse overwrite')
archive=Registry.Registry(str(SOURCE))
select=archive.open("Select")
cs=select.value("Current").value()
assert cs==select.value("Default").value() and 1<=cs<=3
path=fr'ControlSet{cs:03d}\Enum\ACPI\QCOM251B\2&DABA3FF&0\Device Parameters'
old=archive.open(path)
p=json.loads(PLAN.read_text())
before={**p['rollback_exact_tuples'],**p['rollback_empty']}
want=p['candidate_tuples']
exclusions=p['isolated_image_exclusions_review']
def copy_node(root,name,node):
    with winreg.CreateKey(root,name) as k:
        for v in node.values():
            kind=v.value_type()
            assert kind in (winreg.REG_DWORD,winreg.REG_QWORD,winreg.REG_SZ,
                            winreg.REG_EXPAND_SZ,winreg.REG_BINARY,winreg.REG_MULTI_SZ)
            winreg.SetValueEx(k,'' if v.name()=='(default)' else v.name(),0,kind,v.value())
        for child in node.subkeys():copy_node(k,child.name(),child)
root=open_lab(winreg.KEY_ALL_ACCESS)
try:
    copy_node(root,'Select',select)
    copy_node(root,path,old)
    live_path,cs1=enum_pil(root)
    assert (live_path,cs1)==(path,cs)
    have=tuples(root,path)
    assert have==before,(have,before)
    expected=scan_sub(root,path)
    expected['subkeys']['PGCM']['values']['Size']=(want['PGCM'][1],winreg.REG_DWORD)
    for n in exclusions:
        assert not expected['subkeys']['SubsystemLoad']['subkeys'][n]['subkeys']
        del expected['subkeys']['SubsystemLoad']['subkeys'][n]
    with winreg.OpenKey(root,path+'\\PGCM',0,winreg.KEY_SET_VALUE) as k:
        winreg.SetValueEx(k,'Size',0,winreg.REG_DWORD,want['PGCM'][1])
    with winreg.OpenKey(root,path+'\\SubsystemLoad',0,winreg.KEY_READ|winreg.KEY_WRITE) as sys:
        for n in exclusions:winreg.DeleteKey(sys,n)
    winreg.FlushKey(root)
finally:close(root)
root=open_lab(winreg.KEY_READ)
try:
    path2,cs2=enum_pil(root)
    assert (path,cs)==(path2,cs2)
    assert tuples(root,path2)==want
    assert scan_sub(root,path2)==expected,'unplanned changes in PIL subtree'
    assert not any(n=='Services' for n in subkeys(root))
finally:close(root)
assert digest(SOURCE)==BASE_SHA
result={'candidate_sha256':digest(OUTPUT),'source_sha256':BASE_SHA,
        'runtime_device_modified':False,'deployable':False,
        'tested':'copied actual PIL registry subtree into private application hive, verified strict delta after reopen',
        'boot_test':False,'reason':'projection is not SYSTEM, and a qualified PEP owner and isolated image are still required'}
(HERE/'test-result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='ascii')
print('PASS: archived PIL data projected to private hive, patched there and reopened; only intended changes')
print(result['candidate_sha256'])
