# Очередь упорядочивания

Приоритет: P0 — блокирует достоверную работу; P1 — высокий эффект и низкий риск;
P2 — после выбора канона.

## P0

- [x] Сформировать машинно-проверяемый реестр подсистем: canonical/source
  candidates, builders, artifacts, tests, authority state and status are in
  `SOURCE-REGISTRY.json`; boundary/caller overlays cover the current workspace.
- [ ] Утвердить владельцев и lifecycle для 42 registry modules. Они намеренно
  остаются `null/pending` в `MODULE-OWNERSHIP.json` до explicit approval, а не
  выводятся из `authorityState`.
- [x] Формализовать классы каталогов `source`, `experiment`, `release`, `evidence`,
  `vendor`, `tool`, `backup` и проверку границ в registry. `classPolicy` версии 1
  в `SOURCE-REGISTRY.json` связывает физический prefix с допустимыми ролями;
  `verify-source-registry.ps1` теперь также проверяет containment 415 paths,
  полный каталог 54 task verifier scripts и 150 top-level JSON/PS1/MD artifacts;
  nested artifacts outside `quarantine` are forbidden and currently count `0`;
  root operational files are catalogued separately by
  `ROOT-OPERATIONS-BOUNDARY.json` and remain `never-auto-run`;
  `AGENTS.md`, `CLAUDE.md`, `START.md` and the three `docs/` safety documents
  are registered as evidence/handoff paths;
  `run-offline-regression.ps1`
  воспроизводит 53 safe checks. Это registry-boundary gate, не
  массовая переклассификация старого workspace.
- [x] Добавить machine-enforced authority state: registry требует явный
  `authorityState`/`canonicalPath` и запрещает канон для unresolved/external/
  investigation-модулей. Решение зафиксировано в `DECISIONS.md`.
- [x] Зафиксировать исключения для персональных данных, ключей, прошивок и
  серийных номеров до любого публичного релизного действия: policy source
  `RELEASE-EXCLUSIONS.json`, audit и machine gate требуют manual review и не
  открывают `secrets/` или бинарные/firmware contents автоматически.
- [x] Удалить активную копию воспроизводимого WDK/SDK cache из `chg-ctl5` после
  проверки 1098/1098 exact files и reconstruction guard; копия сохранена в
  task quarantine, `chg-ctl6` оставлен как retained cache, сборки и исходники
  не выполнялись; stale `p1u` caller исправлен отдельным offline-срезом.
- [x] Добавить производное представление каталога подсистем без копирования
  путей: `verify-subsystem-catalog.ps1` строит source/build/artifact/test view
  из `SOURCE-REGISTRY.json`; `MODULE-OWNERSHIP.json` добавляет path-free
  approval overlay для всех 42 module IDs и явно сообщает pending
  owner/lifecycle. `pending`/`approved` поля и полное покрытие registry
  проверяются как schema invariants; `-RequireComplete` остаётся approval gate.
- [x] Зафиксировать license/attribution boundary: `LICENSE-BOUNDARY.json` и
  `verify-license-boundaries.ps1` проверяют три roots и две обязательные
  attribution-записи; automatic deletion запрещён, manual review обязателен.

## P1 — независимые офлайн-задачи

- [x] Сопоставить `release/drivers/*` с `data/share/src/*` по содержимому,
  build-скриптам и документации для `elishpcie`; итог — `ELISHPCIE-AUDIT.md`.
  Caller-сверка добавлена в `ELISHPCIE-CALLERS-AUDIT.md` и
  `ELISHPCIE-CALLERS.json`; base помечен historical, GPIO20 — active local,
  release — derived export. Полная миграция отложена до решения о каноническом
  источнике.
- [x] Сверить callers для `elishbat` и `elishbl`: `elishbat` подтверждён как
  `chg-ctl6 → pack1 → service` с побайтно эквивалентным release-исходником;
  `backlight2` для `elishbl` помечен `candidate-unconsumed`, поскольку release
  остаётся отдельным источником. Evidence — `ELISH-POWER-AUDIT.md`, два
  манифеста callers и общий `verify-elish-power-callers.ps1`.
