param([Parameter(Mandatory)][ValidateSet('192.0.2.1','192.0.2.1','192.0.2.1')][string]$Address,[Parameter(Mandatory)][int]$GamePid,[Parameter(Mandatory)][ValidateSet(13,27,38,40,37,39)][int[]]$Keys)
$ErrorActionPreference='Stop'
$root=(Resolve-Path (Join-Path $PSScriptRoot '../../..')).Path
$remote=Join-Path $PSScriptRoot "nfsu-input-$([Guid]::NewGuid().ToString('N')).remote.ps1"
$actions=($Keys | ForEach-Object { '{"Key":'+$_+',"HoldMs":120,"PauseMs":700}' }) -join ','
$body=@"
`$ErrorActionPreference='Stop'
`$tag='elish-nfsu-input-'+[Guid]::NewGuid().ToString('N')
`$base="C:\Games\`$tag"
`$payload=@'
using System;
using System.Runtime.InteropServices;
public static class NfsInput {
 [StructLayout(LayoutKind.Explicit, Size=40)] public struct Input { [FieldOffset(0)] public uint Type; [FieldOffset(10)] public ushort Scan; [FieldOffset(12)] public uint Flags; }
 [DllImport("user32.dll")] static extern IntPtr GetForegroundWindow();
 [DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(IntPtr h,out uint pid);
 [DllImport("user32.dll")] static extern uint MapVirtualKey(uint key,uint mapType);
 [DllImport("user32.dll",SetLastError=true)] static extern uint SendInput(uint count,Input[] input,int size);
 public static uint ForegroundPid(){uint pid; GetWindowThreadProcessId(GetForegroundWindow(),out pid); return pid;}
 public static bool Key(uint vk,bool up){var i=new Input{Type=1,Scan=(ushort)(MapVirtualKey(vk,4)&255),Flags=(uint)(8|(up?2:0)|(vk>=37&&vk<=40?1:0))}; return i.Scan!=0&&SendInput(1,new[]{i},Marshal.SizeOf(typeof(Input)))==1;}
}
'@
Add-Type `$payload
`$timeline=@()
foreach (`$action in (ConvertFrom-Json '[$actions]')) {
 if ([NfsInput]::ForegroundPid() -ne $GamePid) { throw "NFSU is not foreground: $([NfsInput]::ForegroundPid())" }
 `$key=[uint32]`$action.Key; if (![NfsInput]::Key(`$key,`$false)){throw 'SendInput down failed'}
 Start-Sleep -Milliseconds ([int]`$action.HoldMs); [void][NfsInput]::Key(`$key,`$true); `$timeline+=`$key; Start-Sleep -Milliseconds ([int]`$action.PauseMs)
}
('NFSU_INPUT_OK PID=$GamePid KEYS=' + (`$timeline -join ','))
"@
$body | Set-Content -LiteralPath $remote -Encoding utf8
try { & powershell -NoProfile -File (Join-Path $root 'tools/remote-ps.ps1') -ScriptPath $remote -Address $Address; if($LASTEXITCODE -ne 0){throw "Input failed ($LASTEXITCODE)"} } finally { Remove-Item -LiteralPath $remote -ErrorAction SilentlyContinue }
