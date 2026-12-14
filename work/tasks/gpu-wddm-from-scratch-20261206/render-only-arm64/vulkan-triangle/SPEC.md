# Elish A650 Vulkan triangle

Render one 64×64 frame to an offscreen Vulkan image and read it back after
the queue fence. This isolates 3D rendering from DXGI presentation, DWM and
the panel. Both shader stages reuse the neighboring D3D11 test's HLSL.

## Build and run

The build uses Visual Studio 2022 C++ tools. Place these build-only
dependencies under out/deps. They are already present in this checkout.

| Source archive | Extracted directory | Archive SHA-256 |
| --- | --- | --- |
| [Khronos Vulkan-Headers v1.3.290](https://codeload.github.com/KhronosGroup/Vulkan-Headers/zip/refs/tags/v1.3.290) | out/deps/Vulkan-Headers-1.3.290 | 918A8BB31B8312FD649FD1D1826443DA870F33F3187C16C4528AA94927409BAB |
| [Microsoft DXC v1.8.2505.1](https://github.com/microsoft/DirectXShaderCompiler/releases/tag/v1.8.2505.1), dxc_2025_07_14.zip | out/deps/dxc | 9AD895A6B039E3A8F8C22A1009F866800B840A74B50DB9218D13319E215EA8A4 |

Run build.ps1 -Architecture arm64 or build.ps1 -Architecture x64. The
resulting vulkan-triangle.exe embeds the SPIR-V shaders and uses the
installed Vulkan loader and ICD at runtime.

- Use --list to print Vulkan adapter identities without queue submission.
- Use --a650 on a Windows ARM64 system with the A650 Turnip ICD. This is
  also the default. It requires Qualcomm vendor 0x5143, A650 chip family
  0x060500xx, integrated GPU type and VK_DRIVER_ID_MESA_TURNIP. A missing
  match returns 3. A duplicate match fails before device creation.
- Use --host-check vendorHex deviceHex for a deliberate comparison on a
  specific integrated or discrete PC GPU. This prints a distinct PASS.

## Acceptance

The test requires Vulkan 1.3 and dynamic rendering. It records clear,
draw, image-to-buffer copy and a transfer-to-host memory barrier on one
graphics queue. After the five-second fence wait it invalidates mapped
readback memory, checks every color, tests center and corner pixels
and requires triangle coverage near the expected 1152 pixels.

The Vulkan fence confirms completion at the API level. For A650 bring-up,
correlate that run with the actual KMD completion IRQ/fence notification
in a separate, authorized hardware session. Runtime success requires an
A650 Turnip Windows backend for queue submission, GPU memory and fences.
The existing v0.5 ROOT driver still gates native hardware acquisition.

For a game test, check DXVK's Vulkan feature requirements and the game's
process architecture after the native ARM64 smoke test. Any 32-bit game
path needs its own loader/ICD compatibility check.

[Turnip device properties](https://chromium.googlesource.com/external/gitlab.freedesktop.org/mesa/mesa/+/refs/heads/upstream/main/src/freedreno/vulkan/tu_device.cc)
