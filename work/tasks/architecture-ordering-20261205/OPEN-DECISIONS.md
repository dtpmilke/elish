# Незакрытые архитектурные решения

Этот файл не выбирает канонический источник и не разрешает подпись, установку
или работу с устройством. Он фиксирует только вопросы, без ответа на которые
нельзя безопасно удалять дубли или объявлять candidate/external tree каноном.

## driver.elishpcie

- Status: `unresolved`; base и GPIO20-ветка остаются разными evidence.
- Evidence: `ELISHPCIE-CALLERS-AUDIT.md`, `ELISHPCIE-CALLERS.json`.
- Question: оставить `work/dev/elishpcie-gpio20` unsigned source для derived
  release export или сделать `release/drivers/elishpcie` самостоятельным
  canonical source?
- Safe next step: при отсутствии решения сохранить обе ветки и добавить только
  единый offline build entrypoint для кандидата.

## driver.elishbat

- Status: `unresolved`; CHG/pack/service-цепочка эквивалентна release, но
  документация также описывает PWR/A1 divergence.
- Evidence: `ELISH-POWER-AUDIT.md`, `ELISHBAT-CALLERS.json`.
- Question: какая power-ветка является поддерживаемой target-конфигурацией?
- Safe next step: не удалять base, `chg-ctl6` или release до выбора target и
  повторной проверки callers.

## driver.elishbl

- Status: `unresolved`; `backlight2` candidate не имеет доказанного consumer,
  release остаётся отдельным источником.
- Evidence: `ELISH-POWER-AUDIT.md`, `ELISHBL-CALLERS.json`.
- Question: promote/reject `backlight2`, либо сохранить release как отдельную
  поддерживаемую ветку?
- Safe next step: оставить обе ветки; не переносить и не удалять файлы по
  совпадению имени.

## driver.audio

- Status: `candidate-unresolved`; strongest working candidate — `p3c`, public
  release boundary отсутствует.
- Evidence: `WAVE-RT-AUDIT.md`, `AUDIO-PACKAGE-AUDIT.md`.
- Question: значения `DspEnable/DspMask/DspLife`, лицензия и формат внешнего
  firmware input для публичного unsigned package.
- Safe next step: не менять INF/CAT и не экспортировать p3c до продуктового
  решения; после него добавить один public build entrypoint и повторить audit.

## driver.qci2c

- Status: `external`; `data/share/i2c/qci2c` is a complete Qualcomm
  INF/SYS/CAT package for `ACPI\\QCOM2511`, but local producer and supported
  deployment authority are not proven.
- Evidence: `I2C-AUDIT.json`, `data/share/i2c/qci2c/qci2c8250.inf`.
- Question: is this package an accepted external prerequisite for the
  diagnostic `driver.cs35probe`, and which vendor/version is supported?
- Safe next step: retain the package as external evidence; do not rebuild,
  sign, install, or replace it from the local tree without vendor provenance.

## driver.qcglink

- Status: `external`; vendor `qcglink8250` publishes the GLINK device/interface
  consumed by audio and the IPCC bridge, but its local package provenance is
  not a project-owned implementation.
- Evidence: `data/share/adsp/pkg/glink`,
  `data/share/src/elishaud/glink_client.h`,
  `data/share/src/elishwav/glink_client.h`.
- Question: какой vendor/package identity и version являются поддерживаемым
  GLINK runtime contract для audio/IPCC, и нужен ли reviewed local snapshot?
- Safe next step: сохранять external boundary и проверять только interface/
  provenance evidence; не объявлять локальные reverse-engineering artifacts
  заменой vendor runtime.

## driver.elishipcc

- Status: `candidate-unresolved`; code, INF и build script побайтно совпадают в
  трёх деревьях.
- Evidence: `AUXILIARY-SUBSYSTEM-AUDIT.md`, `AUXILIARY-SUBSYSTEMS.json`.
- Question: является ли IPCC bridge поддерживаемой частью audio contract, и кто
  владеет общей линией `GSIV 0x105` вместе с `qcpep`?
