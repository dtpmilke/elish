# Решения

## 2026-12-05 — начать с карты, а не с переноса файлов

Решение: первый раунд ограничен офлайн-инвентаризацией и документацией границ.

Причина: рабочее пространство не является единым Git-репозиторием; внутри есть
источники, релизный срез, вложенные Git-деревья, эксперименты, доказательства,
вендорские материалы и резервные копии. Наблюдаемые одноимённые файлы имеют как
совпадающее, так и различающееся содержимое, поэтому механическая дедупликация
небезопасна.

Следствие: первая реализационная миграция будет выбрана только после реестра
вызывающих сторон и правил сборки конкретной подсистемы.

## 2026-12-05 — authority state обязателен в source registry

Решение: каждое registry-модуль теперь имеет `authorityState` и
`canonicalPath`. Gate допускает canonical path только для доказанных состояний
(`documented-source`, `candidate-with-public-export`, `release-slice`) и
запрещает его для `unresolved`, `candidate-unresolved`, `external`,
`active-investigation` и `policy-gate`.

Причина: свободного текста `authority` недостаточно, чтобы отличить канон от
кандидата, внешнего источника или незавершённого решения; это оставляло риск
случайной сборки из экспериментальной копии.

Следствие: текущий registry честно оставляет `elishpcie`, `elishbat`,
`elishbl`, audio, GPU и UEFI без локального канона, а проверенный public touch,
ACPI slice и documented USB sources получают явные canonical paths.

Дополнительный invariant: каждый module/equivalence path должен быть contained
в workspace и не пересекать protected zones; текущая проверка охватывает 415
path references.

`verify-source-registry.ps1` также сверяет task slice с registry: все 53
`verify-*.ps1` зарегистрированы, включая сам registry verifier и
`verify-patch-chain.ps1`.

## 2026-12-05 — unresolved graph edges require an explicit rationale

Решение: любая graph edge со статусом `unresolved` обязана содержать
непустой `rationale`; это не превращает contract/candidate в runtime dependency.
GLINK/IPCC verdict зафиксирован именно так: audio напрямую получает внешний
GLINK API, `elishipcc` маршрутизирует IPCC/GSIV, а ownership `GSIV 0x105` с
qcpep остаётся unresolved. `depends-on` по-прежнему требует documented edge.

Отдельно verifier считает циклы по всем 23 явно записанным contract/candidate
edges; текущий результат `RecordedContractCycles=0`. Это не подменяет
`GlobalCycleProof=NOT_CLAIMED`, потому что неохваченные семантические связи всё
ещё не доказаны.

## 2026-12-05 — release provenance is a separate policy boundary

Решение: `release/` не считается единым каноническим исходником. Каждая из 9
верхнеуровневых зон получает provenance-статус (`derived-equivalent`,
`selected-slice`, `release-wrapper`, `release-separate` или unresolved), а
доказанные equivalence проверяются отдельным gate.

Причина: release содержит одновременно исходники драйверов, patcher wrappers,
UEFI overlays, документацию и отдельные host/OTG компоненты. Сведение их к
одному source tree скрывало бы реальные границы и расхождения.

Следствие: публикационная карта может пройти структурную проверку, не объявляя
`elishbl`, внешний UEFI или release-specific `elishotg` каноническими заменами.

## 2026-12-05 — unresolved decisions must have explicit coverage

Решение: unresolved, candidate-unresolved, active-investigation и external
модули обязаны иметь запись в `OPEN-DECISIONS.md` с вопросом и безопасным
следующим шагом; это проверяет `verify-open-decisions.ps1`.

Причина: одного `authorityState` недостаточно, если открытая причина блокировки
растворяется в свободном тексте и теряется при передаче сессии.

Следствие: gate не выбирает канон и не меняет source/package/device state, но
ломается при добавлении незадокументированного unresolved-модуля.

Verifier дополнительно требует уникальный module heading, допустимый status,
непустые Evidence/Question/Safe next step и существующие contained evidence
paths (67 checks) для каждого из 26 decision sections.

## 2026-12-05 — auxiliary same-name clusters stay separate by function

Проверены `elishipcc`, `PcieInitDxe` и `elishtsens`. Побайтно одинаковые файлы
объединены только как equivalence evidence; различающиеся варианты сохранены
отдельными experiment/candidate paths. `PcieInitDxe` и `elishtsens` не получили
canonical path, а `elishipcc` получил `candidate-unresolved`.

