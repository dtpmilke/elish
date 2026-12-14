# Vulkan triangle offline verification

- [x64 build](out/build-x64.log) and [ARM64 build](out/build-arm64.log)
  passed MSVC /W4 /WX. The ARM64 executable has PE machine 0xAA64.
- [Host Vulkan run](out/host-check.log) on RTX 5070 Ti validated 1152 red
  triangle pixels and 2944 blue clear pixels after the queue fence.
- [A650-only mode](out/a650-guard.log) returned 3 on the PC with no
  submission. The wrong explicit host adapter returned 3. Malformed
  arguments returned 2.
- A650 GPU execution, hardware IRQ correlation and the DXVK game path
  remain unverified. No tablet access, deployment or driver changes.

| Executable | SHA-256 |
| --- | --- |
| [ARM64](out/arm64/vulkan-triangle.exe) | 8978EC328F46A7A345AA17F9D18B93F7A38A175A1C85C24B150180E71F331BD4 |
| [x64](out/x64/vulkan-triangle.exe) | 847A6256748C1308B5AA61D3189F1D7AEBA5BD990E6DC6AA9285F1E855240B1F |
