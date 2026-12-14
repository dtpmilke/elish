# AS2 — автостарт p1w + DxKMD\GRAPHICS\AutoEnableStablePowerState=1 (2026-11-17 13:36–13:50) — КЛЮЧ НЕ ПРИМЕНИЛСЯ, прогон недействителен

- Взвод: as2-reg-write.txt (ключ записан, перечитан), a2 prep arm (Start=3, p1w, flush ok), autostart-cycle as2 preset-auto.kd; cancel подтверждён, fw SOID 0x164/DM0H.
- [факт] Ложная остановка kd на выключенной точке [FST] qcdx+0x78d0 («Break instruction exception», лимит 8 → bd при срабатывании на другом ЦП) — загрузка стояла ~80 с (13:45:21 → отпущено вручную 13:46:42); break-watch по правилам не продолжает qcdx-точки.
- [факт] Съём as2-cap (13:49, H=ffffc60b9bb27000): [H+0x196c]=0x11 (17 таймаутов HFI), последний голос [H+0x1a30..38] = **9,0,0xa** (670 МГц) ⇒ ограничения нет; H2F read 0x28 < write 0x38 (4 непрочитанных); $t7=$t10=0 (SMMU/CP-ERR нет — второй прогон p1w без SMMU-сбоя). DbgkWer ×8 к 13:48. Пользователь: «прозрачное окно cmd».
- [факт, CLAMP-REG.md] AutoEnableStablePowerState читается из КОРНЯ DxKMD (пустой подключ) и даёт Min=Max=Stable для всех контролей — не потолок. Потолок: DxKMD\GRAPHICS\GRAPHICS_FREQ_CONTROL\MinClampPstate=5 (pstate 5 = 315 МГц = perf 4).
- Дальше: AS3 — minclamp-reg.ps1 -Write (убирает ключ AS2, пишет MinClampPstate=5).
Сырые: work/runs/as2-*.{log,txt,bin}.