- Safe next step: сохранять один logical source cluster, но не включать Mode 2,
  ACPI IRQ SSDT или public package без согласованного PEP/ACPI контракта.

## gpu-patchers

- Status: `active-investigation`; registry не объявляет deployment authority.
- Evidence: `GPU-PATCHERS-ENTRYPOINTS.json`, `PATCH-CHAIN-AUDIT.md`,
  `SMMU-HUPCF-AUDIT.json`.
- Question: какой patcher family и какой output contract можно считать
  поддерживаемым после завершения текущего расследования?
- Safe next step: продолжать только offline chain/equivalence checks; не
  смешивать patchers с signed/acceptance/device outputs.

## uefi

- Status: `external`; live authority остаётся во внешнем WSL Mu-Silicium tree.
- Evidence: `ACPI-UEFI-AUDIT.md`, `ACPI-UEFI-BOUNDARY.json`.
- Question: нужен ли reviewed snapshot/import в локальный проектный source tree?
- Safe next step: считать локальные деревья shadows; не продвигать ни одно в
  canonical без отдельного export decision и сверки.

## uefi.pcieinitdxe

- Status: `active-investigation`; base, BT-enabled copy и три Wi-Fi experiments
  разделены hash-gate.
- Evidence: `AUXILIARY-SUBSYSTEM-AUDIT.md`, `AUXILIARY-SUBSYSTEMS.json`.
- Question: какой вариант `PcieInitDxe` и какой внешний UEFI tree являются
  поддерживаемой комбинацией с `elishpcie`?
- Safe next step: не смешивать GPIO20, U1 и WLAON изменения и не объявлять
  `release/uefi` заменой исходника.

## driver.elishtsens

- Status: `unresolved`; release/D4 — read-only baseline, `thermal-ctl*` меняют
  поведение и потенциально владеют EPSS writes.
- Evidence: `AUXILIARY-SUBSYSTEM-AUDIT.md`, `AUXILIARY-SUBSYSTEMS.json`.
- Question: поддерживается только чтение TSENS или thermal-control3 с
  `ThermCtl=1`, и кто является единственным владельцем EPSS state?
- Safe next step: не удалять baseline и не публиковать thermal candidate до
  выбора policy/owner; hash-gate продолжать на всех вариантах.

## driver.elishpep

- Status: `active-investigation`; PEP candidate coordinates EPSS writes and
  TSENS policy but is not a supported deployment authority.
- Evidence: `work/dev/elishpep/README.md`,
  `work/dev/elishpep/scripts/deploy_elishpep.ps1`,
  `THERMAL-OWNERSHIP.json`, `ELISHPEP-LAB-AUDIT.json`.
- Question: является ли `elishpep` единственным поддерживаемым владельцем
  EPSS/TSENS policy, и какие companion contracts с `elishepss`, `elishtsens`
  и `qcpep` должны быть обязательными?
- Safe next step: продолжать только offline review/tests; не запускать
  deploy/rollback/verify scripts и не менять registry, signing или device state.

## driver.elishobs

- Status: `active-investigation`; read-only observer is built offline but is
  unsigned, uninstalled, and has no package or runtime authority.
- Evidence: `work/dev/elishobs/REPORT.md`, `work/dev/elishobs/INSTALL.md`,
  `work/dev/elishobs/build-elishobs.ps1`.
- Question: нужен ли этот observer как поддерживаемый диагностический модуль,
  и какой owner/lifecycle должен ограничивать его MMIO snapshot contract?
- Safe next step: оставить только offline review/build evidence; не выполнять
  install/cmd/kd/device flow и не добавлять его в public package без отдельного
  approval.

## uefi.epssperfdxe

- Status: `unresolved`; `data/share/EpssPerfDxe` and the Windows UEFI shadow
  are byte-equivalent, but pre-Windows EPSS ownership is not selected.
- Evidence: `PLATFORM-SUBSYSTEMS.json`, `PLATFORM-SUBSYSTEM-AUDIT.md`.
- Question: should this DXE remain an independent pre-Windows owner, or be
  coordinated with the Windows `elishepss`, thermal policy, or `elishpep`?
