$ErrorActionPreference='Stop'
.\tests\check-apss.ps1 *> apss-run.log
.\tests\run-tests.ps1 *> tests-run.log
.\build-offline.ps1 -RenderOnly *> build-run.log