- [x] Развести USB-контуры `elishusb`, `elishlink` и `elishotg`: исторические
  копии и `work/dev/fixes` помечены отдельно, `elishotg` не считается заменой
  device-драйвера. Evidence — `USB-LINK-AUDIT.md`, manifest и
  `verify-usb-link-entrypoints.ps1`; удалений и деплоя не было.
- [x] Проверить границу ACPI/UEFI: broad ACPI tree отделён от release slice,
  UEFI local shadows сравнены (`12` общих файлов, `14` дополнительных в
  `data/xe/elish-windows/uefi`), external WSL authority сохранён. Evidence —
  `ACPI-UEFI-AUDIT.md`, manifest и `verify-acpi-uefi-boundary.ps1`.
- [x] Расширить registry на все пять offline GPU patcher families: qcdx,
  qcpep, dsdt, qcwlan и Bluetooth. `GPU-PATCHERS-ENTRYPOINTS.json` проверяет
  entrypoints/reports; qcdx дополнительно покрыт 35-edge chain gate. Signed,
  acceptance и device scope не объявляются источниками.
- [x] Добавить release provenance boundary: все 9 верхнеуровневых зон `release/`
  покрыты 12 группами; доказанные touch/elishpcie/elishbat/ACPI equivalence
  проверяются отдельно, `elishbl` остаётся `unresolved-provenance`.
- [x] Проверить release consumers: локальные Markdown-ссылки разрешаются
  относительно документов; 25 ссылок проходят, broken links не найдены.
  Проверка ограничена навигацией и не подменяет signing/device validation.
- [x] Закрепить coverage для незакрытых authority states: `OPEN-DECISIONS.md`
  содержит вопрос и безопасный следующий шаг для 6 unresolved/candidate/
  active/external модулей; `verify-open-decisions.ps1` ломается при пропуске.
- [x] Выделить неохваченные same-name clusters `elishipcc`, `PcieInitDxe` и
  `elishtsens`: 40 файлов проверены hash-gate, 10 equivalence-групп и 2
  separation-проверки; различающиеся IRQ/UEFI/EPSS варианты не слиты.
- [x] Закрыть registry coverage для оставшихся верхнеуровневых
  `data/share/src`: `cs35probe`, `TouchProbe`, `elishdod`, старые WaveRT и
  nvtbb-ветки. `UnregisteredCount=0`; новые diagnostic/KMDOD варианты не
  объявлены production authority.
- [x] Ввести semantic overlay для смешанного `data/xe`: все 23 top-level дерева
  классифицированы в `DATA-XE-BOUNDARY.json`, gate проходит с полным покрытием;
  boot/firmware/device-tool/release-artifact зоны не объявлены source authority.
- [x] Разобрать платформенные ветки `elishepss`, `qcgpio`, старый `elish-pep`
  patcher и `elish-sensors/SLPI`: 41 файл, 9 equivalence-групп и 4
  separation-проверки покрыты `PLATFORM-SUBSYSTEMS.json` и
  `verify-platform-subsystems.ps1`; caller evidence добавлена в
  `PLATFORM-CALLERS-AUDIT.md`, EPSS ownership, GPIO package, qcpep chain и
  SLPI compatibility оставлены открытыми.
- [x] Развести Bluetooth/WLAN composite tree: vendor baselines, QCA6390
  patchers, Microsoft/Kona packages, firmware and release wrappers покрыты
  `WIRELESS-SUBSYSTEMS.json`; 22 файла, 2 equivalence-группы и 4 separation-
  проверки проходят, package/firmware/UEFI authority оставлена открытой.
- [x] Закрепить исторические `data/xe/elish-cpuidle`, `elish-power` и
  `elish-touch-test` отдельным evidence-gate: 15 файлов, duplicate
  `kd-idle.txt` и 4 distinct touch artifacts проверяются без исполнения.
- [x] Ввести semantic overlay для 19 непосредственных каталогов `data/share`:
  vendor BSP, own source, package, artifact и tool roles покрыты
  `DATA-SHARE-BOUNDARY.json`/`verify-data-share-boundary.ps1`.
