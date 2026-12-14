# Completion audit — architecture ordering

Дата среза: 2026-12-05. Этот документ не объявляет цель завершённой; он
сопоставляет критерии из `goal-objective.md` с текущими доказательствами и
явно перечисляет остаточные пробелы.

| Критерий | Состояние | Доказательство / остаток |
|---|---|---|
| Единственный источник истины | Частично | `SOURCE-REGISTRY.json` — единственный path registry; WaveRT, UEFI и external/vendor provenance всё ещё имеют unresolved authority. |
| Каноническая реализация | Частично | `chg-ctl5/.toolchain` мигрирован из active tree после exact equivalence; audio/GPU/UEFI/history variants сохранены, потому что replacement/caller proof не завершены. |
| Глубокие модули и ясная ответственность | Частично | Все 42 registry modules имеют `responsibility`; публичные стабильные интерфейсы и границы для всех модулей не доказаны. |
| Высокая связность / слабая связанность | Частично | caller/equivalence/separation audits покрывают выбранные families; глобальный граф зависимостей и отсутствие циклов ещё не доказаны. |
| Локальность изменений | Улучшено, не завершено | audio guards получают paths из registry; release/toolchain policies централизованы; оставшиеся package/owner decisions ещё требуют нескольких файлов. |
| Удаление заменённой сложности | Частично | Удалён только подтверждённый active duplicate toolchain; historical/license/vendor copies удерживаются по policy, пока нет replacement + caller-absence + provenance proof. |
| Машинно соблюдаемая архитектура | Частично | Safe offline regression `53/53` проходит; verifier catalog, root-operations boundary and acceptance matrix дополнительно защищены static gates; WaveRT честно `INCOMPLETE`, UEFI migration `BLOCKED`, `-RequireComplete` блокирует owner/lifecycle gaps. |
| Полная карта архитектуры, callers и ownership | Частично | Registry: 42 modules / 399 paths; normalized graph covers all 42 module nodes, 50 lineage-evidence edges, 41 caller groups (including GPU/pack2, sleep/package/observer, elishpep safety mappings and WLAN installer/retry), 23 module evidence records / 47 module-evidence module references and 23 explicit cross-module contract edges; WLAN mutable-state, orchestration, error/retry and observability contracts are explicitly mapped without selecting unresolved owners; caller coverage is explicit for 10 covered + 32 uncovered records, but global absence is not claimed; dependency evidence remains partial and ownership fields отсутствуют (`OwnersAssigned=0`). |
| Сохранение функций и внешних контрактов | Не доказано полностью | Device/build/signing/KD не запускались; package, UEFI и runtime contracts требуют product/external evidence. |

## Current gates

- Current offline regression: `53/53` task verifiers exit 0; wide patch-chain verifier
  не запускался, потому что читает protected `work/dev/signed`.
- `run-offline-regression.ps1` воспроизводит тот же host-only набор, проверяет
  реальные exit codes и явно исключает только `verify-patch-chain.ps1`.
- `ARCHITECTURE-ACCEPTANCE.json` machine-checks 10 acceptance criteria and 12
  objective scope layers; current matrix has `CompletionClaimed=false` and 62
  existing evidence paths.
- Registry task-slice catalog covers all 150 top-level JSON/PS1/MD artifacts;
  recursive scan reports `NestedTaskArtifacts=0` outside `quarantine`.
- Root operations catalog covers 19 root `.ps1/.cmd/.bat/.py/.sh` files with
  `policy-gate`, `not-executed` and `never-auto-run`; no root operation was run.
- `MODULE-OWNERSHIP.json` содержит 42 explicit pending records;
  `verify-subsystem-catalog.ps1` машинно требует полного покрытия registry,
  пустых owner/lifecycle для `pending` и обоих полей для `approved`;
  `-RequireComplete` ожидаемо блокируется на owner/lifecycle approval и
  неполном evidence coverage.
- License boundary inventory is now drift-checked per declared root
  (`1/17/0` license-like files) and machine-enforced as three explicitly
  separated boundary groups with `mergeAllowed=false`; the vendor-audio zero
  count is documented as current evidence, not treated as deletion or provenance approval. Exact
  duplicate inventory currently reports `0` groups / `0` files, and root/
  attribution paths are containment-checked.
