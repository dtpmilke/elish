'=== 1. BOOT & DEBUG MODE ==='
bcdedit /enum "{current}" | Select-String 'description|debug|testsigning'
$os = Get-CimInstance Win32_OperatingSystem
"Uptime: $([math]::Round(((Get-Date) - $os.LastBootUpTime).TotalMinutes, 1)) min"
'=== 2. GPU & D3D11 HARDWARE ==='
Get-CimInstance Win32_VideoController | Select-Object Name, Status, DriverVersion, CurrentHorizontalResolution, CurrentVerticalResolution, CurrentRefreshRate | Format-List
Add-Type -TypeDefinition 'using System;using System.Runtime.InteropServices;public class G{ [DllImport("d3d11.dll")] public static extern int D3D11CreateDevice(IntPtr a,int t,IntPtr s,uint f,uint[] l,uint n,uint v,out IntPtr d,out uint o,out IntPtr c); }'
$d=[IntPtr]::Zero;$c=[IntPtr]::Zero;[uint32]$o=0
$hr=[G]::D3D11CreateDevice([IntPtr]::Zero,1,[IntPtr]::Zero,0,[uint32[]]@(0xc100,0xc000,0xb100,0xb000),4,7,[ref]$d,[ref]$o,[ref]$c)
"D3D11 HARDWARE: HR=0x$($hr.ToString('X8')) FL=0x$($o.ToString('X4')) Dev=0x$($d.ToString('X'))"
