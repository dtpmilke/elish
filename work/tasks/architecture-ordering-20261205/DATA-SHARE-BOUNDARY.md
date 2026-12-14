# `data/share` semantic boundary

`data/share` is not one source tree. Its 19 immediate directories are split
between vendor BSP/packages (`drv`, `adsp`, `kona-rs`), own/candidate sources
(`src`, `elishepss`, `EpssPerfDxe`, `i2c`, `win`), audio package candidates,
historical artifacts, and tools/SDKs.

`DATA-SHARE-BOUNDARY.json` records this first-level distinction. The gate is
intentionally limited to immediate directory coverage; it does not read or
hash every vendor binary and does not promote a package to a canonical source.
`src` remains separately covered by the source registry; the overlay prevents
that fact from hiding the other top-level roles.

Two mixed children now have narrower guards. `AUDIO-PACKAGES.json` records
WaveRT package closure/provenance without selecting a canonical package, while
`TOOLS-AUDIT.json` keeps `nbdsrv` and `nvtspi` as separate non-canonical tools;
the latter verifies four static `nbdsrv` callers and the `/proc/NVTSPI` provider
contract without executing either binary.

The `i2c` child is also split by responsibility: `I2C-AUDIT.json` treats
Qualcomm `qci2c` as an external complete package and `cs35probe.sys` as a
source-to-artifact-unproven diagnostic output. Neither path gains local
canonical or deployment authority.

The `gpu` child is a retained binary pool rather than a source root.
`GPU-DATA-SHARE-AUDIT.json` inventories 24 files in 12 signed/unsigned
families with hashes and PE-header checks; it deliberately makes no producer,
canonical, signing, or deployment claim.

The mixed `win` child is not assigned one runtime module. `WIN-STAGING-AUDIT.json`
classifies all 102 files into six non-overlapping functional groups and maps
only the proven NVTBB, USB-link, and TouchProbe slices to existing modules.
