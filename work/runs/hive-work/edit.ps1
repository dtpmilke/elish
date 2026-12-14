$ErrorActionPreference='Continue'
$w='C:\elish-pc\work\runs\hive-work'
Start-Transcript "$w\edit.log" -Force | Out-Null
reg load HKLM\ELTMP "$w\SYSTEM"
$k='ACPI\ELSH3541\0','ROOT\NVTBB\0000','ACPI\QCOM0597\0','PCI\VEN_17CB&DEV_1101&SUBSYS_010817CB&REV_01\4&354DC085&0&0000'
foreach($i in $k){ $p="Registry::HKEY_LOCAL_MACHINE\ELTMP\ControlSet001\Enum\$i"; "$i before=" + (Get-ItemProperty -LiteralPath $p).ConfigFlags; Set-ItemProperty -LiteralPath $p -Name ConfigFlags -Value 0 -Type DWord; "$i after=" + (Get-ItemProperty -LiteralPath $p).ConfigFlags }
[gc]::Collect(); Start-Sleep 1
reg unload HKLM\ELTMP
Stop-Transcript | Out-Null
