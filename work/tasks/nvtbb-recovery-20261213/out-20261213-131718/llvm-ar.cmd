@echo off
"C:\Program Files\LLVM\bin\llvm-ar.exe" "x" "C:\elish-pc\work\dev\elishpcie-gpio20\winsdk\microsoft.windows.wdk.arm64.10.0.28000.2526\c\Lib\wdf\kmdf\ARM64\1.17\wdfdriverentry.lib" > "C:\elish-pc\work\tasks\nvtbb-recovery-20261213\out-20261213-131718\llvm-ar.log" 2>&1
exit /b %ERRORLEVEL%