- Auxiliary state ownership now includes the shared IPCC `GSIV 0x105` contract;
  participants are explicit, but the operational owner remains unresolved.
- `audit-audio-package.ps1` и `verify-audio-entrypoints.ps1` структурно
  проходят, но contract status остаётся `INCOMPLETE`; entrypoint verifier
  печатает отдельный `StructuralResult=PASS`, а `-RequireComplete` завершается
  с code 2. `WAVE-RT-CONTRACT.json` дополнительно содержит два
  `unapproved` decision options и четыре acceptance conditions, не выбирая
  профиль и не изменяя package.
- `verify-error-retry-contracts.ps1` проходит в Windows PowerShell 5.1 и
  проверяет UTF-8, обязательные policy/assertion fields и фактические line
  ranges; семь runtime records и девять product decisions остаются
  `documented-gap`/unresolved.
- `verify-uefi-migration-prep.ps1` проверяет локальные shadows и возвращает
  `BLOCKED` до external commit/hash-manifest; gate также запрещает
  `canonicalClaim`, сверяет status с readiness, проверяет containment всех
  metadata paths, подтверждает `4/4` observed image hashes, machine-records
  the PcieInitDxe/Wi-Fi variant decision as `unapproved` and blocks
  `-RequireReady`.
- `verify-dependency-graph.ps1` теперь отвергает malformed edge kinds, unknown
  statuses, edges without evidence и unresolved `depends-on`; текущий graph
  остаётся `PARTIAL` с 23 candidate/contract edges и нулём подтверждённых
  dependency edges; recorded contract graph cycle check также даёт `0` cycles;
  все unresolved edges теперь требуют явный rationale;
  disposition всех 42 modules закрыт как 20 direct-edge,
  14 evidence-only, 12 policy-boundary и 0 unclassified non-policy.
- Blocking behavior is verified, not inferred: `verify-dependency-graph.ps1
  -RequireComplete` exits `2` for partial coverage; `verify-audio-entrypoints.ps1
  -RequireComplete` exits `2` with missing `DspEnable/DspMask/DspLife`; and
  `verify-uefi-migration-prep.ps1 -RequireReady` exits `2` because external
  export commit/hashManifest metadata is missing while all four observed local
  image hashes match.
- `verify-thermal-ownership.ps1` проверяет четыре potential EPSS writers,
  `maxConcurrentWriters=1` и unresolved UEFI→Windows handoff; это static policy
  evidence, не runtime ownership proof.
- `verify-license-boundaries.ps1` возвращает `DeletionCandidates=0` и
  `ManualReview=required`.
- Exact-copy review не нашёл кандидата, удовлетворяющего одновременно
  equivalence, caller absence, provenance и authorization; deletion/recoverable
  move остаются запрещены policy. `HISTORICAL-TREES.json` теперь machine-enforces
  эти четыре proofs, `currentAction=none`, manual review и
  `recoverableMoveAllowed=false`.

## Remaining high-value work

Current backlog audit finds exactly four unchecked items: 42-module
owner/lifecycle approval, the WaveRT product/package decision, external UEFI
export provenance, and historical deletion only after all proofs converge.
`verify-subsystem-catalog.ps1 -RequireComplete` currently rejects the first
item with all 42 owners and 42 lifecycle fields pending, plus expected
evidence gaps for modules without a proven source/build/artifact role.

1. Получить явное owner/lifecycle решение и заполнить approval gate, не выводя
   его из `authorityState`.
2. Получить product decision по WaveRT profile и закрыть INF/package/CAT
   contract в отдельном offline slice.
3. Получить внешний UEFI export identity/hash-manifest и variant decision.
4. Только после этих решений повторно проверить historical copies и выполнить
   новые deletion batches, если replacement/callers/provenance доказаны.
5. Построить полный dependency graph/cycle check для оставшихся subsystem
   families; текущий `DEPENDENCY-GRAPH.json` — только partial normalized
   evidence и прямо не заявляет global cycle proof.