Причина: у IPCC есть общий IRQ/ACPI/PEP контракт, у UEFI есть несколько
аппаратных последовательностей питания, а thermal-ctl варианты меняют владельца
EPSS state. Хеш-совпадение не доказывает одинаковую архитектурную роль.

Проверка: `verify-auxiliary-subsystems.ps1` — 40 файлов, 10 equivalence-групп,
2 separation-проверки; только offline.

В тот же срез добавлены `cs35probe`, `TouchProbe` и `elishdod`, а также ранее
неохваченные каталоги WaveRT и nvtbb. `cs35probe`/`TouchProbe` имеют
побайтно-эквивалентные локальные shadows; `elishdod` остаётся отдельным KMDOD
кандидатом. После расширения gate проверяет 69 файлов и 19 equivalence-групп;
`data/share/src` больше не содержит незарегистрированных верхнеуровневых
source-каталогов.

## 2026-12-05 — data/xe needs a semantic overlay

Решение: не считать физический prefix `data/xe/` достаточным описанием роли.
`DATA-XE-BOUNDARY.json` классифицирует все 23 непосредственных дерева как
source/patcher/tool/vendor/artifact/evidence/external-shadow, а
`verify-data-xe-boundary.ps1` требует полного покрытия.

Причина: в одном prefix одновременно лежат UEFI shadows, boot images, firmware,
device tools, release artifacts и рабочие подсистемы. Перемещение или массовая
переклассификация сейчас была бы опаснее, чем явная граница.

Следствие: overlay только предотвращает появление новых бесхозных top-level
деревьев; он не разрешает подпись, загрузку, деплой или удаление.

## 2026-12-05 — platform-adjacent trees remain explicit variants

Решение: `elishepss`, `qcgpio`, legacy `elish-pep` patcher и `elish-sensors`
получают отдельный manifest/gate, а не присоединяются молча к GPU, audio или
ACPI authority. Byte-identical copies фиксируются как equivalence evidence;
различающиеся EPSS, qcpep и patched-binary варианты остаются раздельными.

Причина: `elishepss` конкурирует за EPSS ownership с thermal/elishpep
кандидатами; qcgpio отделяет vendor baseline от SM8250 patch output; SLPI
смешивает ACPI, firmware, PEP и packages с неподтверждёнными критериями.

## 2026-12-05 — active work/dev variants enter existing module boundaries

Решение: `work/dev/d3-pep` и `qcpep-lpi` относятся к существующему
`platform.qcpep-patcher`; `elishpep-lab` — к `driver.elishpep`,
`nvtbb-atomic`/`nvtbb-idlepoll` — к `driver.touch`, а `smmu-hupcf` — к
`gpu-patchers`. Новый `driver.elishobs` зарегистрирован отдельно как
read-only observer, потому что у него собственный build/INF/report boundary.
Ни один из этих путей не получает canonicalPath или runtime/package authority;
подпись, установка, device и KD остаются вне scope.

## 2026-12-05 — variant provenance is stronger than directory naming

Решение: для `qcpep-lpi`, `smmu-hupcf`, `nvtbb-atomic`/`nvtbb-idlepoll` и
`elishpep-lab` добавлены отдельные offline manifests/verifiers. Они фиксируют
входные и выходные SHA-1, patch bytes или compile flags, safe defaults и
`not-executed` state; пустой `callers` означает отсутствие доказанного runtime
consumer, а не глобальное доказательство отсутствия ссылок. В `nvtbb-idlepoll`
исправлен default build flag `-DNVT_FIX_IDLEPOLL`, после чего unsigned output
пересобран локально. Signed artifacts, install, deployment и live checks не
являются acceptance evidence.

Проверка: `verify-platform-subsystems.ps1` — 48 файлов, 10 equivalence-групп и
5 separation-проверок, только offline. Signing-bearing helpers, device steps,
boot и live KD не выполняются.

## 2026-12-05 — wireless composite trees are not one source

Решение: `data/xe/elish-bt` и выбранные части `data/xe/elish-wifi` получают
отдельную wireless boundary. Vendor driver baselines, QCA6390 patch layers,
Microsoft/Kona packages, firmware and release wrappers не объединяются по
имени файла или историческому успеху на устройстве.

