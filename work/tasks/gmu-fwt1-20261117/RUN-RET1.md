# RET1: A650v3 GENERAL_7 retention-policy experiment

Цель: проверить исправление конкретного донорского start/stop register path на нашей Adreno650v3/patch2. Это не переход ОС, не новая прошивка GMU, не FWT4 logger. Основаp1x; тот же e3a1ea06/USBoff/DisableExternal4/autostartStart3. Одна смысловая переменная — A650 GENERAL_7 address + значение1 на S/R.

Независимый design и unsigned artifact ACCEPT: retention-review/REPORT.md,ARTIFACT-REVIEW.md. `python retention-review/verify_artifact.py` ожидает ACCEPT_UNSIGNED_ARTIFACT_OFFLINE, SHA2563c010c9c...97e5942, diff8bytes только3words+checksum, firmwareunchanged. Signed15126214522C035B7BA9B92EEED19BCB45112DF9, signature-onlydiffпроверен prepare_ret1.py, osslsigncodeverifyOK. AuthenticodeValid ещё проверить внутри switch на планшете.

Команда проверки пресета: `powershell -NoProfile -ExecutionPolicy Bypass -File work/tasks/nokd-20261115/validate-preset.ps1 -Preset work/tasks/gmu-fwt1-20261117/preset-fwt3.kd` → TOTALcommands28/not_ok0. Исправленный isolated initialprep helper35+integration9 regressioncases; новыйliveпуть ещё проверяется. run-fwt4-observe.ps1 -Tag ret1-20261118 использует Fresh/NoGo, подтверждённые35+9гейты, observer600сек и автоматическийcapture первого trappedHFI/SMMU. Это не гарантирует, что HFI counter на capture будет0: проверятьфактически.

Порядок: AndroidELISH_SERIAL→serviceboot e3a1ea06→remote-ret1.sh stage (p1xStopped/Start4/noOverride/noArmed, source/signatureгейты, атомарныйbackup)→новыйprepдоотладочнойзагрузки→arm readbackBootSequence/Start3flush/reboot→Android→temporarye3a1ea06→автоматическийpresets/g/capture. НетrawESPwrite/flash. Панель отдельно по наблюдению пользователя.

Критерии: раннийстартHOBS/POLL; типпервогоtrappedсбоя, HFIcounter/queueACK/startcount; совместимостьSMMU/render оцениватьотдельно. Если600секбезсбоя—сохранитьобычныйsnapshotотдельнымlabel, это не доказательство длительнойстабильности. GPU реальныеD3Dreadback/панель/переходыработыпроверятьпозжеотдельнымигейтами, не считатьDriverEntryприёмкой.

При отказе: сохранитьартефакты, cancelStart4+flush, чистыйshutdownAndroid; serviceboot→remote-ret1.sh rollback приStopped→p1xValid/Start4/flush→Android. При недоступномSSH сначалаKDstate/locks/evidence; неубиватьживойKD.

Ограничения: sourcegatebit0сохранён, S/Rretention1 предполагаетсохранностьCXregister; неexactKGSLfullcoldboot. Storevalueизменениеобщегодонорскогометодаприменяетсятолькоизвестномуelishmodel5002b2. НеобъявлятьHFIпричинностьстатически.
