# EL ARM64, GPU0 REV_0D1E, 13 Dec 2026 (+04)

One authorized QCDX attempt began at 00:28:16.8073359. Install selected oem7.inf and requested no reboot; PnP reported Code 43, ProblemStatus 0. A local SYSTEM task restored BasicDisplay/display.inf and OK, then was removed. No firmware or power changes.

The 16 MiB ETL spans 00:28:09.006953 through 00:28:16.031207: it reached capacity 0.776 seconds before the switch, with 139,885 DxgKrnl and zero QCDX events. It cannot identify the failing ICB branch.

Offline replay of DxgKrnl keyword mask 0x40000001: reference 26,844 to 2,732 and all 24 requested records retained (138/139/494/549); new idle segment 139,885 to 47,661, so it is still noisy. IDs 105/106/113/262 removed in both captures. Candidate filter not tested live. Use bounded circular mode, verify the session just before switching and demand trace data after the switch marker. Do not rerun without approval. Exact ICB return branch remains unknown.
