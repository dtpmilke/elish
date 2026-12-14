# Adreno 650 GPU Driver Release `p2b` (Xiaomi Pad 5 Pro `elish`, SM8250-AC)

- **Base**: `work/dev/p1z/qcdxkm8250-s4a-p1z.unsigned.sys` (SHA1 `ddef0c882eb19ec142bae681fff2e16934250a98`)
- **Unsigned binary**: `qcdxkm8250-s4a-p2b.unsigned.sys`
  - SHA1: `d488799bdd982daca544552ab5b2113d1e2a3a25`
  - SHA256: `ca7ca6389691a26ef614e65ea472a4dd5ee49769718cd5ce74b6da6029f57798`
- **Signed binary**: `qcdxkm8250.sys` (signed with `elish Test Driver Signing`)
  - SHA1: `bbc080011642a654464e288ae64b7035a96a6dbc`
  - SHA256: `88272cadc854aa9392afb6794ee8dcbb7681741d75e5f097dfeb11762b742f4a`

## Patches Included Over `p1z` (4 ARM64 instructions total)

### `p2a` — Permanent Black Screen / Display Deadlock (`D+0x1098`) Fix
1. **`RVA 0x099f60` (file `0x098560`, `.text`)**: `28 c1 2c 91` (`add x8, x9, #0xb30`) → `87 00 00 14` (`b 0x14009a17c`)
   - In `MDPSetDisplayPower(dispId, powerOn=0)`: returns `0` (`MDP_STATUS_OK`) immediately without powering down DSI or clearing UEFI-adopted 7nm C-PHY state (`[ctx+0xe08]=1`, `[ctx+0x00c]=2`, `[ctx+0xdfc]=0`).
2. **`RVA 0x2980c0` (file `0x2040c0`, `PAGE`)**: `b8 01 00 34` (`cbz w24, 0x1402980f4`) → `0d 00 00 14` (`b 0x1402980f4`)
   - In `DxgkDdiResetFromTimeout`: skips `0x26b5c0(A+0x3ba8)` DISPLAY PoFx/GDSC power-cycle during GPU TDR while still resetting all 3D/compute engines.
3. **`RVA 0x297e94` (file `0x203e94`, `PAGE`)**: `c8 01 00 34` (`cbz w8, 0x140297ecc`) → `0e 00 00 14` (`b 0x140297ecc`)
   - In `DxgkDdiResetFromTimeout`: skips `0x2c6198`/`0x2c64b8` display target destruction loop so `[[D+0xf50]+0]`, VSync, and active surfaces remain intact across adapter-level TDR.

### `p2b` — Corrupted/Striped Font Glyphs Fix
4. **`RVA 0x263ef0` (file `0x1cfef0`, `PAGE`)**: `09 01 19 32` (`orr w9, w8, #0x80`) → `e9 03 08 2a` (`mov w9, w8`)
   - In `GetStandardAllocationDriverData` (GDI type 2 = `STAGING_CPUVISIBLE`): stops forcing `AllocationInfoFlags.Cached` on non-coherent `elish`, eliminating stale CPU-cached font glyph corruption.

## Companion System Settings Verified Live
- `HKLM\SOFTWARE\QCOM\Drivers\DxKMD\GRAPHICS\FlushTLBOnEverySubmit = 1`
- `HKLM\SYSTEM\CurrentControlSet\Control\GraphicsDrivers\Scheduler\EnablePreemption = 0`
- `HKLM\SOFTWARE\QCOM\Drivers\DxKMD\DISPLAY\DisableExternal = 4`
- `HKLM\SYSTEM\CurrentControlSet\Enum\ACPI\QCOM0597\0\ConfigFlags = 1` (prevents `PS_HOLD` bootloop in `NODEBUG`)
- Scheduled tasks restored: `\elish\WiFiRetry` and `\elish-brightness-sync`
