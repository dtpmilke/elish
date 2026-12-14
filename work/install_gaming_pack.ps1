$ErrorActionPreference = 'Continue'
Write-Host "=== 1. Installing K-Lite Codec Pack Basic (DirectShow x86/x64 codecs for game videos) ==="
winget install --id CodecGuide.K-LiteCodecPack.Basic --silent --accept-source-agreements --accept-package-agreements 2>&1

Write-Host "=== 2. Installing NVIDIA PhysX (CPU PhysX for classic/AA games) ==="
winget install --id Nvidia.PhysX --silent --accept-source-agreements --accept-package-agreements 2>&1

Write-Host "=== 3. Installing .NET Desktop Runtime 8 (x86 & arm64) ==="
winget install --id Microsoft.DotNet.DesktopRuntime.8 --architecture x86 --silent --accept-source-agreements --accept-package-agreements 2>&1
winget install --id Microsoft.DotNet.DesktopRuntime.8 --architecture arm64 --silent --accept-source-agreements --accept-package-agreements 2>&1

Write-Host "=== 4. Installing OpenAL (oalinst.exe) ==="
$oalZip = "C:\Games\oalinst.zip"
$oalDir = "C:\Games\oalinst"
curl.exe -L -k -f -o $oalZip "https://www.openal.org/downloads/oalinst.zip"
if ((Test-Path $oalZip) -and ((Get-Item $oalZip).Length -gt 50000)) {
    & "C:\Program Files\7-Zip\7z.exe" x $oalZip "-o$oalDir" -y | Out-Null
    $exe = Get-ChildItem $oalDir -Filter "oalinst.exe" -Recurse | Select-Object -First 1
    if ($exe) {
        Start-Process -FilePath $exe.FullName -ArgumentList "/s" -Wait
        Write-Host "OpenAL installed!"
    }
}

Write-Host "=== 5. Enabling .NET Framework 3.5 (if available offline/online) ==="
dism /online /enable-feature /featurename:NetFx3 /all /norestart 2>&1 | Select-Object -Last 8

Write-Host "=== 6. Checking DirectX & VC++ presence ==="
Write-Host "DirectPlay: $((Get-WindowsOptionalFeature -Online -FeatureName DirectPlay -EA SilentlyContinue).State)"
Write-Host "d3dx9_43.dll (SysWOW64): $(Test-Path C:\Windows\SysWOW64\d3dx9_43.dll)"
Write-Host "OpenAL32.dll (SysWOW64): $(Test-Path C:\Windows\SysWOW64\OpenAL32.dll)"
Write-Host "GAMING_PACK_DONE"
