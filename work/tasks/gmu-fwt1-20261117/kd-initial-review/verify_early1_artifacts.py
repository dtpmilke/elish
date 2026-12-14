from pathlib import Path
import hashlib
import json
import re

H=Path(__file__).resolve().parent.parent
read=lambda name:(H/name).read_text(encoding='utf-8-sig')
capture=read('capture-early1.ps1')
observer=read('observe-early1.ps1')
runner=read('run-early1.ps1')
preset=read('preset-early1.kd')
state=read('early1-control/state.ps1')
prep=read('early1-control/autostart-prep.ps1')
arm=read('early1-control/arm-control.ps1')
end=read('early1-control/end.ps1')
for token in ['@pc == qcdxkm8250+0x10920','@w0 == 0x497','@lr == qcdxkm8250+0x2bec5c',
              '@x21 != 0','@x19 != 0','@$t18 == @x21','@$t17 == @x19']:
    assert token in capture,token
assert '&&' not in capture
assert "$command = ($action -join '; ') + '; .echo [FWT3-CAPTURE-END]'" in capture
assert "foreach ($condition in @($guard)[($guard.Count-1)..0])" in capture
assert "'preset-early1.kd'" in observer and "'preset-early1.kd'" in runner
trap=next(line for line in preset.splitlines() if line.startswith('bu14 '))
assert '&&' not in trap and '||' not in trap
assert trap.startswith('bu14 qcdxkm8250+0x10920 ".if (@w0 == 0x497) { .if (@lr == qcdxkm8250+0x2bec5c) { bd 14;')
assert trap.endswith(' } .else { g } } .else { g }"')
original=read('preset-fwt3.kd').splitlines()
candidate=preset.splitlines()
assert len(candidate)==30
assert next(line for line in original if line.startswith('bu8 '))==next(line for line in candidate if line.startswith('bu8 '))
old11=next(line for line in original if line.startswith('bu11 '))
new11=next(line for line in candidate if line.startswith('bu11 '))
assert new11==old11[:old11.index('; ba14 ')]+old11[old11.index(' }; .if (@$t9 <='):]
assert [line for line in original if not line.startswith('bu11 ')]==[line for line in candidate if not line.startswith(('bu11 ','bu14 ','r $t17 ='))]
assert "$state.EffectiveState -ne 'break'" in capture
for name,size in [('hfi-q118','90'),('hfi-q120obj','100'),('hfi-qdata','3000'),('gmu-log','4000'),('ring-hfi-l0','2800'),('ring-hfi-l1','780'),('H','1c00')]:
    assert re.search(re.escape("'"+name+"'")+r'\s*=\s*0x'+size+r'\b',capture),(name,size)
assert '$result.BootId -ne $state.BootId' in capture
assert 'if ($file.Length -ne $expected[$part])' in capture
assert observer.index("if ($InitialAckFile) { throw") < observer.index('. (Join-Path')
for token in ["$report.Outcome -eq 'ready_no_go'", '$report.Accepted -eq 30', '$report.Rejected -eq 0',
              '$report.PresetSha1 -ne $presetHash', '$report.BootId -ne $status.BootId', 'HFI-EARLY-STOP']:
    assert token in observer,token
assert observer.index("'capture-early1.ps1'") < observer.index('-Command "bc 12; bc 14"') < observer.index("'OBSERVE_DONE Event=none'")
start=observer.index('-Command "bc 12; bc 14"')
assert '-Continue -TimeoutSeconds 10' in observer[start:]
assert "'preset-early1.kd'" in runner and "'observe-early1.ps1'" in runner
for txt in [state,prep]: assert '1E2BEA090AA2BFAA3925CDAAE9D50B048A19B931' in txt
assert "'Valid'" in state and "$driver.State -ne 'Stopped'" in state
assert '15126214522C035B7BA9B92EEED19BCB45112DF9' not in prep
assert '-Cancel' in end and end.index('-Cancel') < end.index('shutdown.exe /r /t 5')
files=['capture-early1.ps1','observe-early1.ps1','run-early1.ps1','early1-control/autostart-prep.ps1','early1-control/arm-control.ps1','early1-control/end.ps1','early1-control/state.ps1','remote-early1.sh','RUN-EARLY1.md','preset-early1.kd','rearm-early1.kdc']
for name in files:
    data=(H/name).read_bytes()
    if name.endswith('.ps1') and any(b>127 for b in data):
        assert data.startswith(b'\xef\xbb\xbf'),name+' needs BOM for PS5.1'
print(json.dumps({'result':'ACCEPT_STATIC_ARTIFACT_STRUCTURE','hashes':{name:hashlib.sha256((H/name).read_bytes()).hexdigest() for name in files}},indent=2))
