# PEP0: 12 компонентов GPU0 — скелет (офлайн, образ собран, НЕ загружен), 2026-11-12
Основание: dt nt!_POP_FX_DEVICE \_SB.GPU0: Plugin=NULL, ComponentCount=12 (qcdx регистрирует 12 по PMCL), PEP знает только компоненты 0 и 1 → PoFxRegisterComponentPerfStates → NOT_IMPLEMENTED (стены №5/№6).
## Сделано
- Разработчик (sonnet, work/dev/pep-gpu0-12comp): gen.py+aslparse.py — таблица pmcl-table.md; компоненты 2..11 без операций (FSTATE/PSTATE пустые, число FSTATE/PSTATE_SET/PSTATE как в PMCL; FSTATE у 2,3,4 по 3).
- Мои правки: разведчик сначала сделал 10 отдельных DEVICE-пакетов одного пути — в живом PEP0 грамматика иная (один DEVICE, много COMPONENT: \_SB.VFE0 58590). merge_device.py переносит компоненты 2..11 в единственный DEVICE метода H1MD → SSDT_pep12b.asl (iasl 0 ошибок), verify.py (PMCL vs SSDT по индексу): PASS для 0..11.
- Образ: Mu-elish-dcvs1-pep12-soid3.img (sha1 3a88e5a7…); DSDT dd20bc30 (DM0H включён), SSDT 9e2d919e; BdsDxe с SOID-фиксом; tools/boot/boot-pep12.sh. debug-cycle.sh: ожидание SSH 420 с.
## Открытые вопросы
- qcpep может потребовать операции в состояниях/согласованность ID; объединит ли PEP0 H0MD (компонент 0) и H1MD (компоненты 1..11) как одно устройство \_SB.GPU0 (G0MD/G1MD раньше были так же раздельно).
- Риск: 0x14E (qpe0) при регистрации/активации; тогда .reboot и вернуть базу.
- Критерий: [RPM-CtlReq] без утечки, PoFxRegisterComponentPerfStates=0, Plugin≠NULL в dt nt!_POP_FX_DEVICE.

## Загрузка pep12 (образ 3a88e5a7, preset-e1ao.kd) — РЕЗУЛЬТАТ (21:50)
- Гейты до arm: firmware DSDT sha1 75f7ffdf: SOID=0x164, STNX содержит DM0H и DM1H, XMPC нет (H0 в работе доказан); SSDT 9e2d919e в образе. Загрузка штатная (SSH 120 с).
- **ПРОГРЕСС**: после gpu-arm зонды: RPM → SetHandle ret 0 → **CtlReq#1 ret w0=0 (раньше c00000bb!)** → [RPM-PoFxStart] → BSOD **0x14E** (KeBugCheckEx(0x14E,'qpe0'=0x71706530, 0x15,0,0)). Т.е. PEP теперь ПРИНЯЛ GPU0 (иначе CtlReq#1/PoFx не изменились бы); новая стена — внутри qcpep.
- Стек: PoFxStartDevicePowerManagement → nt!PopPepInitializeVetoMasks → nt!PopPluginRequestComponentIdleConstraints → qcpep8250+0x6c654 → +0x6a2f0 → +0x69a2c → +0x689f0 → KeBugCheckEx.
- qcpep +0x68840..0x689f0 (дизассемблер): проверка-ASSERT: при [sp+0x24]==[sp+0x28]−1 (последний элемент) и [sp+0x68]!=NULL — печать (0x23c0, line 0x2c) и, если ddd68(1)≠0, KeBugCheckEx(0x14E,'qpe0',0x15). Значения в кадре на цели: [sp+0x24]=1, [sp+0x28]=2 (индекс 1 из 2), [sp+0x68]=ffff8504b8ae4410, флаги [sp+0x4c]/[0x4d]=1.
- Смысл (что за 2 элемента и указатель, какое поле ACPI-скелета нарушает) — НЕ установлен: нужен разбор функции qcpep (разведчик).
