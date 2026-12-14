$ErrorActionPreference = 'Continue'
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$out = [ordered]@{}
try {
  $out.last_boot = (Get-CimInstance Win32_OperatingSystem).LastBootUpTime.ToString('o')
  $out.video = @(Get-CimInstance Win32_VideoController | ForEach-Object {
    [ordered]@{ name=$_.Name; pnp=$_.PNPDeviceID; status=$_.Status; driver=$_.DriverVersion; inf=$_.InfFilename }
  })
  $out.pnp_253a = @(Get-PnpDevice -PresentOnly | Where-Object { $_.InstanceId -like '*DEV_253A*' } | ForEach-Object {
    [ordered]@{ instance=$_.InstanceId; status=$_.Status; problem=$_.Problem; class=$_.Class; friendly=$_.FriendlyName }
  })
  $out.services = @('QCDX','qcsmmu','qcpep','BasicDisplay') | ForEach-Object {
    $name = $_
    $svc = Get-CimInstance Win32_Service -Filter "Name='$name'" -ErrorAction SilentlyContinue
    $reg = Get-ItemProperty "HKLM:\SYSTEM\CurrentControlSet\Services\$name" -ErrorAction SilentlyContinue
    if ($svc -or $reg) { [ordered]@{ name=$name; state=$svc.State; start=$svc.StartMode; path=$svc.PathName; reg_start=$reg.Start; reg_image=$reg.ImagePath } }
  }
  $out.system_drivers = @(Get-CimInstance Win32_SystemDriver -ErrorAction SilentlyContinue | Where-Object { $_.Name -match 'QCDX|qcsmmu|qcpep|Basic' } | ForEach-Object { [ordered]@{ name=$_.Name; state=$_.State; start=$_.StartMode; path=$_.PathName } })
  $out.display_class = @(Get-ChildItem 'HKLM:\SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}' -ErrorAction SilentlyContinue | Where-Object PSChildName -Match '^\d{4}$' | ForEach-Object {
    $v=Get-ItemProperty $_.PSPath
    [ordered]@{ key=$_.PSChildName; desc=$v.DriverDesc; inf=$v.InfPath; match=$v.MatchingDeviceId; disable=$v.DisableVideo }
  })
} catch { $out.error = $_.Exception.Message }
$out | ConvertTo-Json -Depth 8 -Compress
