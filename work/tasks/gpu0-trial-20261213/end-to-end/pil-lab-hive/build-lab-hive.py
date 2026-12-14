"""Make and verify a PIL-only laboratory hive from the pinned archive.
This script cannot access HKEY_LOCAL_MACHINE or a user-specified hive."""
from pathlib import Path
from ctypes import WinDLL,byref,c_void_p,wintypes
import hashlib,json,os,shutil,winreg
HERE=Path(__file__).resolve().parent
BASE=Path(r'C:\elish-pc\work\tasks')
SOURCE=BASE/'gpu-wddm-from-scratch-20261206/render-only-arm64/qcpep-icb-ab/Elish-SYSTEM-before-pil-pgcm-20261208.hiv'
PLAN=HERE.parent/'pil-memory-qualification/el-pil-candidate.json'
OUTPUT=HERE/'LAB-ONLY-PIL.SYSTEM.hiv'
BASE_SHA='2f3b63f0d8efaf2f42b3dbc097aaa8a49cb6e79fd57c6301006e2004880e3365'
PLAN_SHA='5cfe1842ac0644f3c6b553b347a9ec49f5dfc142fd2b4500547b6ed14c215c5c'
A=WinDLL('advapi32',use_last_error=True)
A.RegLoadAppKeyW.argtypes=[wintypes.LPCWSTR, __import__('ctypes').POINTER(c_void_p),wintypes.DWORD,wintypes.DWORD,wintypes.DWORD]
A.RegLoadAppKeyW.restype=wintypes.LONG
def digest(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def open_lab(mode):
    assert OUTPUT.resolve().parent==HERE and OUTPUT.resolve()!=SOURCE.resolve()
    h=c_void_p()
    status=A.RegLoadAppKeyW(str(OUTPUT),byref(h),mode,1,0)
    if status or not h.value:raise OSError(status,'RegLoadAppKeyW')
    return h.value
def values(k):
    n=winreg.QueryInfoKey(k)[1]
    return {winreg.EnumValue(k,i)[0]:winreg.EnumValue(k,i)[1:] for i in range(n)}
def subkeys(k):
    return [winreg.EnumKey(k,i) for i in range(winreg.QueryInfoKey(k)[0])]
def scan(k):
    return {'values':values(k),'subkeys':{n:scan_sub(k,n) for n in subkeys(k)}}
def scan_sub(k,name):
    with winreg.OpenKey(k,name) as x:return scan(x)
def val(k,name):return winreg.QueryValueEx(k,name)[0]
def close(root):winreg.CloseKey(root)
def enum_pil(root):
    with winreg.OpenKey(root,'Select') as sel:
        active=val(sel,'Current')
        default=val(sel,'Default')
    if active!=default or not 1<=active<=3:raise ValueError('unexpected active/default control set')
    return fr'ControlSet{active:03d}\Enum\ACPI\QCOM251B\2&DABA3FF&0\Device Parameters',active
def tuples(root,path):
    with winreg.OpenKey(root,path+'\\PGCM') as pg:
        g=[val(pg,'BaseAddress'),val(pg,'Size')]
    r={'PGCM':g}
    with winreg.OpenKey(root,path+'\\SubsystemLoad') as a:
        for n in subkeys(a):
            with winreg.OpenKey(a,n) as k:
                v=values(k)
                r[n]=[v.get(q,(0,0))[0] for q in ('MemoryAddress','MemoryReservation')]
    return r
assert digest(SOURCE)==BASE_SHA and digest(PLAN)==PLAN_SHA
assert not OUTPUT.exists()
with SOURCE.open('rb') as a,OUTPUT.open('xb') as b:shutil.copyfileobj(a,b)
p=json.loads(PLAN.read_text())
before={**p['rollback_exact_tuples'],**p['rollback_empty']}
want=p['candidate_tuples']
exclusions=p['isolated_image_exclusions_review']
assert set(exclusions)=={'IPA','SLPI','SPSS','CDSP','MBA'}
assert set(before)==set(want)|set(exclusions)
expected=None
root=open_lab(winreg.KEY_ALL_ACCESS)
try:
    path,cs=enum_pil(root)
    have=tuples(root,path)
    assert have==before,(have,before)
    expected=scan_sub(root,path)
    expected['subkeys']['PGCM']['values']['Size']=(want['PGCM'][1],winreg.REG_DWORD)
    for n in exclusions:
        # These are leaf records only. No recursive deletion.
        assert not expected['subkeys']['SubsystemLoad']['subkeys'][n]['subkeys']
        del expected['subkeys']['SubsystemLoad']['subkeys'][n]
    services=scan_sub(root,fr'ControlSet{cs:03d}\Services\qcpep')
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
    assert scan_sub(root,fr'ControlSet{cs:03d}\Services\qcpep')==services,'unexpected PEP edit'
finally:close(root)
assert digest(SOURCE)==BASE_SHA
result={'candidate_sha256':digest(OUTPUT),'source_sha256':BASE_SHA,
        'runtime_device_modified':False,'deployable':False,
        'tested': 'private Windows registry copy, reopen, match all intended values, PEP unchanged',
        'boot_test':False,'reason':'requires isolated image, subsystem review and valid PEP owner'}
(HERE/'test-result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='ascii')
print('PASS: copied lab SYSTEM hive loaded privately; checked only planned PIL fields; archived source, qcpep and active registry untouched')
print(result['candidate_sha256'])
