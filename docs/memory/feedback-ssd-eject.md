---
name: feedback-ssd-eject
description: Внешний SSD JL (сборочный sparsebundle + Lima VM) отключать, когда он не нужен
metadata:
  type: feedback
---
Когда работа с ВМ/сборками закончена — `limactl stop mu`, `hdiutil detach /Volumes/elishbuild`, `diskutil eject` диска JL.
**Why:** пользователь заметил, что SSD сильно греется, и попросил отключать его, когда не нужен (01.11.2026).
**How to apply:** перед сборкой/деплоем снова подключать (`hdiutil attach /Volumes/JL/elish-port/build.sparsebundle`, `limactl start mu`), после — сразу останавливать. Связано с [[project-elish-mu-silicium]].
