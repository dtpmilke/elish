# D3D11 triangle smoke test

## Build and run

From this directory on an x64 Windows build host with MSVC and the Windows SDK:

```cmd
build.cmd arm64
build.cmd x64
out\arm64\triangle.exe --list
out\arm64\triangle.exe --adapter "Exact DXGI adapter description"
out\arm64\triangle.exe --luid HHHHHHHH:LLLLLLLL
```

Run the ARM64 executable on Windows ARM64 and replace the example selector with a value from that machine's `--list`. Description matching is exact and case-insensitive. Use the printed high:low LUID when a description is ambiguous. The test rejects DXGI software adapters and requests a D3D11 device only for the selected adapter, then checks the device's adapter LUID and software flag. The minimum feature level is 10.0. [D3D11CreateDevice](https://learn.microsoft.com/en-us/windows/win32/api/d3d11/nf-d3d11-d3d11createdevice), [DXGI adapter flags](https://learn.microsoft.com/en-us/windows/win32/api/dxgi/ne-dxgi-dxgi_adapter_flag).

The test prints the adapter description and reads back a 64×64 offscreen RGBA8 target. A pass requires red at center `(32,32) = (255,0,0,255)` and blue at corner `(0,0) = (0,0,255,255)`. Exit codes are 0 for pass or successful list/help, 2 for invalid arguments, 3 for adapter rejection, 4 for a DXGI/D3D API failure, and 5 for pixel mismatch.

## Verified on the x64 build host

Both builds passed with MSVC 14.44 and SDK 10.0.26100.0. FXC compiled and embedded identical shader bytecode for both targets. `llvm-readobj --file-headers --coff-imports` confirmed Windows console images and direct imports of `D3D11CreateDevice` and `CreateDXGIFactory1`. The two images import only `D3D11.dll`, `DXGI.dll`, and `KERNEL32.dll`.

| Output | PE machine | SHA-256 |
|---|---|---|
| `out/arm64/triangle.exe` | ARM64 (`0xAA64`) | `E53CD463301C4BAED5E3C2A80B2803215468B01DE97DCA26C8FFC1195712F4A1` |
| `out/x64/triangle.exe` | AMD64 (`0x8664`) | `27EBDC20791312C763F3E4FF471B34D6A2BA209D8516DF2D270478750232AE97` |

| x64 runtime check | Observed |
|---|---|
| `--list` | Exit 0. Two NVIDIA entries with distinct LUIDs and Microsoft Basic Render Driver with flags `0x2`. |
| `--luid FFFFFFFF:FFFFFFFF` and nonexistent description | Each exited 3 with “No matching DXGI adapter.” |
| Software adapter by description and by LUID | Each exited 3 with “Refusing a DXGI software adapter.” |
| The shared NVIDIA description | Exit 3 with “Adapter description is ambiguous.” |
| No selector or malformed LUID | Exit 2 with usage. |

ARM64 verification covered build, shader bytecode, PE machine, and imports. Runtime checks ran on x64 and stopped before D3D11 device creation. Hardware rendering and pixel readback remain unverified.