- [x] Ввести boundary-gate для 114 непосредственных каталогов `work/dev`:
  `WORK-DEV-BOUNDARY.json` явно разделяет patch-chain, registry-referenced
  (22) и inventory-only (55), а также protected-excluded состояния; `signed`
  не читается и не исполняется. Gate не объявляет канон и не разрешает
  удаления.
- [x] Развести семейство `elishbat` на диагностическую цепочку `chg-probe*` и
  управляющую `chg-ctl*`: `CHG-FAMILY.json` фиксирует 10 source nodes, семь
  lineage edges, SHA-256 `chg-ctl6` ↔ release и фактических callers `pack1`;
  `verify-chg-family.ps1` не запускает build/install/sign/device/KD.
- [x] Развести `elishbl` по поколениям `data/share/src`, `backlight`,
  `backlight2`, `backlight3` и release: `BACKLIGHT-FAMILY.json` доказывает две
  exact-equivalence пары, оставляет `backlight2` candidate-unconsumed и
  помечает четыре live/deploy script как `not-executed`.
- [x] Усилить thermal/EPSS ownership boundary: `THERMAL-OWNERSHIP.json` и
  `verify-thermal-ownership.ps1` теперь перечисляют четыре потенциальных
  writers, требуют `maxConcurrentWriters=1` и фиксируют unresolved
  `ExitBootServices → Windows` handoff; это не выбирает runtime owner и не
  запускает deploy/device path.
- [x] Развести `elishnt`/`team-elishnt-*` lineage: `ELISHNT-FAMILY.json`
  фиксирует 8 source nodes, 6 lineage edges, exact r7/r8 copy и staged
  `pack2` caller; r10 остаётся latest evidence, не canonical authority.
- [x] Ввести узкую semantic boundary для шести оставшихся `wifi-*` каталогов:
  `WIFI-EXPERIMENT-BOUNDARY.json` отделяет registry-referenced candidates от
  diagnostic/device/UEFI evidence и требует `not-executed`.
- [x] Развести sleep-наблюдение: `SLEEP-FAMILY.json` отделяет кандидат-источник
  `work/dev/aoss-stats` от `sleep-*` tooling и legacy `pack1` consumers;
  одинаковый SYSTEM helper hash-gated, device/power/registry actions не
  выполнялись.
- [x] Развести GPU experiment family: `GPU-EXPERIMENT-FAMILY.json` отделяет
  два `elishgpu` source candidates, qcdx patch lineage и GPU/ACPI/PEP evidence;
  три общих helper-файла hash-gated, `work/dev/signed` не читался.
- [x] Сопоставить offline callers GPU-кандидатов: `GPU-EXPERIMENT-CALLERS.json`
  фиксирует `pack2` как consumer обоих выходов (`elishgpu-a.sys` и
  `elishgpu-d.sys`), исторические restore logs как evidence и отсутствие
  canonical public source; `verify-gpu-experiment-callers.ps1` требует
  раздельные source hashes и `not-executed` boundary.
- [x] Сопоставить callers sleep-observation: `SLEEP-OBSERVATION-CALLERS.json`
  фиксирует `aoss-stats` как единственный source candidate, `pack1` как
  package/rollback chain, runtime observers и `pack2` log consumer.
  `verify-sleep-observation-callers.ps1` подтверждает `Sleep_*` contract и
  exact duplicate helper, но запрещает удаление до миграции package producer.
- [x] Зарегистрировать ранее неохваченный `work/dev/elishpep` как отдельный
  `driver.elishpep` module: 6 paths, явный `active-investigation` state,
  open-decision coverage и safety-precondition/companion edges к EPSS, TSENS и
  qcpep; deployment/runtime authority не объявлялась.
- [x] Зарегистрировать внешний GLINK runtime boundary как `driver.qcglink`:
  3 vendor/stale-copy paths и documented `runtime-interface` edges от audio и
  IPCC bridge; `qcadcm` оставлен evidence-only без прямого consumer call.
- [x] Довести до registry ранее только inventory-only активные boundaries:
  `d3-pep`/`qcpep-lpi` в `platform.qcpep-patcher`, `elishpep-lab` в
  `driver.elishpep`, `nvtbb-atomic`/`nvtbb-idlepoll` в `driver.touch`,
  `smmu-hupcf` в `gpu-patchers` и новый read-only `driver.elishobs`;
  все остаются offline/active-investigation, без signing/device execution.
