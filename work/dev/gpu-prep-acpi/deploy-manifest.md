# GPU Bringup Deploy Manifest: "One Edit = One Boot" Protocol

This manifest defines the exact, sequential deployment procedure for the GPU bringup session on Xiaomi Pad 5 Pro (elish, SM8250 / Adreno 650) under kernel debugging (`kd`).

## Core Invariants & Safety Rules
1. **One edit = one boot**: Never combine multiple driver/registry/firmware changes in a single boot.
2. **Read-only host PC**: Do NOT run or test target ARM64 drivers on the host machine.
3. **No MMIO from kd**: kd reads ONLY RAM/virtual memory. MMIO is observed exclusively via `elishgpu` (`StageB=1, StageC=0`).
4. **Hardware breakpoints**: Maximum 2 `ba e4` on ARM64 (`GPU-RUN-Z2:11`). All other points use `bp`.
5. **Registry updates**: Any registry write must be immediately followed by `RegFlushKey`. Verify values after reboot.

---

## Artifact Inventory & Verification Hashes

| Component | File Path | SHA1 Hash | SHA256 Hash | Notes / Proof |
|---|---|---|---|---|
| **Merged qcpep** | `C:\elish-pc\work\dev\signed\qcpep8250-merged.sys` | `E504872968D78820748DC1EF97E4D14FE41A8370` | `1EFB8E22BA9C9F6E360868A6662062668B8663D987B012645B0D843A27E48A13` | Base 1216D3CA + ICB (v2a) + LPI. Signed. [Ф] `SIGNED.md:57` |
| **Rollback qcpep** | `C:\elish-pc\work\dev\signed\qcpep8250-lpi.sys` | `319E01E9A9C5899CE95FCAC9420E51857CA435AE` | `167CA99636E9A955D2249E423009C1787026BDB756EBD1BD289EA3041A06D648` | Known stable LPI baseline (`319e01e9`). [Ф] `SIGNED.md:43` |
| **qcdx s4a** | `C:\elish-pc\work\dev\signed\qcdxkm8250-s4a.sys` | `460A6ADB796E9CB3CC41595AF2AA985FE90E14F0` | `1B88C001FEBCD25A6647474F60284B71635A267EAF44C915EBBFF6543EE1FD35` | Current qcdx build (model 0x4e bypass). Signed. [Ф] `GPU-BRINGUP-V2.md:294` |
| **ZAP Microcode** | `C:\elish-pc\data\xe\elish-gpu\fw\Subsystems\ZAP\qcdxkmsuc8280.mbn` | `60172E9E77F7C26F159D0B961B98F36B2A7A477E` | `F6051BC3858D712FE1D707CD919B99AB363FB8512C5218384B129A3F2786405F` | Required sibling file next to DriverStore `.sys`. [Ф] `GPU-BRINGUP-V2.md:299` |

---

## Deployment Boot Protocol

### Boot 0 — Baseline Validation (No System Modifications)
- **Goal:** Verify baseline hardware and driver state before any modifications.
- **Preconditions:**
  - `QCDX` service set to `Start=4` (Disabled).
  - Current `qcpep8250.sys` is `319e01e9`.
  - Tablet booted under `kd` (ARM64). Screen ON, sleep disabled.
- **Inspection under kd:**
  ```text
  !devnode 0 1
  !cmreslist
  $$ Check qcpep status:
  lm m qcpep8250
  $$ Verify MMU1 live REV:
  !devnode <MMU1_devnode_addr> 1
  ```
- **MMIO Observation via elishgpu:**
  - Confirm `CX GDSCR (0x03D9106C)` bit 31 == 1 (`0xF8222000`).
  - Confirm `gpu_cc_ahb_clk (0x03D91078)` bit 0 == 1, bit 31 == 0 (`0x1`).
  - Confirm `GMU CBCR (0x03D91098)` is off (`0x80004220`) prior to qcdx start.
- **Rollback:** Not applicable (read-only boot).

---

### Boot 1 — Edit 1: Merged qcpep8250 (B1 Fix)
- **Goal:** Deploy unified `qcpep8250-merged.sys` combining 1216D3CA base + ICB arbiter groups + LPI.
- **Modification:**
  - Copy `qcpep8250-merged.sys` (`E5048729...`) to `C:\Windows\System32\drivers\qcpep8250.sys` and active DriverStore folder `FileRepository\qcpep.wd8250.inf_arm64_*\qcpep8250.sys`.
  - Leave `QCDX` service at `Start=4`.
