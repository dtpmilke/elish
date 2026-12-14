Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public class KeyScan {
    [StructLayout(LayoutKind.Sequential)] public struct INPUT { public int type; public KEYBDINPUT ki; public long pad; }
    [StructLayout(LayoutKind.Sequential)] public struct KEYBDINPUT { public ushort wVk; public ushort wScan; public uint dwFlags; public uint time; public IntPtr dwExtraInfo; }
    [DllImport("user32.dll")] public static extern uint SendInput(uint n, INPUT[] p, int cb);
    public static void Tap(ushort scan, bool ext) {
        INPUT[] inp = new INPUT[2];
        inp[0].type = 1; inp[0].ki.wScan = scan; inp[0].ki.dwFlags = 8 | (ext ? 1u : 0u);
        inp[1].type = 1; inp[1].ki.wScan = scan; inp[1].ki.dwFlags = 8 | 2 | (ext ? 1u : 0u);
        SendInput(1, new INPUT[]{inp[0]}, Marshal.SizeOf(typeof(INPUT)));
        System.Threading.Thread.Sleep(80);
        SendInput(1, new INPUT[]{inp[1]}, Marshal.SizeOf(typeof(INPUT)));
        System.Threading.Thread.Sleep(500);
    }
}
"@
# Restart FlatOut2 cleanly so we know exact menu position
Get-Process FlatOut2 -EA SilentlyContinue | Stop-Process -Force
Start-Sleep -Milliseconds 400
$p = Start-Process -FilePath "C:\Games\FlatOut 2\FlatOut2.exe" -WorkingDirectory "C:\Games\FlatOut 2" -PassThru
Start-Sleep -Milliseconds 500
try { $p.PriorityClass = 'High'; $p.ProcessorAffinity = [IntPtr]240 } catch {}
Start-Sleep -Seconds 6

# Skip intro -> Press Start -> pfofo -> Single Player -> Quick Race -> Track -> Car
[KeyScan]::Tap(0x39, $false) # Space
[KeyScan]::Tap(0x39, $false) # Space
Start-Sleep -Milliseconds 500
[KeyScan]::Tap(0x1C, $false) # Enter (Press Start)
Start-Sleep -Milliseconds 600
[KeyScan]::Tap(0x1C, $false) # Enter (pfofo)
Start-Sleep -Milliseconds 600
[KeyScan]::Tap(0x1C, $false) # Enter (Single Player)
Start-Sleep -Milliseconds 600
[KeyScan]::Tap(0x4D, $true)  # Right (Quick Race)
[KeyScan]::Tap(0x1C, $false) # Enter (Quick Race)
Start-Sleep -Milliseconds 600
[KeyScan]::Tap(0x1C, $false) # Enter (Track)
Start-Sleep -Milliseconds 600
[KeyScan]::Tap(0x1C, $false) # Enter (Car)

Start-Sleep -Seconds 12
$pNow = Get-Process FlatOut2 -EA SilentlyContinue
if ($pNow) { "ALIVE PID=$($pNow.Id) CPU=$($pNow.CPU)" | Out-File C:\elish\race_test.txt } else { "CRASHED" | Out-File C:\elish\race_test.txt }
powershell -NoProfile -ExecutionPolicy Bypass -File C:\elish\cap_live.ps1
