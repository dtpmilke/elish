"""Replay the real r19 prep CLI with file-only substitutes for the transport."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parents[2]/'tools/kd-v3'
LIB = r"""
$script:connected = $false
function Get-KdStatus($root) {
    $state = if (!$script:connected) { 'no_debuggee' } elseif ($env:MODE -eq 'no_answer') { 'connected' } else { 'break' }
    return @{Alive=$true; EffectiveState=$state; State=$state; BootId=11; LastEvent='file replay';Raw=@{InitialAttachProbeSupported=$true}}
}
function Test-KdWrapperMutex($root) { return $true }
function Get-KdLogPos($root) { return '103:0:0' }
function Wait-KdLog { $script:connected = $true; return @{Found=$true;Match='nt!DebugService2'} }
function Invoke-KdSend {
    param($KdDir,$Command,[switch]$Continue,$TimeoutSeconds)
    if ($Continue) { $Command = 'g' }
    Add-Content (Join-Path $KdDir 'sent.txt') $Command -Encoding ascii
    $boot = 11
    if (($env:MODE -eq 'foreign_cmd' -and $Command -like 'bu22 *') -or
        ($env:MODE -eq 'foreign_bl' -and $Command -eq 'bl') -or
        ($env:MODE -eq 'foreign_go' -and $Continue)) { $boot++ }
    $exitCode = 0
    if ($Continue) { $exitCode = 3 }
    if ($env:MODE -eq 'failed_cmd' -and $Command -like 'bu22 *') { $exitCode = 8 }
    $output = if ($Command -eq 'bl') { [IO.File]::ReadAllText((Join-Path $KdDir 'bl.txt')) } else { '' }
    return @{ExitCode=$exitCode;State='file_replay';TargetState='break';BootId=$boot;Output=$output;Errors=@()}
}
"""

def main():
    real = json.loads((HERE/'kd-01/prep.json').read_bytes())
    listing = real['Breakpoints']
    disabled = listing.replace('22 e ', '22 d ')
    missing = '\n'.join(r for r in listing.splitlines() if '22 e ' not in r)
    case22 = next(r for r in listing.splitlines() if '22 e ' in r)
    different = listing.replace('0x1a960', '0x1a95c')
    wrongfile = listing.replace('/on-wptr.kd"', '/on-other.kd"')
    cases = [
        ('actual_bl', listing, 'go_sent'), ('disabled', disabled, 'breakpoints_unverified'),
        ('missing', missing, 'breakpoints_unverified'), ('wrong_address', different, 'breakpoints_unverified'),
        ('wrong_action', wrongfile, 'breakpoints_unverified'),
        ('duplicate', listing+'\n'+case22, 'breakpoints_unverified'),
        ('foreign_cmd', listing, 'preset_stop_changed'), ('foreign_bl', listing, 'breakpoints_unverified'),
        ('foreign_go', listing, 'go_boot_changed'), ('failed_cmd', listing, 'preset_line_failed'),
        ('no_answer', '', 'first_stop_not_in_status'),
    ]
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        shutil.copyfile(TOOLS/'kd-prep-boot.ps1',root/'kd-prep-boot.ps1')
        (root/'kdv3-lib.ps1').write_text(
            ". '"+str(TOOLS/'kdv3-lib.ps1').replace("'","''")+"'\n"+LIB,encoding='ascii')
        for mode,bl,expected in cases:
            kd=root/mode
            kd.mkdir()
            preset=HERE/'kd-01/preset.kd' if mode!='no_answer' else HERE/'kd-02/preset.kd'
            (kd/'bl.txt').write_text(bl,encoding='ascii')
            result=subprocess.run(['powershell.exe','-NoProfile','-ExecutionPolicy','Bypass','-File',
                root/'kd-prep-boot.ps1','-KdDir',kd,'-Preset',preset,'-ContinueOnError'],
                text=True,capture_output=True,env=dict(os.environ,MODE=mode),timeout=35)
            report=json.loads((kd/'prep-report.json').read_bytes().decode('utf-8-sig'))
            sent=(kd/'sent.txt').read_text().splitlines() if (kd/'sent.txt').exists() else []
            assert report['Outcome']==expected,(mode,report['Outcome'],result.stderr)
            assert ('g' in sent)==(mode in ('actual_bl','foreign_go')),mode
            if mode=='no_answer':
                assert not sent and report['Accepted']==0 and not report['Go'],report
            if mode=='actual_bl':
                assert sent[-2:]==['bl','g'] and report['Accepted']==11
            print(mode,report['Outcome'],flush=True)


if __name__=='__main__':
    main()