- [x] Замкнуть variant-level provenance guards для `qcpep-lpi`, `smmu-hupcf`,
  `nvtbb-atomic`/`nvtbb-idlepoll` и `elishpep-lab`: input/output hashes,
  exact-diff/compile-flag/safe-default checks и `not-executed` policy. При этом
  исправлен отсутствовавший `-DNVT_FIX_IDLEPOLL` в default idlepoll build и
  локально пересобран unsigned output; signed/live flows не выполнялись.
- [x] Разобрать WaveRT-копии `elishwav`, `elishwav-dsp`, `elishwav.pre-dsp` и
  `elishwav.bak-42270d52`: выделить общие файлы и доказанные различия. Офлайн-
  результат — `WAVE-RT-AUDIT.md`; p3c пока не перенесён в публичный канон.
- [ ] Закрыть WaveRT package/config contract: `AUDIO-PACKAGE-AUDIT.md` доказал,
  что текущие INF не задают `DspEnable/DspMask/DspLife`; выбор значений и
  изменение signed package требуют продуктового решения. `AUDIO-ENTRYPOINTS.json`
  и `verify-audio-entrypoints.ps1` теперь отдельно проверяют caller-цепочку и
  возвращают `ContractStatus=INCOMPLETE`, пока решение не принято.
  `WAVE-RT-CONTRACT.json` теперь является machine-readable unresolved contract;
  audit также показывает конфликт `pack1` (`DspLife=0`) с p3c default (`1`),
  а verifiers запрещают канонический claim и неполные profile fields.
  `verify-audio-entrypoints.ps1 -RequireComplete` теперь явно блокирует
  незамкнутый contract, тогда как обычный режим остаётся структурным audit.
- [x] Зафиксировать package-level provenance для `pkg-elishwav`, `pkg-elishwav-v2`
  и одиночного `pkg-elishwav-dsp`: `AUDIO-PACKAGES.json` проверяет SHA-256,
  INF/CAT/SYS closure и четыре equivalence-группы. Это не выбирает canonical,
  не объявляет DSP-файл installable и не запускает install/sign/deploy.
- [x] Разделить pre-Windows `EpssPerfDxe` и Windows `elishepss` по execution
  boundary; exact-equivalence и unresolved EPSS ownership зафиксированы в
  `PLATFORM-SUBSYSTEMS.json`.
- [x] Развести `data/share/tools/nbdsrv` и `nvtspi` в read-only provenance
  overlay; внешний `nbdsrv` input и отсутствие доказанных `nvtspi` callers
  остаются явными, без запуска бинарников.
- [x] Разделить `data/share/i2c/qci2c` и `cs35probe.sys`: внешний пакет,
  diagnostic artifact, INF/SYS/CAT closure и source-to-artifact uncertainty
  теперь проверяются отдельным `I2C-AUDIT.json`.
- [x] Закрепить `data/share/gpu` как retained binary pool: 24 signed/unsigned
  artifacts и 12 семейств проверяются hash/size/PE gate без signing/deploy.
- [x] Разложить смешанный `data/share/win` functional boundary: 102 файла,
  6 непересекающихся групп, без ложного выбора единого canonical owner.
- [x] Сделать caller coverage explicit для dependency graph: 10 конкретных
  caller-групп и 32 machine-checked uncovered records, включая WLAN
  installer/retry contract, без global-absence claim.
- [x] Зафиксировать WLAN mutable-state ownership без ложного выбора канона:
  `WLAN-STATE-OWNERSHIP.json` покрывает qcwlan package variants, installer
  copies, `elishpcie\\Mode` writers, partial uninstall и observer; verifier
  проходит в `not-executed` режиме, шесть owner/package decisions остаются
  открытыми.
- [x] Добавить десять узких orchestration-контрактов в dependency evidence:
  package entrypoints для touch/battery, параметризованный ACPI install для
  IPCC, sleep observation, variant swaps и thermal-control writers;
  `ORCHESTRATION-CONTRACTS.json` оставляет пять runtime semantics unresolved
  там, где статическое доказательство слабее.