Причина: Bluetooth имеет последовательные UART/HCI/NVM transformations и
отдельную D3-гипотезу; WLAN одновременно содержит несколько SoC/package
variants, firmware/BDF choices и зависит от уже разделённых PCIe/UEFI modules.

Проверка: `verify-wireless-subsystems.ps1` — 22 файла, 2 equivalence-группы,
4 separation-проверки, только offline. Сертификаты и signing-bearing paths не
читались и не исполнялись.

## 2026-12-05 — historical data/xe trees stay evidence-only

Решение: `elish-cpuidle`, `elish-power` и `elish-touch-test` не получают
подсистемную authority. Они покрываются отдельным `historical-trees` gate:
дублирующиеся notes сверяются, а тестовые `.sys` остаются отдельными
артефактами.

Причина: `fix-idle.ps1` может менять host power policy, `elish-power` смешивает
старые выходы/снимки/планы, а touch-test содержит несколько WDT/idle/diag
вариантов без активного builder caller. Общий prefix `data/xe` не превращает их
в source of truth.

Проверка: `verify-historical-trees.ps1` — 15 файлов, 1 equivalence-группа и
1 separation-проверка, только offline.

## 2026-12-05 — data/share has a semantic top-level boundary

Решение: immediate children `data/share` не трактуются как единый source root.
19 каталогов классифицированы как vendor, own source, package, historical
artifact или tool; `src` остаётся отдельной registry-covered source zone.

Причина: vendor Kona/ADSP trees, audio packages, SDKs, temporary outputs и
собственные источники физически соседствуют. Без overlay новые package/vendor
деревья могли выглядеть как canonical source.

Проверка: `verify-data-share-boundary.ps1` — 19/19 каталогов, только
immediate-child coverage; он не хеширует и не меняет vendor content.

## 2026-12-05 — WaveRT package variants remain separate candidates

Решение: `data/share/pkg-elishwav`, `data/share/pkg-elishwav-v2` и
`data/share/pkg-elishwav-dsp` не объединяются в один package source и не
получают canonical status. Для первых двух зафиксированы отдельные
INF/CAT/SYS closures; DSP-копия остаётся одиночным driver artifact без
подтверждённого producer и без installable-package claim.

Причина: v1 и v2 имеют разные INF/CAT/SYS hashes, при этом часть installer/
documentation файлов совпадает, а v2 driver совпадает с v1
`elishwav-propose.sys`. Эти факты полезны для будущего удаления дубликатов,
но не доказывают caller safety или сохранение runtime contract.

Проверка: `verify-audio-packages.ps1` — 3 packages, 2 complete closures,
4 SHA-256 equivalence checks, 0 claimed callers, deployment false.

## 2026-12-05 — tools are split by responsibility and remain non-canonical

Решение: `data/share/tools/nbdsrv` и `nvtspi` не объединяются в один tools
module и не объявляются source of truth. `nbdsrv` получает четыре static
caller checks, но их input остаётся внешним `/Volumes/elishbuild/...`; `nvtspi`
имеет только проверенный provider `/proc/NVTSPI` и нулевой заявленный caller.

Проверка: `verify-tools-audit.ps1` проверяет SHA-256, размеры, ELF64/class/data,
внешний caller path и provider contract; оба execution state — `not-executed`.

## 2026-12-05 — I2C vendor package is separate from CS35 diagnostic output

Решение: `data/share/i2c/qci2c` получает отдельную external responsibility
`driver.qci2c`; `data/share/i2c/cs35probe.sys` остаётся артефактом
`driver.cs35probe`, а не вторым source tree. Полная qci2c INF/SYS/CAT closure
зафиксирована, но локальный producer и vendor version authority не доказаны.

Проверка: `verify-i2c-audit.ps1` проверяет SHA-256, размеры, PE signatures,
INF contract (`ACPI\\QCOM2511`, service and catalog), source evidence и
`not-executed` state; install/sign/device actions отсутствуют.

## 2026-12-05 — GPU data/share is a retained binary pool

Решение: `data/share/gpu` остаётся отдельным artifact boundary под
`gpu-patchers`, а не source-of-truth или deployment input. 24 `.sys` файла
разбиты на 12 signed/unsigned families; hashes и PE signatures закреплены,
но producer, подписывающий authority и runtime replacement не выводятся из
имени файла или наличия пары.

