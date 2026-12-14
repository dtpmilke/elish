# Аудит группы C: звук / BT / Wi-Fi / тач / USB / elishlink / elish-release (elish-research, 2026-11-15, только чтение)

[ф] — артефакт, [г] — гипотеза. Устройство не трогалось. «Снимок 11-08» = work/tasks/wifi-touch-restore-20261108/drv/ (System32\drivers) + elishdiag.txt. Шапка SIGNED.md «НЕ установлено» устарела.

**Итог:** работает с первичкой 11-08..15 — тач (nvtbb-disp), Wi-Fi (патч qcwlan + elishpcie), звук render (p3c, по журналу и записке Codex). BT на текущей базе НЕ работает (QCOM2571 = CM_PROB_PHANTOM в снимке 11-08). USB host/OTG не проверялся.

## Звук (база — docs/AUDIO-BRINGUP-2026-11-15.md Codex; хеши сверены)
| Модуль | Что | Статус | Доказательство | Исходник/сборка | Публ. | До релиза |
|---|---|---|---|---|---|---|
| elishwav p3c | наш PortCls WaveRT+KMDF, ACPI\ELSH3541 | работает (журнал 11-06, Codex); свежего прогона нет | work/dev/signed/elishwav-p3c.sys 00ad4bb9a297c980647bf8f506ff065777773913; unsigned d5-audio/p3c/out 9cd32a85 (разница только PE-заголовок+подпись) | **work/dev/d5-audio/p3c/src**, build.sh (clang-cl+lld-link, WDK 10.0.28000, пути ~/winsdk) | да, кроме fwblob.h | убрать fwblob.h; INF/CAT под p3c (inf/make_pkg.sh, mkcat.py) |
| elishwav прочие | история | — | d5-audio p1 836404e9, p2 f9f86ac3, p3 59bf7e7e, p3b 8f59ec1f; data/share/src/elishwav edfe98a0, -dsp b4f90a3c, .pre-dsp 59ac8c30, .bak 42270d52 | — | нет | в архив |
| elishaud 832e7b9e, cs35probe | наш, ранние | история (elishaud ещё в System32 по 11-08) | снимок 11-08 | data/share/src | как док | не включать |
| elishipcc | наш KMDF мост IPCC→GICD_ISPENDR для qcglink | работает по журналу (11-02) | снимок 11-08 d19d01a7 | data/share/src/elishipcc/elishipcc.c + build.sh, INF | да | + патчеры patch_qcglink_ipcc.py, patch_qcpep_ipcc.py, patch_dsdt_ipcc.py, SSDT .asl (data/xe/elish-audio/ipcc) |
| ADSP/PIL/DSDT | патчи ACPI/реестра + прошивка | частично (ADSP стартует, 11-02) | data/xe/elish-audio/qcadsp8250.mbn bbc46256 | squash.py, apply_adsp_reg.ps1, patch_adsp.py | mbn и data/xe/elish-fw — НЕТ; скрипты да | patch_adsp.py: убрать путь /Users/<имя>; инструкция «достать mbn из своего Android» |
| fwblob.h | прошивка Cirrus CS35L41 внутри исходника | — | 34236 Б, md5 5ec29f32 | генератор tools/mkfwblob.py | НЕТ | публиковать генератор |
| cs35l41_regs.h | производный от Linux cs35l41 (GPL-2.0) | — | cs35l41_regs.h:10 | — | лицензия открыта | выбрать GPL-совместимую |

## Bluetooth
| Модуль | Что | Статус | Доказательство | Исходник/сборка | Публ. | До релиза |
|---|---|---|---|---|---|---|
| qcuart8250 16x | патч вендорского (ориг. UART/qcuart8250.sys 661d2d2a) | НЕТ на текущей базе; работал 11-02 | signed-16x 4701eed9…; воспроизведено patch_qcuart.py → 9d95b158 = qcuart8250.p.sys (отл. только checksum+подпись) | data/xe/elish-bt/qcuart-patch/patch_qcuart.py | патчер да | гейт sha1 входа; таблица правок (RVA 0x18410) |
| qcbtfmuart8250 qca | патч вендорского (ориг. e14122ec) | то же | signed-qca 6a17caed…; patch_qca6390.py → bb4156cb (отл. checksum+подпись); assert байтов есть, гейта sha1 нет | qca6390-patch/patch_qca6390.py | патчер да | гейт sha1; таблица 8 правок |
| NVM crnv20.bin | вендорский htnv20.bin c05e57f8 + 2 байта | то же | 9874090b…; воспроизведено patch_ibs.py nvm 3000000 0 + patch_nvm.py (0x48:11→0E, 0xCD:01→00); TLV crbtfw20 88e1a04c = Android htbtfw20 | скрипты | NVM/TLV НЕТ | README цепочки |
| signed/qcuart, signed/qcbtfmuart | вендорский INF/CAT | для установки не годятся (SYS оригиналы, crnv20 15bae824) | — | — | нет | собрать согласованный пакет |
| bt-d3 | наш PS (DoNotEnterD3/RadioRtD2Enabled) | не запускался | work/dev/bt-d3/README.md, REPORT.md | *.ps1 | да | прогнать |
| SSDT_BT v4 | наш ASL (BT_EN _PS0) | нужен | data/xe/elish-acpi/elish-SSDT_BT-v4.asl, data/share/SSDT_BT.v4.aml | iasl | да | [г] есть ли в текущем UEFI |
Зависимости: патч qcpep stage1 (elish-pep/patch_qcpep.py), патч qcgpio. Декомпиляции вендора в data/xe/elish-bt (qcbtfmuart8250.c, qcpep-*.c, *.ghidra.log, gproj/) — не публиковать.