- Safe next step: retain both shadows and do not change EPSS MMIO policy or
  package/deploy the DXE until ownership is decided offline.

## driver.elishepss

- Status: `unresolved`; три Windows-копии `elishepss` эквивалентны, но UEFI
  `EpssPerfDxe` и thermal/elishpep-кандидаты имеют другую границу владения EPSS.
- Evidence: `PLATFORM-SUBSYSTEM-AUDIT.md`, `PLATFORM-CALLERS-AUDIT.md`,
  `PLATFORM-SUBSYSTEMS.json`, `QCPEP-LPI-AUDIT.json`,
  `work/dev/d3-pep/REPORT.md` and `work/dev/qcpep-lpi/patch_qcpep_lpi.py`.
- Question: кто является единственным поддерживаемым владельцем EPSS state —
  legacy `elishepss`, thermal policy или новый `elishpep`?
- Safe next step: не менять Start/Parameters и не переносить драйвер между
  деревьями; сначала выбрать ownership policy офлайн.

## driver.qcgpio

- Status: `candidate-unresolved`; vendor baseline, SM8250 patcher и patched
  artifact разведены hash-gate.
- Evidence: `PLATFORM-SUBSYSTEM-AUDIT.md`, `PLATFORM-CALLERS-AUDIT.md`,
  `PLATFORM-SUBSYSTEMS.json`.
- Question: какой бинарный/INF-пакет и какая PDC-опция являются поддерживаемым
  GPIO baseline для дальнейших потребителей?
- Safe next step: не считать `qcgpio.patched.sys` заменой vendor baseline и не
  запускать patcher/signing flow без отдельного решения.

## driver.bluetooth

- Status: `unresolved`; vendor `qcbtfmuart` baseline is equivalent across local
  copies, but QCA6390 requires layered UART/HCI/NVM variants and a separate
  power-management experiment.
- Evidence: `WIRELESS-AUDIT.md`, `WIRELESS-SUBSYSTEMS.json`.
- Question: какая комбинация UART/HCI/NVM/ACPI и power policy является
  поддерживаемой QCA6390 Bluetooth boundary?
- Safe next step: не смешивать release wrapper с локальными patchers и не
  принимать `bt-d3` гипотезу за подтверждённый runtime contract.

## driver.wlan

- Status: `active-investigation`; Kona, Microsoft Update, qcw-pkg and patched
  qcwlan inputs differ, while UEFI/firmware/retry behavior is cross-module.
- Evidence: `WIRELESS-AUDIT.md`, `WIRELESS-SUBSYSTEMS.json`.
- Question: какой qcwlan package/firmware + PcieInitDxe/elishpcie combination
  является воспроизводимым и публично поддерживаемым?
- Safe next step: сохранять package variants раздельно, не запускать
  patch/sign/install flow и не объявлять `qcw-pkg` заменой QCA6390 package.

## platform.qcpep-patcher

- Status: `active-investigation`; старый `elish-pep` и d3c patcher имеют общий
  generator, но разные `patch_qcpep.py` entrypoints.
- Evidence: `PLATFORM-SUBSYSTEM-AUDIT.md`, `PLATFORM-CALLERS-AUDIT.md`,
  `PLATFORM-SUBSYSTEMS.json`.
- Question: какая qcpep patch chain является актуальной и как она соотносится
  с текущим `release-patchers/qcpep` chain?
- Safe next step: сохранять варианты и сравнивать только offline; не выполнять
  patcher, подпись или установку.

## platform.sensors-slpi

- Status: `unresolved`; SLPI plan объединяет firmware, ACPI, PEP, registry и
  Kona sensor packages, но критерии совместимости не подтверждены.
- Evidence: `PLATFORM-SUBSYSTEM-AUDIT.md`, `PLATFORM-CALLERS-AUDIT.md`,
  `PLATFORM-SUBSYSTEMS.json`.
- Question: существует ли воспроизводимая безопасная sensor/SLPI package
  boundary для elish, или дерево остаётся историческим экспериментом?