Проверка: `verify-gpu-data-share-audit.ps1` — 24 artifacts, 12 families,
`canonical=false`, `executionState=not-executed`.

## 2026-12-05 — mixed Windows staging is decomposed, not promoted

Решение: `data/share/win` сохраняется как staging boundary с шестью
функциональными группами, а не как один новый модуль. NVTBB, USB-link и
TouchProbe имеют существующие module IDs; WinPE/vendor, hive/image tooling,
legacy binaries и logs остаются policy-boundary evidence до отдельного
provenance/caller решения.

Проверка: `verify-win-staging-audit.ps1` — 102 файла, 6 групп, 0
unclassified/overlapping files, `executionState=not-executed`.

## 2026-12-05 — data/xe top-level trees receive explicit responsibility mapping

Решение: `data/xe` остаётся semantic boundary, но каждый из 23 immediate
children теперь имеет machine-checked module/boundary mapping. Mixed trees
(`elish-audio`, `elish-wifi`, `elish-windows`) перечисляют несколько
ответственностей; protected, vendor и external trees привязаны к policy/external
modules. Это не выбирает canonical source и не разрешает relocation/deploy.

Проверка: `verify-data-xe-coverage.ps1` — 23/23 entries, 23 entries with
owners, 0 canonical claims.

## 2026-12-05 — canonical input for p2f..p2j

Проверка показала, что `work/releases/gpu-p2e-stable/qcdxkm8250-s4a-p2e.unsigned.sys`
и `work/dev/p2e/qcdxkm8250-s4a-p2e.unsigned.sys` имеют одинаковый SHA-256,
как и два `build_p2e.py`. Каноническим входом для следующих offline-патчеров
считается `work/dev/p2e`; `work/releases/gpu-p2e-stable` сохраняется как
исторический/релизный срез и не удаляется. В `p2f/p2g/p2h/p2i/p2j` изменён
только путь `SRC`.

## 2026-12-05 — generated chg-ctl5 toolchain cache is not source

Решение: active `work/dev/chg-ctl5/.toolchain` удалён после доказательства
полного равенства `work/dev/chg-ctl6/.toolchain` (1098 файлов, ноль отличий по
путям и SHA-256). Для recoverability копия перенесена в task quarantine;
`chg-ctl6` остаётся retained cache, а `data/share/winsdk/*.nupkg` — source
inputs.

Причина: это generated WDK/SDK cache, а не driver source или package contract;
`build-chgctl5.ps1` сам восстанавливает отсутствующие selected headers/libs из
vendor nupkg. Удаление active duplicate уменьшает стоимость workspace без
изменения callers, source, artifacts или device state.

Проверка: `verify-toolchain-cache.ps1` подтверждает удалённый active path,
retained/quarantine equivalence и reconstruction guard; build/sign/device не
запускались.

## 2026-12-05 — sleep and GPU experiment boundaries stay explicit

Решение: `work/dev/aoss-stats` остаётся единственным кандидатом-источником
`elishsleepst`, но не объявляется каноном; `sleep-measure`, `sleep-ready` и
`sleep-verify` являются tooling/evidence boundaries, а sleep-related `pack1`
файлы — legacy consumers. Для GPU `elishgpu` и `elishgpu-d` остаются двумя
разными source candidates; qcdx patch trees и GPU/ACPI/PEP ветки не становятся
release source автоматически.

Причина: источники C-драйверов различаются, callers и product contracts не
доказывают безопасную миграцию, а helper-копии совпадают только по отдельным
файлам. До решения владельца удаление или promotion создало бы скрытую
совместимость вместо уменьшения сложности.

Проверка: `verify-sleep-family.ps1` и `verify-gpu-experiment-family.ps1`
проверяют coverage, execution policy и exact helper equivalence; все device,
KD, signing и deployment paths остаются `not-executed`.

## 2026-12-05 — release hygiene is a policy gate, not publication approval

Решение: `RELEASE-EXCLUSIONS.json` является единым policy source для protected
zones, sensitive path/text heuristics и binary/firmware exclusions. Любая
публичная публикация требует manual review; автоматическая проверка не читает
`secrets/` и не объявляет бинарный или firmware artifact безопасным.

