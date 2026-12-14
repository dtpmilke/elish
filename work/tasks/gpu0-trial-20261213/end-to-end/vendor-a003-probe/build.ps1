$ErrorActionPreference='Stop'
$PSNativeCommandUseErrorActionPreference=$true
Push-Location $PSScriptRoot
try {
  Copy-Item -LiteralPath '..\native-bw\expected-archive.bin' -Destination '.\expected-archive.bin' -Force
  & clang.exe --target=aarch64-pc-windows-msvc -c thunks.S -o thunks.obj
  $rel=& llvm-readobj.exe --relocations thunks.obj
  if ($rel | Select-String 'IMAGE_REL_ARM64'){throw "Thunk contains an unexpected reloc"}
  & python.exe -B build.py
} finally {Pop-Location}
