"""Prepare isolated baseline-p1x early HFI observation; no device access."""
from pathlib import Path
import hashlib

h = Path(__file__).resolve().parent
def put(name, text):
    (h/name).write_text(text, encoding='utf-8-sig' if name.endswith('.ps1') else 'utf-8', newline='\r\n')

early = (h/'kd-initial-review/preset-early-hfi.kd').read_text(encoding='utf-8-sig')
old_trap = next(x for x in early.splitlines() if x.startswith('bu14 '))
new_trap = next(x for x in (h/'rearm-early1.kdc').read_text().splitlines() if x.startswith('bu14 '))
assert '&&' not in new_trap
put('preset-early1.kd', early.replace(old_trap, new_trap))

capture = (h/'capture-fwt3.ps1').read_text(encoding='utf-8-sig')
assert "$pc = if ($Event -eq 'HFI') { '0x2bec38' }" in capture
capture = capture.replace("$pc = if ($Event -eq 'HFI') { '0x2bec38' }", "$pc = if ($Event -eq 'HFI') { '0x10920' }")
old = "$command = '.if (@pc == qcdxkm8250+' + $pc + ') { '"
new = "$guard = if ($Event -eq 'HFI') { @('@pc == qcdxkm8250+0x10920','@w0 == 0x497','@lr == qcdxkm8250+0x2bec5c','@x21 != 0','@x19 != 0','@$t18 == @x21','@$t17 == @x19') } else { @('@pc == qcdxkm8250+0x3bac') }\n$command = '' + "
assert old in capture
capture = capture.replace(old, new)
capture = capture.replace("$command = '' +  + ", "$command = ")
capture = capture.replace(" + '; .echo [FWT3-CAPTURE-END] } .else { .echo [FWT3-WRONG-PC] }'", " + '; .echo [FWT3-CAPTURE-END]'\nforeach ($condition in @($guard)[($guard.Count-1)..0]) { $command = '.if ('+$condition+') { '+$command+' } .else { .echo [FWT3-WRONG-PC] }' }")
capture = capture.replace("(?:\\d+:\\s*kd>\\s*)?\\[FWT3-CAPTURE-END\\]", "(?:(?:\\d+:\\s*)?kd>\\s*)*\\[FWT3-CAPTURE-END\\]")
put('capture-early1.ps1', capture)

observer = (h/'observe-fwt4.ps1').read_text(encoding='utf-8-sig')
observer = observer.replace("'preset-fwt3.kd'", "'preset-early1.kd'")
observer = observer.replace('$acks.Count -eq 28', '$acks.Count -eq 30').replace('$report.Accepted -eq 28', '$report.Accepted -eq 30')
observer = observer.replace('HFI-TMO-STOP', 'HFI-EARLY-STOP').replace("'capture-fwt3.ps1'", "'capture-early1.ps1'")
observer = observer.replace("$ErrorActionPreference = 'Stop'", "$ErrorActionPreference = 'Stop'\nif ($InitialAckFile) { throw 'EARLY1 requires normal ready_no_go proof; manual path disabled' }")
observer = observer.replace('(?:(?:\\d+:\\s*)?kd>\\s*)?', '(?:(?:\\d+:\\s*)?kd>\\s*)*')
observer = observer.replace('(?:\\d+:\\s*kd>\\s*)?', '(?:(?:\\d+:\\s*)?kd>\\s*)*')
before = "                $strays = $known.Count\n                $go = Invoke-KdSend"
after = """                $current = Invoke-KdSend -KdDir $KdDir -Command 'u @pc L1' -TimeoutSeconds 8
                if ($current.ExitCode -ne 0 -or $current.BootId -ne $status.BootId -or
                    $current.Output -notmatch '(?m)^\\s*(?:(?:\\d+:\\s*)?kd>\\s*)*(?:qci2c8250\\+0x3f68|Wdf01000!FxPoxInterface::InitializeComponents\\+0xc4):\\r?$') {
                    throw 'Unknown current stop; known stray PC not confirmed'
                }
                $strays = $known.Count
                $go = Invoke-KdSend"""
assert before in observer
observer = observer.replace(before, after)
assert 'HFI-TMO-STOP' not in observer
put('observe-early1.ps1', observer)
runner = (h/'run-fwt4-observe.ps1').read_text(encoding='utf-8-sig')
runner = runner.replace("'preset-fwt3.kd'", "'preset-early1.kd'").replace("'observe-fwt4.ps1'", "'observe-early1.ps1'")
put('run-early1.ps1', runner)

d = h/'early1-control'
d.mkdir(exist_ok=True)
prep = (h/'retention-candidate/autostart-prep.ps1').read_text(encoding='utf-8-sig')
assert prep.count('15126214522C035B7BA9B92EEED19BCB45112DF9') == 1
prep = prep.replace('15126214522C035B7BA9B92EEED19BCB45112DF9', '1E2BEA090AA2BFAA3925CDAAE9D50B048A19B931')
put('early1-control/autostart-prep.ps1', prep)
for n in ['arm-control.ps1', 'end.ps1']:
    put('early1-control/'+n, (h/'retention-candidate'/n).read_text(encoding='utf-8-sig'))
state = (h/'service-state-fwt3e.ps1').read_text(encoding='utf-8-sig')
state = state.replace("'SERVICE_GATE_OK'", "if ((Get-FileHash $path -Algorithm SHA1).Hash -ne '1E2BEA090AA2BFAA3925CDAAE9D50B048A19B931' -or (Get-AuthenticodeSignature $path).Status -ne 'Valid') { throw 'Wrong baseline driver' }\n'SERVICE_GATE_OK_P1X'")
put('early1-control/state.ps1', state)
print('EARLY1_PREPARED_NO_DRIVER_CHANGE')
for n in ['capture-early1.ps1','observe-early1.ps1','run-early1.ps1','early1-control/autostart-prep.ps1','early1-control/arm-control.ps1','early1-control/end.ps1','early1-control/state.ps1']:
    print(n, hashlib.sha256((h/n).read_bytes()).hexdigest())
