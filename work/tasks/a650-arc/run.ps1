$ErrorActionPreference='Stop'
python -B .\inspect-arc.py *> arc.log
if($LASTEXITCODE){throw 'ARC reference verification failed'}
.\tests\check-pt.ps1 *> pt-run.log
.\tests\check-mmu1.ps1 *> mmu1-run.log
.\tests\check-apss.ps1 *> apss-run.log
.\tests\run-tests.ps1 *> tests-run.log
.\build-offline.ps1 -RenderOnly *> build-run.log
.\check-stack.ps1 *> stack-run.log
.\check-extension.ps1 *> extension-run.log