## Wi-Fi
| Модуль | Что | Статус | Доказательство | Исходник/сборка | Публ. | До релиза |
|---|---|---|---|---|---|---|
| qcwlan6800sc81 | вендорский WHQL 1.0.1760.20 + патч авторизации | работает; ~50% отказов загрузки FW, автоповтор до 20 | снимок 11-08 0300fd24 (патченый); pediff ориг. 6f1f2f18: ф.смещ. 0x1417f0 a5→1c, 0x1417f3 35→14 (VA 0x1401423f0 cbnz→b) + checksum/подпись | **скрипта патча нет** (qcw-patch/…sys a89170aa без подписи) | описанием | написать патчер с гейтом sha1 |
| elishpcie.sys | наш (не PnP; рестарт PCIe, Mode 0x1000, GPIO20=0x3C3) | работает | signed 8ae143f6 = снимок 11-08; src a6b71da7 → unsigned 3a67c84b | **work/dev/elishpcie-gpio20/src**, build.ps1; копии в data/share/src, elish-wifi, release 1.1 (c9227377) — старше | да | заменить старые копии; winsdk/ не брать |
| PcieInitDxe | наш UEFI DXE | работает; вариант в текущем образе [г] не определён | варианты 07e18063 (v5h), b83b2ff3, work/dev/wifi-gpio20 (образ fceabc8d), wifi-wlaon, wifi-u1 (образ e95616d9) | Mu-Silicium | да | выбрать один, сверить с UEFI |
| wifi-retry/wifi-setup | наши PS | работает по журналу | elish-release/.../wifi/ | — | да | убрать ssh-listen.ps1 |
| tools/wifi-mac/set-mac.cmd | наш | устарел (NetworkAddress вместо MacAddress), реальный MAC внутри | — | — | нет | переписать без MAC |
| прошивки Wi-Fi | вендорские amss20.bin, m3.bin, bd_k81a.elf, wlanfw20.mbn, bdwlan.* | — | — | — | НЕТ | get-wifi-fw.sh — да |

## Тач
| Модуль | Что | Статус | Доказательство | Исходник/сборка | Публ. | До релиза |
|---|---|---|---|---|---|---|
| nvtbb-disp (текущий) | наш KMDF+HID, bit-bang SPI GPIO8–11 | работает; WDT-перезаливки FW в простое (~12/8 мин на rel12); края/поворот не проверены | снимок 11-08 1c779ea8 = work/dev/signed/nvtbb-disp.sys; unsigned f381bb15; «тач OK» NEXT 11-12 | work/dev/nvtbb-disp/nvtbb.c, build-nosign.sh | после удаления fw.h (1,2 МБ)/fwz.h (1,8 МБ) Novatek | оставить mkfwz.py + загрузку из файла пользователя; лицензия (протокол из GPL Xiaomi) [г] |
| nvtbb-atomic | кандидат против WDT | не испытан | signed c045bea5, unsigned 638a9d03, src 74842957 | work/dev/nvtbb-atomic | как disp | A/B 10 мин, счёт fw wdt reset |
| прочие nvtbb | история | — | rel12 87283cf1, d0fix dfe249fa, A/B/C/D c8dc4fb0/f90ef84e/b738bac2/52957b91 | — | нет | архив |

