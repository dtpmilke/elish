# EL / Adreno 650: ICB prerequisite, Dec 13 2026

No tablet changes. This analysis uses the pinned qcpep that was verified on EL and a pinned archival AOP table, not the live command database.

- The ICB initialization walks a 25-entry shared resource group plus a second six-entry group. Every name must resolve to data in the command database. Any lookup error returns false before registering /icb/arbiter. Without that resource the graphics client's creation can return null and the node-count callback returns 0xC0000001.
- In the archived firmware table, SN14 and SN15 are missing from the shared group. They occur at indexes 23 and 24. If the live table matches, the first necessarily failing lookup (assuming earlier lookups succeed) is SN14.
- Two-name replacement is not valid as a repair: SN15 -> SN11 duplicates an existing SN11 (a different SM8150 node). Extending the alias chain makes the names unique in the model but does not validate votes, mapping, initialization, PCIe or power. The earlier nine-name build also passes membership and uniqueness and was not a safe boot.
- Separate live hypotheses: missing database resource/base, registration not completed, client creation fails despite registered resource, or later route count/table failure. Distinguish them with a limited observation, not by forcing a success flag.

A future separately authorized debug session should first verify both driver hashes and revision; read initial states and pointer slots before changing the graphics binding (PEP RVAs 0x1D4EA4, 0x1D4E74, 0x1D4E78), then capture the GPU client result at 0x455D4 only if needed. A specific absent entry requires observing the lookup of the live table or its return, not inferring it from Code 43. No breakpoints, driver packages, registry, or boot changes performed.
