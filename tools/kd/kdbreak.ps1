param([int]$kdpid)
Add-Type @"
using System; using System.Runtime.InteropServices;
public static class CB {
  [DllImport("kernel32.dll")] public static extern bool FreeConsole();
  [DllImport("kernel32.dll", SetLastError=true)] public static extern bool AttachConsole(uint p);
  [DllImport("kernel32.dll")] public static extern bool SetConsoleCtrlHandler(IntPtr h, bool add);
  [DllImport("kernel32.dll", SetLastError=true)] public static extern bool GenerateConsoleCtrlEvent(uint e, uint g);
}
"@
[CB]::FreeConsole() | Out-Null
if (-not [CB]::AttachConsole([uint32]$kdpid)) { "attach failed $([Runtime.InteropServices.Marshal]::GetLastWin32Error())" | Out-File C:\kd\break.log; exit 1 }
[CB]::SetConsoleCtrlHandler([IntPtr]::Zero, $true) | Out-Null
$r = [CB]::GenerateConsoleCtrlEvent(1, 0)
Start-Sleep -Milliseconds 500
[CB]::FreeConsole() | Out-Null
"sent ctrl-c to $kdpid : $r" | Out-File C:\kd\break.log