@echo off
"C:\Program Files\LLVM\bin\llvm-objcopy.exe" "--remove-section=.impcall" "--remove-section=.chks64" "C:\elish-pc\work\tasks\nvtbb-recovery-20261213\out-20261213-131111\wde\classbind.obj" "C:\elish-pc\work\tasks\nvtbb-recovery-20261213\out-20261213-131111\wde\classbind.obj" > "C:\elish-pc\work\tasks\nvtbb-recovery-20261213\out-20261213-131111\objcopy-classbind.log" 2>&1
exit /b %ERRORLEVEL%