- [x] Зафиксировать error/retry/rollback semantics установочного контура:
  `ERROR-RETRY-CONTRACTS.json` покрывает семь bounded/error/idempotence records,
  swallowed exit codes, partial cleanup и девять product decisions; verifier
  требует `not-executed` и не меняет runtime scripts. Независимое ревью
  добавило explicit decisions для caller override/`-Now`, stale backups и
  uninstall quiesce; verifier усилился UTF-8 и line-range/required-field
  checks и representative-copy scope cross-check с WLAN inventory; runtime
  scripts не менялись.
- [x] Зафиксировать observability ownership без ложного runtime owner:
  `OBSERVABILITY-CONTRACTS.json` покрывает четыре sleep/WLAN artifact paths,
  шесть writers и четыре readers, а `driver.elishobs` явно остаётся без
  persistent artifact; verifier требует уникальные paths, явных writers/readers
  и `owner=null` до approval.
- [x] Зафиксировать shared IPCC interrupt state без назначения владельца:
  `AUXILIARY-SUBSYSTEMS.json` описывает `GSIV 0x105`, участников и evidence;
  `verify-auxiliary-subsystems.ps1` требует unresolved/not-executed/null-owner.
- [x] Расширить responsibility overlay на `data/xe`: 23/23 top-level trees
  получили explicit module/boundary mapping и нулевые canonical claims.
- [x] После переноса cache исправить подтверждённого stale caller: `p1u`
  использует retained `chg-ctl6/.toolchain`, а `verify-patch-chain.ps1` и
  `verify-toolchain-cache.ps1` проверяют отсутствие ссылки на `chg-ctl5`,
  retained header SHA и разделённые migration/build/device execution states.
- [x] Разобрать семейство `nvtbb`, `nvtbb-diag`, `nvtbb-garbage`, `nvtbb-wdt` и
  определить, какие варианты являются тестами, а какие — кандидатами канона.
  Офлайн-сравнение файлов выполнено; результат `NVTBB-AUDIT.md`. Сопоставление
  функций, compile-time различий и callers зафиксировано в
  `NVTBB-FUNCTION-AUDIT.md` и `NVTBB-CALLERS-AUDIT.md`.
- [x] Для `work/dev/p1*` и `p2*` построить цепочку входной версии → патчер → выход,
  чтобы новые итерации не зависели от неименованных промежуточных файлов.
  Офлайн-карта `PATCH-CHAIN-AUDIT.md` построена; для p2a..p2k добавлен gate,
  а p2f..p2j переведены с opaque `work/releases/gpu-p2e-stable` на
  `work/dev/p2e` с сохранением output hashes. Gate расширен на p1d..p1z,
  включая merge/alternative/reference edges; текущий прогон `PASS`, 35 edges.
- [x] Для `nvtbb` перевести или явно пометить историческими 8 найденных групп
  исполняемых входов; manifest — `NVTBB-ENTRYPOINTS.json`, caller evidence —
  `NVTBB-CALLERS-AUDIT.md`, gate — `verify-nvtbb-entrypoints.ps1`.
- [x] Добавить офлайн-проверку утечек секретов/серийников в релизный срез без чтения
  содержимого `secrets/`; результат — `RELEASE-HYGIENE-AUDIT.md` и
  `audit-release-hygiene.ps1`.

## P2 — после решений владельца

- [ ] Перенести выбранное UEFI-дерево из WSL в явный проектный источник.
  Migration-prep guard уже проверяет локальные shadows, но остаётся BLOCKED
  без внешнего commit/hash-manifest и выбора variant authority.
- [x] Явно разделить релизные лицензии и границы вендорских файлов:
  `LICENSE-BOUNDARY.json` теперь требует `boundaryMode=explicitly-separated`,
  три disjoint boundary groups и `mergeAllowed=false`; ручная публикационная
  проверка и deletion gate по-прежнему обязательны.
- [ ] Удалить заменённые исторические копии после подтверждения всех вызывающих
  сторон и воспроизводимой проверки.

## Запрещено делать автоматически

- Удалять `work/dev/*`, архивы, образы, `.sys`, прошивки или старые логи по одному
  лишь признаку дублирования.
- Делать планшетную проверку частью офлайн-миграции.