- Safe next step: оставить дерево read-only evidence; не запускать
  `patch_slpi_pep.py`, `resign_adsprpc.sh`, registry scripts или device steps.

## driver.cs35probe

- Status: `candidate-unresolved`; source, INF, build helper и install helper
  совпадают с Windows shadow.
- Evidence: `AUXILIARY-SUBSYSTEM-AUDIT.md`, `AUXILIARY-SUBSYSTEMS.json`.
- Question: сохранять `cs35probe` только как diagnostic/SPB probe или включать
  его в поддерживаемый audio bring-up package?
- Safe next step: не считать probe consumer- или release-driver authority и не
  связывать его автоматически с WaveRT/CS35 firmware.

## uefi.touchprobe

- Status: `active-investigation`; v3/v4/v5 probe sources совпадают между двумя
  локальными UEFI trees.
- Evidence: `AUXILIARY-SUBSYSTEM-AUDIT.md`, `AUXILIARY-SUBSYSTEMS.json`.
- Question: какой UEFI tree/version является воспроизводимым diagnostic
  baseline, если probe снова понадобится?
- Safe next step: сохранять версии как evidence и не включать TouchProbe в
  production UEFI или touch release.

## driver.elishdod

- Status: `candidate-unresolved`; отдельный KMDOD display-only source содержит
  локальный `elish_bl.cxx` backlight integration.
- Evidence: `AUXILIARY-SUBSYSTEM-AUDIT.md`, `AUXILIARY-SUBSYSTEMS.json`.
- Question: является ли `elishdod` поддерживаемым display path, и как он
  соотносится с qcdx и WDM `elishbl`?
- Safe next step: не объявлять его заменой GPU или backlight driver и не
  исполнять его signing-bearing build script.

## driver.elishnt

- Status: `unresolved`; eight observer variants exist, with an exact r7/r8 copy
  and later r8c/r8d/r8e/r9/r10 source changes. `pack2.ps1` stages multiple
  named artifacts but is not a public package authority.
- Evidence: `ELISHNT-FAMILY-AUDIT.md`, `ELISHNT-FAMILY.json`,
  `work/dev/pack2/pack2.ps1`.
- Question: какой elishnt variant, если вообще какой-либо, является
  поддерживаемым observer contract и владельцем его qcpep/ntoskrnl boundary?
- Safe next step: сохранять source variants раздельно, проверять callers и
  acceptance text offline; не запускать `pack2.ps1`/`pack2-push.sh`, не читать
  `work/dev/signed` и не объявлять r10 каноном.

## sleep-observation

- Status: `candidate-unresolved`; `work/dev/aoss-stats` is the only isolated
  candidate source, while measurement/readiness tools and pack1 observers
  overlap without a proven migration target.
- Evidence: `SLEEP-FAMILY-AUDIT.md`, `SLEEP-FAMILY.json`, and the existing
  `work/dev/aoss-stats/REPORT.md`.
- Question: should `sleep-measure` plus the read-only part of `sleep-ready`
  replace the legacy `pack1` sleep observers, and which reviewed artifact (if
  any) may establish a canonical `elishsleepst` source?
- Safe next step: keep the helper copies hash-gated, review actual callers and
  result consumers offline, and do not run installation, power, registry,
  sleepstudy, signing, KD, or device actions.

## gpu-experiment-family

- Status: `active-investigation`; `elishgpu` and `elishgpu-d` are distinct
  source candidates, while qcdx patch trees and GPU/ACPI/PEP branches are
  derived or evidence-only boundaries.
- Evidence: `GPU-EXPERIMENT-FAMILY-AUDIT.md`,
  `GPU-EXPERIMENT-FAMILY.json`, and `GPU-PATCHERS-ENTRYPOINTS.json`.
- Question: which `elishgpu` source, if any, owns the supported root-observer
  contract, and are the qcdx p1/p2 outputs diagnostic-only or part of a reviewed
  package chain?
- Safe next step: map actual offline callers and package consumers; keep
  unsigned artifacts separate, do not read `work/dev/signed`, and do not run
  build, signing, KD, ACPI, deployment, or device actions.