Причина: текстовый scan не может доказать отсутствие metadata, embedded
secrets, provenance или signing problems в binary/firmware files. Явная policy
граница предотвращает ложное ощущение безопасности и сохраняет запрет на
чтение protected zones.

Проверка: `verify-release-exclusions.ps1` и `audit-release-hygiene.ps1` — PASS;
release tree не изменялся.

## 2026-12-05 — subsystem catalog is derived, ownership is not inferred

Решение: не создавать второй manifest с копиями путей. `verify-subsystem-
catalog.ps1` строит logical view из `SOURCE-REGISTRY.json`, а
`MODULE-OWNERSHIP.json` содержит только module-ID approval overlay без путей.
Owner/lifecycle остаются `null/pending` до явного решения; `authorityState` не
переименовывается и не трактуется как lifecycle.

Проверка: inventory mode проходит для 42 модулей и 399 путей, overlay содержит
42 записи; `OwnersAssigned=0`, `LifecycleFields=0`, а `-RequireComplete`
намеренно остаётся approval gate и не объявляет текущий workspace complete.

Дополнительный инвариант: `pending` допускает только пустые owner/lifecycle,
`approved` требует оба поля, а каждый registry module обязан иметь ровно одну
overlay-запись. Это предотвращает частично одобренные записи без назначения
владельцев в текущем срезе.

## 2026-12-05 — retained toolchain caller repair

Решение: после recoverable move duplicate cache `p1u` использует
`work/dev/chg-ctl6/.toolchain`; retained `d3dkmddi.h` закреплён exact SHA-1.
Migration state отделён от build/device execution state, оба execution states
остаются `not-executed`.

Проверка: Python AST, retained header SHA, cache equivalence и stale-caller
guards проходят; full patch-chain verifier не запускался, поскольку он
читает защищённую `work/dev/signed`.

## 2026-12-05 — WaveRT contract remains explicit and unresolved

Решение: `WAVE-RT-CONTRACT.json` является machine-readable record двух
подтверждённых профилей: p3c code defaults `0/0xFF/1` и documented working
profile `1/4/1`. Ни один профиль не promoted в package authority. Package and
consumer paths выводятся из `SOURCE-REGISTRY.json`; `pack1` `DspLife=0`
фиксируется как конфликт с code default `1`.

Причина: INF sources не задают эти Device Parameters, а изменение signed
package без владельческого/product решения может изменить runtime semantics.

Дополнительный gate: контракт требует `canonicalClaim=false`,
`executionState=not-executed`, непустой `decisionRequired` для unresolved и
ровно поля `DspEnable/DspMask/DspLife` в обоих профилях. Это фиксирует границу
неопределённости, но не выбирает продуктовый профиль.

Проверка: `audit-audio-package.ps1` и `verify-audio-entrypoints.ps1` проходят
структурно, но честно возвращают `Result=INCOMPLETE`; у entrypoint verifier
`-RequireComplete` завершается с code 2. Build/install/sign/device не
выполнялись.

## 2026-12-05 — UEFI migration remains blocked on external identity

Решение: локальные `data/xe/elish-src` и `data/xe/elish-windows/uefi` остаются
shadows; `uefi` не получает canonicalPath. `UEFI-MIGRATION-PREP.json` фиксирует
внешнюю Mu-Silicium authority и обязательные review inputs, а
`verify-uefi-migration-prep.ps1` проверяет только локальные boundary paths.

Причина: внешний commit/export hash-manifest отсутствует, полный build lineage
через `Mu_Basecore.diff` не доказан, а PcieInitDxe/Wi-Fi variant authority не
выбран. Promotion или копирование сейчас создало бы ложный канон.

Проверка: guard проверяет 10 локальных paths и возвращает `BLOCKED`,
`executionState=not-executed`; `canonicalClaim=false`, status сверяется с
фактической готовностью export metadata, а `-RequireReady` возвращает code 2.
Все UEFI metadata paths дополнительно проходят protected-zone и workspace
containment checks.
Boot/BCD/boot_b, device, signing и nested Git не затрагивались.

