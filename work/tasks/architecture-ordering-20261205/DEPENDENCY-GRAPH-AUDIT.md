# Normalized dependency graph

`DEPENDENCY-GRAPH.json` is a module-ID graph of already documented evidence,
not a semantic claim about every dependency in the repository. It references
the existing family/caller manifests instead of copying their paths into graph
nodes or edges.

`verify-dependency-graph.ps1` currently checks:

- unresolved candidate/variant/companion edges plus documented ownership
  contracts;
- lineage evidence from CHG, backlight and elishnt family manifests;
- caller-group evidence from elishpcie, elishbat, elishbl, audio, nvtbb and
  the GPU experiment, sleep observation and WLAN installer/retry families;
- bounded orchestration contracts for package entrypoints, manual ACPI install,
  sleep observation, WLAN mutable-state ownership and unresolved control-plane
  observations and error/retry contracts;
- the documented 35-edge GPU patch chain and its existing verifier;
- registry resolution, evidence existence and protected-zone safety;
- normalized edge kind/status, non-empty evidence and the rule that a
  `depends-on` edge must be `documented`;
- cycle freedom for confirmed `depends-on` edges in this normalized graph.
- `-RequireComplete` requires both complete node coverage and complete
  dependency evidence; the current graph deliberately remains partial.

The current output is `GraphCoverage=PARTIAL`, `NodeCoverage=COMPLETE`,
`Nodes=42`, `DependencyEvidence=PARTIAL`, `DependencyEdges=0`,
`CandidateEdges=23`, `LineageEvidenceEdges=50`, `CallerEvidenceGroups=41`,
`ModuleEvidenceModules=47`, `ModuleEvidenceRecords=23`,
`EvidenceFiles=58`, `UnmodeledModules=0` (0 non-policy),
`DirectEdgeModules=20`, `EvidenceOnlyModules=14`,
`PolicyBoundaryModules=12`, `UnclassifiedModules=0`, and `Cycles=0`. It must continue to say
`GlobalCycleProof=NOT_CLAIMED` until all registry modules have explicit
dependency evidence. A PASS here is a regression guard for documented evidence,
not proof that the whole codebase is acyclic. `-RequireComplete` is the future
gate and currently exits 2 because dependency evidence remains partial.

The latest independent source-level review found no safe promotion to a
confirmed dependency edge: GLINK remains a runtime interface, while audio→IPCC,
audio→GPIO and cs35probe→qci2c remain candidate/unresolved. The graph therefore
stays conservative rather than converting interface or inventory evidence into
dependency claims. A separate review also confirms that WLAN→PCIe is an
installer/recovery contract and data-xe→touch/battery are package-entrypoint
orchestration, not consumer-to-dependency edges; all three remain qualified
contract edges.