- **Validation under kd (`$$><gpu-kd-pep-check.txt`):**
  - Check no bugcheck `0x14E` (`qpe0/0x1E`).
  - Read virtual memory pointers in `qcpep`:
    - `dd poi(qcpep8250+0x1d4ea4) L1` -> expected: `00000002` (ICB group active).
    - `dd poi(qcpep8250+0x1d4e74) L1` -> expected: `00000004`.
  - Verify UFS, Wi-Fi, touch, and audio remain functional.
  - Verify display does not continuously flicker.
- **Rollback Command:**
  ```powershell
  # Restore baseline LPI driver (sha1: 319E01E9A9C5899CE95FCAC9420E51857CA435AE)
  Copy-Item -Force "C:\elish\drivers\qcpep8250-lpi.sys" "C:\Windows\System32\drivers\qcpep8250.sys"
  # Synchronize DriverStore copy
  $ds = Get-ChildItem "C:\Windows\System32\DriverStore\FileRepository\qcpep.wd8250.inf_arm64_*\qcpep8250.sys"
  if ($ds) { Copy-Item -Force "C:\elish\drivers\qcpep8250-lpi.sys" $ds.FullName }
  shutdown /r /t 0
  ```

---

### Boot 2 — Edit 2: StartOverride Cleanup
- **Goal:** Clear Windows `StartOverride` registry keys for boot-critical Qualcomm SoC drivers that cause cyclic BSOD `0x7B` (`INACCESSIBLE_BOOT_DEVICE`).
- **Modification (Targeted script on tablet):**
  ```powershell
  $services = @('qcgpio', 'qcgpio_i', 'qcpmic', 'QCRPEN', 'qcscm', 'qcspmi', 'QcTrEE_i')
  foreach ($s in $services) {
      $k = "HKLM:\SYSTEM\CurrentControlSet\Services\$s\StartOverride"
      if (Test-Path $k) {
          Remove-Item -Path $k -Recurse -Force
          Write-Output "Cleared StartOverride for $s"
      }
  }
  # NOTE: Do NOT remove StartOverride for 'pci' (StartOverride 0=3 must remain to avoid PCIe hang)
  [Microsoft.Win32.Registry]::CurrentUser.Flush()
  ```
- **Validation:**
  - Verify critical bus drivers load at boot type 0 (Boot Start).
  - Verify no BSOD `0x7B`.
- **Rollback Command:**
  ```powershell
  # If needed, restore StartOverride subkeys:
  foreach ($s in @('qcgpio_i', 'QcTrEE_i')) {
      $path = "HKLM:\SYSTEM\CurrentControlSet\Services\$s\StartOverride"
      New-Item -Path $path -Force | Out-Null
      Set-ItemProperty -Path $path -Name "0" -Value 3 -Type DWord
  }
  ```

---

### Boot 3 — Edit 3: GFXSUC Registry Key (E4 Configuration, B2 Fix)
- **Goal:** Configure PIL memory reservation for ZAP microcode outside PGCM / GMU conflict area (`0x86820000`, 4KB).
- **Modification:**
  - Registry Path: `HKLM\SYSTEM\CurrentControlSet\Enum\ACPI\QCOM251B\2&daba3ff&0\Device Parameters\SubsystemLoad\GFXSUC`
  - Values:
    - `MemoryAlignment` = `DWORD:0x00001000`
    - `MemoryReservation` = `DWORD:0x00001000`
    - `MemoryAddress` = `DWORD:0x86820000`
  - Command:
    ```powershell
    $key = "HKLM:\SYSTEM\CurrentControlSet\Enum\ACPI\QCOM251B\2&daba3ff&0\Device Parameters\SubsystemLoad\GFXSUC"
    if (!(Test-Path $key)) { New-Item -Path $key -Force | Out-Null }
    Set-ItemProperty -Path $key -Name "MemoryAlignment" -Value 0x1000 -Type DWord
    Set-ItemProperty -Path $key -Name "MemoryReservation" -Value 0x1000 -Type DWord
    Set-ItemProperty -Path $key -Name "MemoryAddress" -Value 0x86820000 -Type DWord
    # Mandatory flush
    $hKey = [Microsoft.Win32.Registry]::LocalMachine.OpenSubKey("SYSTEM\CurrentControlSet\Enum\ACPI\QCOM251B\2&daba3ff&0\Device Parameters\SubsystemLoad", $true)
    $hKey.Flush()
    $hKey.Close()
    ```