Дополнение: локальный `blobs/MANIFEST.sha256` подтверждает hashes четырёх уже
собранных UEFI images, а README фиксирует baseline
`4bd8ae83bf37de41777f19e0777db70f59383a6d`. Это evidence целостности blobs,
и verifier теперь сверяет все четыре SHA-256 с фактическими image-файлами,
получая `ObservedUefiImageHashMatches=4`,
но не external export identity: manifest не привязан к коммитам подмодулей,
`Mu_Basecore.diff` или уникальному build/export ID. Эти поля добавлены как
`observedLocalEvidence`, но не подменяют обязательный `externalExport`.

## 2026-12-05 — license and attribution files are retained boundaries

Решение: license/NOTICE/COPYING files не считаются заменяемой сложностью по
одному совпадению имени или содержимого. `LICENSE-BOUNDARY.json` объявляет
ограниченный набор roots и обязательные release attribution checks;
`verify-license-boundaries.ps1` сообщает `DeletionCandidates=0` до manual
review/provenance решения.

Причина: upstream notices и GPL attribution имеют самостоятельную
redistribution/legal роль; replacement и caller absence не доказаны.

Проверка: offline inventory фиксирует `release=1`, `data/share/drv=17`,
vendor-audio root `=0` (всего 18) и две required attribution записи. Counts
теперь являются drift gate; exact-duplicate inventory сообщает
`DuplicateHashGroups=0` и `DuplicateFiles=0`. Stale-утверждение о наличии
файлов в vendor-audio исправлено. Это не является publication или
binary-provenance approval; roots и required attribution paths также проходят
protected-zone и workspace containment checks.

## 2026-12-05 — dependency graph is module-ID based and partial

Решение: graph nodes/edges используют только `SOURCE-REGISTRY` module IDs;
caller/lineage manifests подключаются как evidence, без копирования путей и
без искусственного cross-product caller-to-file edges. Candidate edges остаются
`unresolved`, а confirmed `depends-on` edges проходят cycle check.

Причина: существующие caller manifests часто задают group-level consumers, а не
точный файл; protected `work/dev/signed` нельзя протаскивать в новый graph.

Проверка: `verify-dependency-graph.ps1` — PASS, graph coverage `PARTIAL`, node
coverage `COMPLETE`, 42 nodes, dependency evidence `PARTIAL`, 50 lineage
evidence edges, 41 caller groups, 23 module evidence records / 47 module-evidence
module references, 23 explicit cross-module contract edges, 0 unmodeled modules,
0 normalized cycles;
`GlobalCycleProof=NOT_CLAIMED`.

Независимое source-level ревью audio/IPCC/I2C не нашло ни одного безопасного
повышения до confirmed `depends-on`: GLINK остаётся `runtime-interface`,
audio→IPCC и cs35probe→qci2c — candidate/unresolved. Поэтому graph data не
расширялся спорными рёбрами. Verifier дополнительно требует нормализованный
edge kind, статус `documented|unresolved`, evidence path и запрещает
`depends-on` со статусом `unresolved`; `-RequireComplete` дополнительно
требует `dependencyEvidenceMode=complete`, а не только complete node coverage.
Независимая проверка WLAN→PCIe и data-xe→touch/battery подтвердила, что это
recovery/package orchestration, а не runtime dependency; рёбра не повышаются.

Дополнительно `AUXILIARY-SUBSYSTEMS.json` фиксирует shared resource IPCC
`GSIV 0x105` с участниками `driver.elishipcc`/`platform.qcpep-patcher`,
`owner=null`, `status=unresolved` и `executionState=not-executed`.
Verifier требует evidence для `OWN_GSIV`, `OwnAop` и `NoIrq`, не выбирая
владельца interrupt line.

## 2026-12-05 — WLAN mutable state remains explicitly unresolved

Решение: `WLAN-STATE-OWNERSHIP.json` фиксирует шесть state records: десять
конкурирующих qcwlan INF variants, три installer copies, runtime writers
`elishpcie\\Mode`, partial uninstall cleanup и read-only inventory observation.
`verify-wlan-state-ownership.ps1` hash-gates две exact-copy группы и одну
намеренно различающуюся копию, проверяет static assertions и требует
`executionState=not-executed`.

Канон намеренно не выбран. Static evidence показывает overlap между release
installers, Wi-Fi retry и diagnostic PCIe scripts; product decisions нужны для
package/INF authority, installer path, `elishpcie` implementation and Mode
ownership, uninstall semantics и `FWFileName`/`andfw.mbn` contract.

