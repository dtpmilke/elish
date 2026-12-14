$g = Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\Power\PowerSettings\7516b95f-f776-4464-8c53-06167f40cc99\3c0bc021-c8a8-4e07-a973-6b14cbcb2b7e' -ErrorAction SilentlyContinue
"Video idle timeout setting: AC=$($g.ACSettingIndex) DC=$($g.DCSettingIndex)"
$bl = Get-WmiObject -Namespace root/wmi -Class WmiMonitorBrightness -ErrorAction SilentlyContinue
"Brightness: Active=$($bl.Active) Current=$($bl.CurrentBrightness)"
$disp = Get-WmiObject -Namespace root/wmi -Class WmiMonitorBasicDisplayParams -ErrorAction SilentlyContinue
"Display params: Active=$($disp.Active)"