## USB и связь
| Модуль | Что | Статус | Доказательство | Исходник/сборка | Публ. | До релиза |
|---|---|---|---|---|---|---|
| elishusb (device) | наш не-PnP (qscratch VBUS override) | device работал 11-01..05; host/OTG не проверен | снимок 11-08 8658c529 (a6 3bbcc047 не стоит) | data/share/src/elishusb/elishusb.c ecdb8a10 (соответствие не проверено) | да | OTG; README 1.1 обещает OTG-клавиатуру без подтверждения |
| elishlink | наш сервис SYSTEM: EXEC/PUT/GET по USB без аутентификации | Running Auto (11-08); хеш exe неизвестен | elishdiag.txt:774; кандидаты 7d5d0502, a4 17a9b6d5, src b7f23930, work/dev/fixes/elishlink 50003dd4 | build.sh | с оговоркой (дыра) | не включать по умолчанию; elink.py/kdeem.py можно |
| elishnt r10 | наш наблюдатель (чтение) | работает (11-08), acceptance 26/26 | снимок 11-08 451a03d3 | work/dev/team-elishnt-r10/src, build-elishnt.ps1 | осторожно (смещения в qcpep) | r8 73f0818f НЕ ставить (WHEA 0x124); r9 6185e876, r7 83f407f4 безопасны |

## data/xe/elish-release
- elish-drivers-1.0 2 (дубль Finder), elish-drivers-1.1 + zip cc8664b2 (11-01, 52 файла). Внутри: nvtbb rel12 87283cf1 (с FW Novatek), elishpcie e2b84df7 (до GPIO20), qcwlan 0300fd24 патченый, msdriver/ (WHQL+wlanfw20.mbn, m3.bin, bdwlan — вендорское), elishbat 438e1532, uefi/Mu-elish-v5h.img a5390083, install/uninstall.cmd, retry.ps1, get-wifi-fw, src/ (nvtbb, elishpcie c9227377, elishbat, PcieInitDxe 07e18063). CAT нет.
- zip ≠ папка (wifi-retry.ps1 правлен после zip). README «FW не входит» — ложно.
- Раздавался «группе» по журналу (memory/project-elish-mu-silicium.md:35,52), артефакта отправки нет.
- Для GitHub непригоден. Рядом локальный git data/xe/elish-windows/.git (1 коммит 014ce65 от 11-02, .gitignore исключает *.pfx/*.key/*.sys/*.img) — брать структуру, не историю (автор коммита — реальное имя/e-mail).

## Последние рабочие версии
nvtbb-disp 1c779ea8; elishnt r10 451a03d3; elishwav p3c 00ad4bb9; elishpcie 8ae143f6; elishusb 8658c529; elishipcc d19d01a7; qcwlan 0300fd24; BT — пакет PLAN-FINAL (4701eed9, 6a17caed, 9874090b), что стоит — неизвестно; elishlink — неизвестно.

## Блокеры публикации
1. Серийник ELISH_SERIAL в КАЖДОМ образе UEFI (androidboot.serialno в cmdline) и в data/xe/elish-windows/uefi/Resources/DTBs/elish.dtb; также logcat_boot.txt.
2. MAC: tools/wifi-mac/set-mac.cmd, logcat, docs/memory/project-elish-mu-silicium.md.
3. IP: tools/touch/rps.sh, data/xe/elish-windows/tools/ssh/*, data/xe/elish-link/kdeem.py:56.
4. Имя/e-mail: автор коммита data/xe/elish-windows/.git; /Users/<имя> в patch_adsp.py, qcpep/patch_qcpep_adsp.py, Ghidra project.prp/.gbf, *.ghidra.log; localuser в d5-audio/p3b,p3c/build.log, wifi-uefi/build-*.log.
5. Ключи вне secrets/: data/xe/elish-wifi/{elish-sign.pfx,leaf.cer,root.cer}; data/xe/elish-gpu/work/v2j-20261103/{elish-test-root-2015.pem,.cer,signing-chain.pem}; ~/nvtbb-cert2 (WSL).
6. Вендорские FW/бинарники: fw.h/fwz.h (Novatek), fwblob.h (Cirrus), data/xe/elish-fw (280 МБ), ADSP mbn, elish-wifi/{fw-qca6390,msupd,qcw-pkg}, elish-audio/{drivers,apr/bin,qcpep,aeb/bin} (вкл. AudioEndpointBuilder.dll+PDB MS), elishpcie-gpio20/winsdk/.
7. Сторонний код: data/share/drv/kona/.git (WOA-Project), drv/linux-ref, drv/nt36523_win, elish-wifi/ref/linux-6.6, cs35l41/ref (GPL).
8. Безопасность: elishlink (RCE от SYSTEM), ssh-listen.ps1.

## Не проверено
Установленные хеши на устройстве (elishwav DriverStore, qcuart/qcbtfmuart, elishlink.exe, BTH0); вариант PcieInitDxe и SSDT_BT v4 в текущем образе (Mu-elish-dcvs1-pep12c-soid3.img e3a1ea06 по tools/boot/boot-pep12c.sh); SPDX/лицензии; сборка из исходников; elishusb src↔bin. Агент один раз видел имена файлов в secrets/ (содержимое не читал).