Проверка: verifier — PASS, 6 states, 32 tracked paths, 6 unresolved decisions;
device, registry, install, signing, boot и live KD actions не выполнялись.

## 2026-12-05 — install error/retry behavior is evidence, not a hidden contract

Решение: `ERROR-RETRY-CONTRACTS.json` фиксирует семь error/retry/rollback
records без изменения install scripts: bounded touch/battery task waits,
Wi-Fi firmware hash policy, non-transactional installer mutation, bounded
`WiFiRetry`, post-success side effects и partial uninstall. Поля exit-code,
rollback и retry bounds сделаны явными; `executionState=not-executed` обязателен.

Канон поведения не выбирается автоматически. Семь records помечены
`documented-gap`, потому что фактическая реализация допускает swallowed errors,
best-effort cleanup или product-dependent success semantics. Все девять product
decisions оставлены открытыми. Независимое ревью выявило дополнительные
неявные semantics: caller-supplied `-Tries` не ограничен hard cap, `-Now`
пропускает initial settle, backup может быть stale, а uninstall не объявляет
quiesce активного retry. Они добавлены в manifest как explicit product
decisions; scope manifest теперь явно связывает representative copies с
`WLAN-STATE-OWNERSHIP.json` и перечисляет `1.0 2` как unresolved variant;
runtime scripts не менялись.

Проверка: `verify-error-retry-contracts.ps1` — PASS, 7 contracts, 5 modules,
9 product decisions; verifier теперь читает UTF-8, требует operation/retry/
assertions и проверяет заявленные line ranges. PASS подтверждён и через
Windows PowerShell 5.1.

## 2026-12-05 — observability artifacts remain owner-neutral

Решение: `OBSERVABILITY-CONTRACTS.json` фиксирует четыре внешних artifact
paths, шесть writers и четыре readers для sleep/WLAN, но не назначает runtime
owner. `driver.elishobs` явно имеет пустой persistent-artifact set, потому что
это read-only register observer без log writer. При нескольких writers status
остаётся `ambiguous`; при одном writer owner всё равно `null` до approval.

Проверка: `verify-observability-contracts.ps1` — PASS, 4 artifacts, 1 empty
artifact module, `executionState=not-executed`; device/runtime state не
проверялись.

## 2026-12-05 — EPSS writer set remains unresolved

Независимое ревью подтвердило четыре потенциальных writer-а для EPSS `+0x320`:
`thermal-ctl3`, legacy `elishepss`, `elishpep` и pre-Windows `EpssPerfDxe`.
`THERMAL-OWNERSHIP.json` теперь требует полный static writer set,
`maxConcurrentWriters=1` и отдельный unresolved handoff через
`ExitBootServices`; это не выбирает владельца и не доказывает runtime state.

Проверка: `verify-thermal-ownership.ps1` — PASS, 4 writers, 3 legacy guards,
`PhaseHandoff=unresolved`, `ExecutionPolicy=not-executed`.

## 2026-12-05 — deletion gate remains closed after exact-copy review

Независимый аудит exact-copy families не нашёл безопасного deletion или даже
recoverable move: backlight, CHG и ELISHNT имеют callers; sleep helper прямо
помечен `NOT-AUTHORIZED-BEFORE-PACKAGE-MIGRATION`; release provenance и WLAN
ownership остаются unresolved. `LICENSE-BOUNDARY.json` требует manual review,
а `docs/COMMANDS.md` допускает только заранее подготовленный allowlist move.
Следовательно, hash/equivalence similarity не является разрешением на удаление.

## 2026-12-05 — sleep package helper retained until producer migration

Решение: `work/dev/aoss-stats` остаётся единственным sleep source candidate;
`work/dev/pack1` фиксируется как package/install/rollback consumer,
`pack1`/`sleep-ready` — runtime observers, а `pack2` — log consumer.
`aoss-stats/elishsleepst_system.cmd` и `pack1/elishsleepst_system.cmd`
остаются exact-equivalent, но duplicate deletion запрещена до миграции
package producer, потому что package scripts читают `C:\elish\pkg`.

Проверка: `verify-sleep-observation-callers.ps1` — PASS, 4 groups,
`CanonicalPublic=UNRESOLVED`, `Deletion=NOT-AUTHORIZED-BEFORE-PACKAGE-MIGRATION`,
`ExecutionState=NOT-EXECUTED`.
