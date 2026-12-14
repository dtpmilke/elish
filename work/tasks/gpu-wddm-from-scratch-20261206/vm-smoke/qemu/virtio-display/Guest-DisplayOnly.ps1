#Requires -RunAsAdministrator
$ErrorActionPreference = 'Stop'
$guestRoot = 'C:\ElishQemuSmoke'
$expectedId = 'PCI\VEN_1AF4&DEV_1050&SUBSYS_11001AF4&REV_01'
$computer = Get-CimInstance Win32_ComputerSystem
if ($PSScriptRoot -ne $guestRoot -or $env:PROCESSOR_ARCHITECTURE -ne 'AMD64' -or
    $computer.Model -notmatch 'QEMU|Standard PC' -or (Get-CimInstance Win32_OperatingSystem).BuildNumber -ne '26100') {
    throw 'Unexpected display-only test guest.'
}
$package = Join-Path $guestRoot 'virtio-display'
$driver = Join-Path $package 'viogpudo.sys'
$hashFile = Join-Path $package 'sys.sha256'
if ((Get-FileHash -LiteralPath $driver).Hash -ne (Get-Content -LiteralPath $hashFile -Raw).Trim()) {
    throw 'VirtIO display-only image hash mismatch.'
}
$instances = @(Get-PnpDevice -PresentOnly | Where-Object InstanceId -like "$expectedId*")
if ($instances.Count -ne 1) { throw 'Expected exactly one matching PCI display endpoint.' }
$device = $instances[0].InstanceId
$cert = New-SelfSignedCertificate -Type CodeSigningCert -Subject 'CN=Elish QEMU VirtIO display test' `
    -CertStoreLocation 'Cert:\CurrentUser\My' -NotAfter (Get-Date).AddDays(7)
try {
    $cer = Join-Path $guestRoot 'virtio-test.cer'
    Export-Certificate -Cert $cert -FilePath $cer -Force | Out-Null
    foreach ($store in @('Root', 'TrustedPublisher')) {
        & certutil.exe -f -addstore $store $cer
        if ($LASTEXITCODE) { throw "Certificate store $store failed." }
    }
    $cat = Join-Path $package 'viogpudo.cat'
    & (Join-Path $package 'signtool.exe') sign /fd SHA256 /sha1 $cert.Thumbprint $cat
    if ($LASTEXITCODE -or (Get-AuthenticodeSignature -LiteralPath $cat).Status -ne 'Valid') {
        throw 'VirtIO catalog signing failed.'
    }
} finally {
    Remove-Item -LiteralPath "Cert:\CurrentUser\My\$($cert.Thumbprint)"
}
& pnputil.exe /add-driver (Join-Path $package 'viogpudo.inf') /install
$installStatus = $LASTEXITCODE
& pnputil.exe /enum-devices /instanceid $device /drivers
Write-Host "VIRTIO_DISPLAY_INSTALL_EXIT=$installStatus"
if ($installStatus -notin @(0, 3010)) { throw "PnPUtil install exit $installStatus." }

$problem = (Get-PnpDeviceProperty -InstanceId $device -KeyName DEVPKEY_Device_ProblemCode -ErrorAction SilentlyContinue).Data
if ($null -eq $problem) {
    $problem = (Get-CimInstance Win32_PnPEntity | Where-Object PNPDeviceID -eq $device).ConfigManagerErrorCode
}
$nodeStatus = (Get-PnpDeviceProperty -InstanceId $device -KeyName DEVPKEY_Device_DevNodeStatus).Data
$service = (Get-PnpDeviceProperty -InstanceId $device -KeyName DEVPKEY_Device_Service).Data
$marker = "VIRTIO_DISPLAY_PNP problem=$problem devnode=0x$('{0:X8}' -f $nodeStatus) service=$service"
Write-Host $marker
if ($problem -ne 0 -or ($nodeStatus -band 8) -eq 0 -or $service -ne 'VioGpuDod') {
    throw 'The packaged display-only driver did not start.'
}

$serial = [IO.Ports.SerialPort]::new('COM2', 115200)
try {
    $serial.Open()
    $serial.WriteLine($marker)
    $serial.WriteLine('VIRTIO_DISPLAY_PATTERN_BEGIN')
} finally { $serial.Dispose() }

Add-Type -AssemblyName System.Windows.Forms,System.Drawing
$form = [Windows.Forms.Form]::new()
$form.Text = 'Elish VirtIO display-only'
$form.FormBorderStyle = 'None'
$form.WindowState = 'Maximized'
$form.TopMost = $true
$form.Add_Paint({
    param($window, $eventArgs)
    $width = $window.ClientSize.Width
    $height = $window.ClientSize.Height
    $halfWidth = [int]($width / 2)
    $halfHeight = [int]($height / 2)
    $graphics = $eventArgs.Graphics
    $graphics.FillRectangle([Drawing.Brushes]::Magenta, 0, 0, $halfWidth, $halfHeight)
    $graphics.FillRectangle([Drawing.Brushes]::Cyan, $halfWidth, 0, $width, $halfHeight)
    $graphics.FillRectangle([Drawing.Brushes]::Blue, 0, $halfHeight, $halfWidth, $height)
    $graphics.FillRectangle([Drawing.Brushes]::Yellow, $halfWidth, $halfHeight, $width, $height)
    $font = [Drawing.Font]::new('Segoe UI', 22, [Drawing.FontStyle]::Bold)
    try { $graphics.DrawString('Elish VirtIO display-only', $font, [Drawing.Brushes]::Black, 20, 20) }
    finally { $font.Dispose() }
})
$timer = [Windows.Forms.Timer]::new()
$timer.Interval = 45000
$timer.Add_Tick({ $timer.Stop(); $form.Close() })
$timer.Start()
try { [void]$form.ShowDialog() }
finally { $timer.Dispose(); $form.Dispose() }
Write-Host 'VIRTIO_DISPLAY_COMPLETE'
