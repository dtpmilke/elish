# Аудит группы B: GPU/дисплей + отладочный инструментарий (elish-research, 2026-11-15, только чтение)

## Итог
- Цепочка qcdx воспроизводится диффами от оригинала (acb5d43f) до p1l (unsigned 2be0ee24, signed 4db6766b). **Единого патчера нет** (~20 скриптов); для **v2g, p1e, p1g скриптов нет**; build_p1h.py и d6-gpu-s4/tools/patch.py не проверяют хеш входа.
- build_p1l.py берёт на вход unsigned **p1k**, не оригинал (RELEASE-PREP неточен). p1k/p1l требуют capstone (под `python -I` не виден — user-site).
- GPU — частично: картинка K81 через Adreno только под kd с 2 правками ОЗУ, TDR через 4–12 мин.
- Публикуемо: патчеры, таблица правок, свой код (elishbl, elishgpu, kd-v3, d3d-тесты, ring-decode) после чистки.

## Модули
| Модуль | Что | Статус | Доказательство | Исходник/сборка | Публ. | До релиза |
|---|---|---|---|---|---|---|
| qcdxkm8250 p1l | патч вендорского | частично | RESULT-E1aw.md E1cp(:393), E1cq(:402), E1cs(:410–421); NEXT 14:40 | p1l/build_p1l.py (вход p1k 4db6951e, sha1+PE checksum+assert), apply-p1l.ps1 | патчер+таблица | один патчер от оригинала |
| ACPI GPU | правки вендорского DSDT + SSDT | частично, только в образе e3a1ea06 | data/xe/elish-gpu/next/img/Mu-elish-dcvs1-pep12c-soid3.img e3a1ea06; RESULT-pep12c.md; work/dev/pep-gpu0-12comp/RESULT.md; work/tasks/soid-fix-20261112/RESULT.md | acpi/v8d-gpu/SSDT_ELSHGPU.asl (gen tools/gen_ssdt_gpu.py из донора); SSDT_pep12c.asl; DSDT-dcvs1.aml (2 байта, без .asl); SOID — AcpiTableUpdate.c в ~/Mu-Silicium (WSL, вне репо; в репо soid.diff); образ — next/build_pepoff.sh | ASL содержит вендорский G0MD → генератор + описание | .asl/diff для DCVS Enable, DM0H, SOID; состав образа |
| Прошивки GPU | вендорские | работают (GMU, ZAP) | GMU/SQE встроены в qcdx (0x171790, 0x19e580); источник elishdump/fw/; d6-gpu/a650_gmu.bin c744acb1, a650_sqe.fw 130a0df5; ZAP qcdxkmsuc8250.mbn sha256 f6051bc3 | pil_squash.py (наш) | НЕТ | «снять со своего устройства» + sha1 |
| elishbl bl2 | наш WDM подсветки KTZ8866 (прогр. I2C) | работал 11-05; с p1l [г] | signed elishbl-bl2.sys a7e4951e ← unsigned cc78b706 | **work/dev/backlight2/elishbl/elishbl.c** 6a4a26f0 (data/share/src/elishbl старый); build.sh clang-cl+lld-link WDK 10.0.28000 | да | убрать подпись из build.sh |
| elishdod | KMDOD из образца MS BDD | НЕТ (код 43), отключён | data/share/src/elishdod, elishdod.sys 97aadbf1 | build.sh | лицензия образца [г MIT] | не публиковать или с NOTICE |
| Панель K81 | наши данные PCFG/DT | работает (E1cp) | data/xe/elish-gpu/panel/elish_k81_42_02_0a.xml; e1cp-shot-*.png | tools/gen_panel_xml.py, patch_gpu_acpi.py --panel | да | документ K81 |
| elishgpu/-d | наши read-only MMIO диагност. | A/B работали 11-07; D не запускался | elishgpu.sys aced5614 | work/dev/elishgpu*/src/elishgpu.c, build-elishgpu.ps1 (winsdk vendored) | да | пометка «опасно, SEA 0x124» |
| qcpep v2a/v2d/merged, d3c-flicker, d3d-dispfloor | патчи вендорского qcpep | НЕТ (тупик; v2d ломает GMU HFI) | d3d-dispfloor/REPORT.md; qcpep8250-v2d.sys 73891334 | gen_v2d.py | патчеры да | в docs как тупик |
| kd-v3 | наш харнесс | работает, 175/175 | work/dev/kd-harness-v3/TEST-OUTPUT.txt; tools/kd-v3/* = копии | PS 5.1, kd.exe | да | чистка (ниже) |
| tools/kd v2, kd-v3.bak, kd-restart/native/send-core | устар. | — | kd-start.ps1:1-2 | — | нет | — |
| tools/boot (debug-cycle.sh, esp-*, boot-*) | наши, пишут ESP 1 ГиБ по хеш-гейту | работает (~45 циклов) | tools/boot/README.md, esp-write.sh | bash+adb+fastboot | осторожно | параметризовать, предупреждение, свести boot-*.sh |
| Пресеты *.kd | наши (~100) | e1cq/e1cs рабочие | gpu-ring-probe-20261111/preset/ | привязаны к RVA qcdx и символам dxgkrnl 26100 | выборочно | описать зависимость от билда |
| qcdx-ring-decode.py | наш | работает | data/xe/elish-gpu/tools/qcdx-ring-decode.py 9428ed9c, stdlib | — | да | в tools/ |
| gpu-arm.ps1 | наш | работает | **два разных**: work/dev/fixes/scripts/gpu-arm.ps1 052f325b и data/xe/elish-gpu/deploy/gpu-arm.ps1 abf126e6; третий next/step6/ | — | да | выбрать актуальный |
| fw.ps1 (гейт SOID 0x164, DM0H) | на планшете C:\Users\user\fw.ps1 (COMMANDS:332) | — | **в репо нет** | — | — | восстановить |
| tools/gpu-v2d…v2i-*.ps1 | устар. | — | — | — | нет | — |
| D3D-тесты | Codex d3d11-draw.c, build.ps1; d3dtest.ps1; d3dtask/runexe/shot.ps1 | работают (8×4096 ×3, 12/12) | codex-gpu-20261114/{d3d11-draw.c,build.ps1,RESULT.md}; exe 1a3dffbe, cb39811f | clang+llvm-dlltool; winsdk в elishpcie-gpio20, VS2019 BT | да | убрать жёсткие пути |
| kickloop*.py, snap.py | опасные (запись ОЗУ ядра) | диагн. | gpu-ring-probe-20261111/tools/ | — | нет | — |

## Цепочка p1l
Оригинал data/share/drv/kona/Drivers/Graphics/DXKM/qcdxkm8250.sys (+копии data/share/drv/signed/qcdx/, data/xe/elish-gpu/ref/, work/bin/): **sha1 acb5d43fdae36840f0950489ef55ef20cdd33b5e**, sha256 ff4846e4533708e4efd3a18971eefcd2ea438b10d31f266d569c65d9eae70ed5, 2 912 864 Б, PE checksum 0x2c83ef. sha256 записан в patch_qcdxkm_v2.py (ORIG_SHA256); sha1 — только в gpu-family-scout-20261113/SCOUT.md:2.

orig → v2a → v2d → v2e → v2g → v2h → v2i → v2j → v2k → v2l → v2m (d747f5f9) → s3 (6924c4ad) → s4a (ca149837) → p1b (73720fb0, усечён 0x2c5400) → p1c (64d18f2b) → p1g (b7c3ea50) → p1h (3efc8dc9) → p1i (7f168f05) → p1j (f5078024) → p1k (4db6951e) → **p1l (2be0ee24)**; signed p1l 4db6766b (отл. только checksum и secdir). p1e (5f400a98) — боковая от p1c, байт 0x2bb0b5, перенесён в p1h. PE checksum stored=calc для orig, p1b, p1c, p1g…p1l, s4a.

Смещения: .text file=RVA−0x1A00, PAGE RVA−0x94000, .rdata RVA−0x1C00, .data RVA−0x2800.

| RVA | было → стало | назначение | итерация |
|---|---|---|---|
| 0x2aee94, 0x2aee98 | ldp x8,x9,[x12] → movk x8,#0x71; ldr x10,[x12,#0x10] → movk x8,#0,lsl#16 | семейство 0x71 (A690) в +0x1198 | v2a |
| 0x29b008 | b 0x29b0c0 → b 0x29b010 | обход WinSec | v2d |
| 0x29b014 | str w21,[x20,x8] → nop | то же | v2d |
| 0x2c13a0…0x2c13b4 (6 слов), 0x2c14f8 | mov w5,#0xec…, mov w1,#0x33 → детур (b, ldr x8,[x21,#0xf10], cbz x8,0x2c1640) | guard cleanup 2c1370 при display+0xf10==0 | v2e |
| 0xacb88 | mov w19,#1 → #2 | MDP major6 → таблица minor2 | v2f/v2g (**скрипта v2g нет**, docs/SETUP-LOG.md:232) |
| 0x2b9a7c…0x2b9a8c (5 слов), 0x2b9b2c | → b 0x2b9b48, ldr x8,[x20,#0x1438], cbz, mov x8,#0x1430, b; mov x8,#0x1430 → b 0x2b9a80 | guard KeSetEvent(ctx+0x1430) | v2h |
| 0x2bc214 | str w12,[x0,#0x15cc] → nop | не будить RSC на холодном старте | v2i |
| 0x2c8010 | blr x8 → bl 0x9c20 | зануляющий аллокатор | v2j |
| 0x29b614, 0x29b6a4 | csel x2,x9,x8,ne → mov x2,x9 | пара размеров GMU-региона | v2k |
| 0x171790 (0x32ED dw) | GMU A690 → a650_gmu.bin + нули | GMU A650 | v2l |
| 0x2bbc24 | mov w23,#0x32ed → #0x2893 | длина GMU | v2l |
| 0x2bc938, 0x2bc940 | orr w9,w8,w11,lsl#4 → mov w12,#0x200; lsl w12,w9,#8 → movk w12,#0x605,lsl#16 | chipid 0x06050200 | v2l |
| 0x2bc6b8 | str w23,[x9,#0x3c0] → str w23,[x9] | CM3 GMU в reset до FW | v2m |
| 0x19e580+8, 0x7C18 Б | SQE A → a650_sqe.fw[4:] + нули | SQE A650 | s3 (d6-gpu/build_s3.py) |
| 0x2b5594 | b 0x2b55b4 → b 0x2b55b8 | пропуск str w8,[x19,#0x1130] на отказе | s4a |
| 0x2b9818 (литерал) | 0x70C8800C → 0x70C8000B | ME_INIT как kgsl A650 | p1b |
| 0x2b96c8 | mov w11,#0x56f → #0x16f | маска ME_INIT | p1b |
| 0x2b97f8 | add x0,x14,#4 → #0 | возврат param_2+0x30 | p1b |
| файл | secdir=0, усечение до 0x2c5400, PE checksum | — | p1b |
| 0x19e580, 39 800 Б | снята обёртка 016dc079/010026de, fw[4:] с начала слота | CP стартовал на обёртке | p1c |
| 0x2b42a4 | str w9,[x8,#0x2104] → str wzr | CP_CHICKEN_DBG=0 | p1g (**скрипта нет**) |
| 0x2bb0b4 (литерал) | 0x00650001 → 0x0065A001 | chip id → таблица B | p1h (из p1e) |
| 0x2b5434 | mov w9,#0xb → #0 | **CP_PROTECT_CNTL=0** | p1i |
| 0x261820 | cbz w0,0x261828 → nop | SupportsCacheCoherency=0 | p1j |
| 0xcefa8 | stp xzr,xzr,[x9,#0x20] → add x10,x6,x6 | INTF idx3=0x1000 | p1k |
| 0xcefac | str xzr,[x9,#0x30] → str x10,[x9,#0x18] | то же | p1k |
| 0xcf114 | stp w14,w14,[x0,#0x34] → stp w7,w14 | число INTF 2→3 | p1k |
| .data 0x1b6ee0 (16 Б) | {0,0,0,0} → {1,2,2,2} | 2-й LM дисплею | p1l |
| .rdata 0x191a10 | 0 → 3 | INTF второго пути | p1l |
| 0xc9268, 0xad590 | b.ne → nop | полная ветка UBWC | p1l |
| 0xcf30c | str w14,[x1,#0x30c] → str w5 | UBWC 4.0 | p1l |
| 0xcf310 | str w5,[x1,#0x310] → str w15 | macrotile | p1l |

Слова p1l сверены с build_p1l.py и диффом p1k→p1l. Прошивки ~76,5 КБ диффа (GMU 45113 + SQE 31437), остальное 41 слово кода + литералы + данные.

Скрипты: v2a patch_qcdxkm_v2.py (2 копии, sha256 проверяет); v2d/e/h/i/j/k/l/m проверяют sha256, нужен pefile (v2k ещё capstone); v2g нет (v2f_minor2 принимает только v2d); v2i абс. пути; s3 sha256 входа, sha1 FW только печать; s4a без проверки; p1b sha1+sha256+байты; p1c требует **подписанный** p1b; p1g/p1e нет; p1h без sha1; p1i–p1l sha1+checksum. Мёртвые ветки: v2b, v2c, v2n, s4b, p1d, p1f, p2, E4.
**План:** apply_chain.py: вход оригинал (sha1+sha256) + a650_gmu.bin/a650_sqe.fw (sha1) → unsigned p1l с проверкой 2be0ee24; таблица как данные; только stdlib.

## kd/boot: чистка
[redacted]
- kdv3-lib.ps1:10, kd-start.ps1:4: корень C:\kd (ELISH_KD_ROOT есть); kd-cmd.sh:15 KD_DIR; kdwrap.ps1:84 поиск kd.exe (ELISH_KD_EXE). Файлы kd-v3 держать ASCII.
- tools/boot/* (12 файлов): ADB/FB = C:/Users/localuser/.../platform-tools; серийник ELISH_SERIAL зашит. boot-pep12c.sh:6-9 образ e3a1ea06. wait-ssh.sh: IP .205/.206/.207, HostKeyAlias .121, ключ secrets/elish_ed25519, user@, MAC (строка 12). debug-cycle.sh: R=C:/elish-pc, /c/kd, запись всей ESP, su, sda35-проверка.
- tools/remote-ps.ps1:1 (IP .207, ключ/known_hosts из secrets); gpu-ring-probe-20261111/tools/{arm-once,run-experiment}.sh (ANDROID_SERIAL, user@.206).
- Пресеты привязаны к dxgkrnl 26100 (на 26H2 смещения разойдутся [г]). kdv3-tests.ps1 не в tools/.

## Блокеры публикации (пути)
- Серийник: tools/boot (12), gpu-ring-probe-20261111/{tools/run-experiment.sh,PLAN-E1cn.md,RESULT-E1at/av/g.md}, tools/backup/, d3d-dispfloor/REPORT.md, d3c-flicker/src-d3pep/, data/xe/elish-gpu/work/{v2j,v2m,mdp6-audit}/, next/, NEXT.md (15), COMMANDS.md (5); CLV137BA7CA там же.
- IP: wait-ssh.sh, remote-ps.ps1, gpu-v2{d,e,g,h,i}-rollback.ps1:18, tools/touch, arm-once/run-experiment, RESULT-E1aw.md, NEXT, COMMANDS, data/xe/elish-gpu/work/v2k…v2n/package-*.
- MAC (обе формы, `:` и `-`): wait-ssh.sh:12, arm-once.sh:6, tools/wifi-mac, COMMANDS (2).
- localuser: tools/boot, mdp6-audit-20261103/agent-*, display-scout-20261114/{smmu/gen.py,mdp/pex.py}, v2j…v2n/sign-*/verify.txt, next, NEXT, COMMANDS.
- user@/C:\Users\user/secrets/elish_ed25519/known_hosts.elish; ~/nvtbb-cert2/{chain.pem,leaf.key} в 38 файлах work/dev/signed/*.sh и build.sh.
[redacted]
- Подпись p1l: «elish Test Root 2015»/«elish Test Driver Signing», личных имён нет.
- KDNET-ключ REDACTED/50005.
- Вендорские бинарники: data/share/drv/{kona,signed}, data/xe/elish-gpu/{ref,out,work/bin}/*.sys, work/dev/p1*/*.unsigned.sys, work/dev/signed/*.sys, d6-gpu/*.sys и a650_*, d6-gpu-s4/out, gpu-qcdx-p2 base, d3d-dispfloor/{aop_a.img,qcpep*,qcdx*}, d3c-flicker/*.sys, data/xe/elish-gpu/fw/Subsystems/*.mbn, DSDT .aml/.dsl (gpu-prep-acpi 4,5 МБ), next/img/*.img.
- Декомпиляты: data/xe/elish-gpu/work/{qcdxkm8250.c,qcpep8250.c,qcsmmu8250.c,qciommu8250.c}; dxgk/bin/dxgkrnl.sys + disasm; p1f-verify/*.txt; display-scout-20261114/adopt/; data/xe/elish-gpu/work/ghidra; tools/ghidra.
- Сырые логи/дампы: display-scout-20261114/kd-out-e1cj…e1cs.log, *-ring*.bin, work/runs/.
- Фото: display-scout-20261114/e1co-screen-20261115.jpg, e1co/e1cp-shot-*.png — посмотреть глазами.
- work/dev/signed/SIGNED.md невалиден UTF-8 (байт 4610; блоки elishnt r2–r4, nvtbb-atomic).
- work/dev/p1l/sign-p1l.sh — **пустой (0 Б)**; настоящий work/dev/signed/sign-p1l.sh.
- apply-p1*.ps1: sha1 подписанных, суффикс DriverStore qcdx8250.inf_arm64_a5505ccbf9897acf, C:\elish\gpu.
- display-scout-20261114/prior-art/raw — чужие DSDT/XML, e-mail.

## Работы до релиза
1. apply_chain.py + таблица в docs; закрыть v2g/p1e/p1g. 2. Параметризовать tools/boot и kd-v3, убрать KDNET-ключ. 3. Документ состояния GPU (kd, gpu-arm, TDR, CP_PROTECT=0, когерентность). 4. elishbl bl2; лицензия elishdod. 5. SIGNED.md перекодировать; fw.ps1 в репо; один gpu-arm.ps1. 6. Чистка по grep. 7. Фото/логи вне публикации.

## Не проверено
Сборка/подпись с нуля; нужность SKIP-B3/QCR на железе; лицензии (Mu-Silicium, MS KMDOD, донор DSDT); состав UEFI e3a1ea06 (~/Mu-Silicium в WSL).
