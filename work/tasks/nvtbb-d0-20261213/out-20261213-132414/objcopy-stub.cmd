@echo off
"C:\Program Files\LLVM\bin\llvm-objcopy.exe" "--remove-section=.impcall" "--remove-section=.chks64" "C:\elish-pc\work\tasks\nvtbb-d0-20261213\out-20261213-132414\wde\stub.obj" "C:\elish-pc\work\tasks\nvtbb-d0-20261213\out-20261213-132414\wde\stub.obj" > "C:\elish-pc\work\tasks\nvtbb-d0-20261213\out-20261213-132414\objcopy-stub.log" 2>&1
exit /b %ERRORLEVEL%
