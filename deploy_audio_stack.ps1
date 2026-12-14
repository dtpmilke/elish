# deploy_audio_stack.ps1 - Deployment helper for Native Qualcomm WaveRT + Cirrus Audio Stack
# Xiaomi Pad 5 Pro (elish / SM8250) on Windows 11 ARM64

param(
    [string]$TargetHost = "192.0.2.1",
    [string]$User = "user",
    [string]$SshKey = "C:/elish-pc/secrets/elish_ed25519"
)

Write-Host "=== Deploying Native Qualcomm WaveRT + Cirrus CS35L41 Audio Stack ===" -ForegroundColor Cyan

# 1. Compile SSDT_AUDIO.asl to SSDT_AUDIO.aml
$iasl = "C:\elish-pc\tools\dl\iaslzip\iasl.exe"
if (Test-Path $iasl) {
    Write-Host "[1/5] Compiling SSDT_AUDIO.asl..." -ForegroundColor Yellow
    & $iasl "C:\elish-pc\SSDT_AUDIO.asl"
} else {
    Write-Warning "iasl not found, skipping compilation (using existing SSDT_AUDIO.aml)"
}

# 2. Check AML binary
if (-not (Test-Path "C:\elish-pc\SSDT_AUDIO.aml")) {
    Write-Error "SSDT_AUDIO.aml not found! Aborting."
    exit 1
}
Write-Host "[2/5] SSDT_AUDIO.aml verified (Size: $((Get-Item 'C:\elish-pc\SSDT_AUDIO.aml').Length) bytes)" -ForegroundColor Green

# 3. Stages of Deployment
Write-Host @"
[3/5] Deployment Architecture Steps:
--------------------------------------------------------------------------------
Phase 1: ACPI SSDT Injection
  - Inject SSDT_AUDIO.aml into UEFI ESP partition (or ACPI table override in registry)
  - Result:
      * Re-enables \_SB.ADSP.SLM1 (_STA = 0x0F) -> exposes ADCM\QCOM2525 & AUDD\QCOM252C
      * Creates \_SB.I2C2 (QUP0 SE1) & \_SB.I2C4 (QUP0 SE3)
      * Creates 8x ACPI\CSC3551 nodes (AMP1..AMP4 on I2C2, AMP5..AMP8 on I2C4)

Phase 2: Qualcomm Native Audio Stack Installation
  - Source path: C:\elish-pc\data\share\drv\kona\Drivers\Audio\
  - Drivers to install via pnputil:
      * pnputil /add-driver Drivers\Audio\Device\qcauddev8250.inf /install
      * pnputil /add-driver Extensions\Audio\Device\qcauddev_ext8250.inf /install
      * pnputil /add-driver Drivers\Audio\AudMiniport\qcaudminiport_Base8250.inf /install
      * pnputil /add-driver Extensions\Audio\AudMiniport\MTP\qcaudminiportMTP_Extension8250.inf /install
  - Services registered:
      * qcauddev (Audio Device Driver)
      * QCAUD (Qualcomm WaveRT Miniport Adapter Driver)

Phase 3: Cirrus Logic CS35L41 Smart Amplifier Driver
  - INF: csaudio.inf (Cirrus Logic Awesome Speaker Amps / CS35L41 KMDF Driver)
  - Hardware ID: ACPI\CSC3551 / ACPI\VEN_CSC&DEV_3551
  - Service: csaudio
  - Binds to each of the 8 amplifier nodes, reads _DSD tuning parameters,
    and configures TDM ASP channels + speaker protection firmware.

Phase 4: Removal of Legacy Custom Drivers
  - pnputil /disable-device "ACPI\ELSH3541\0"
  - sc.exe stop elishwav
  - sc.exe delete elishwav
  - pnputil /delete-driver oem20.inf /uninstall /force
--------------------------------------------------------------------------------
"@ -ForegroundColor White

Write-Host "[4/5] Ready for execution when target tablet is connected and booted." -ForegroundColor Cyan