- **Validation:**
  - Reboot tablet, read back registry values to verify persistence.
  - In kd during PIL mapping (`bp qcpil8250+0x6200`): record receives `{0x1000, 0x1000, 0x86820000}`.
- **Rollback Command:**
  ```powershell
  # Remove GFXSUC key or set MemoryReservation to 0
  Remove-Item -Path "HKLM:\SYSTEM\CurrentControlSet\Enum\ACPI\QCOM251B\2&daba3ff&0\Device Parameters\SubsystemLoad\GFXSUC" -Recurse -Force
  ```

---

### Boot 4 — Edit 4: Start qcdx s4a under kd
- **Goal:** Start `qcdxkm8250-s4a.sys` under kd supervision and trace hardware initialization from GMU to SQE.
- **Preconditions:**
  - Sibling microcode `qcdxkmsuc8280.mbn` placed adjacent to `qcdxkm8250.sys` in DriverStore directory.
  - `gpu-kd-setup.txt` loaded in kd:
    ```text
    $$><C:\elish-pc\work\dev\gpu-prep-acpi\gpu-kd-setup.txt
    ```
- **Modification:**
  - Enable service demand start:
    ```powershell
    Set-ItemProperty -Path "HKLM:\SYSTEM\CurrentControlSet\Services\QCDX" -Name "Start" -Value 3 -Type DWord
    ```
  - Start or restart device:
    ```cmd
    pnputil /restart-device "ACPI\QCOM253A\0"
    ```
- **Validation Order under kd (Appendix A):**
  1. Driver load: `sxe ld:qcdxkm8250.sys` triggers base resolution.
  2. RVA `0x2ac3c0`: Named resources (`RSCC=0x03DE0000`, `GFX_REG_CONT=0x03D60000`, `GPU_CC=0x03D90000`).
  3. RVA `0x2b55d8`: Model detect -> `0x4e` -> log `1183`.
  4. RVA `0x2bc680`: GMU loader entry.
  5. RVA `0x2b4e14`: GMU boot result `w23=1`.
  6. RVA `0x2b9068`: ZAP PAS13 -> ZAPLOAD 0, ZAPAUTH 0, ZAPRES 1.
  7. RVA `0x2be938` & `0x2bcdb0`: HFI #3 BW vote -> `w0=0`.
  8. RVA `0x2b41ec` & `0x2b5248`: SQE base copy (`0x18000`) and reglist.
  9. Loop2 observation at RVA `0x1d144`: Check whether `(RBBM_STATUS & ~1) == 0`.
- **Rollback Command:**
  ```powershell
  Set-ItemProperty -Path "HKLM:\SYSTEM\CurrentControlSet\Services\QCDX" -Name "Start" -Value 4 -Type DWord
  ```

---

### Boot 5 — Edit 5: P2 Diagnostic (If loop2 1e72 occurs)
- **Goal:** Diagnose whether `1e72` is a hard stall or an insufficient timeout.
- **Modification:**
  - Patch `DAT_14001d1b8` (RVA `0x1d1b8`) in `qcdxkm8250` binary to increase loop2 retry count.
  - Strict rule: DO NOT NOP loop2.
- **Rollback:**
  - Revert binary to unmodified `qcdxkm8250-s4a.sys` (`460A6ADB...`).

---

## Rollback Command Quick Reference Table

| Boot Phase | Applied Change | Rollback Action |
|---|---|---|
| **Boot 1** | `qcpep8250-merged.sys` | Copy `qcpep8250-lpi.sys` (SHA1: `319E01E9...`) to `System32\drivers` |
| **Boot 2** | Clear `StartOverride` | Re-create `StartOverride\0=3` for `qcgpio_i` and `QcTrEE_i` |
| **Boot 3** | GFXSUC `0x86820000` | Delete `...SubsystemLoad\GFXSUC` key |
| **Boot 4** | Start `QCDX` (`Start=3`) | Set `QCDX` `Start=4` (Disabled) via PowerShell / offline registry |
| **Boot 5** | P2 Timeout Patch | Revert to `qcdxkm8250-s4a.sys` |
