# EARLY1 — SMMU before recorded HFI failures, 18.11.2026

Baseline p1x unchanged, SHA1 1E2BEA090AA2BFAA3925CDAAE9D50B048A19B931, Authenticode Valid. Same UEFI e3a1ea06, Windows26100.4349, USB-off / DisableExternal4 profile. Service gate confirmed Stopped/Start4/noOverride/noArmed/Guard0. Only observation changed; no driver, firmware, UEFI or OS replacement.

## Actual run and measurement defects

Service boot15:25:04, arm Start3/flush+BCD sequence verified, reboot15:30:00. Initial KD prep accepted30/rejected0, then automatic g. The original conditional breakpoint used &&, which offline validation failed to reject. Live KD MASM rejected it at an unrelated logger call (w0=1ae3, LR=qcdx+297808). Target remained stopped during correction, about two minutes. This is a timing confound; this run is not a clean stability comparison.

Root verified current registers, sent a read-only nested .if condition probe (COND-FALSE-ID), replaced bp14 with nested .if and confirmed bl14. No debugger restart, no forced g. Separate g15:37:57. Capture builder also converted seven guards to nested .if, validated before continuation. Corrected capture SHA256339698d44f674d5f3aa9b894287e51d02db13f190e6e0aa1aa1eb29317c4ec27. Independent review EARLY1-ARTIFACT-REVIEW.md distinguishes structural validation from real expression proof. Future root preset uses nested .if, SHA256fb710e32260264be18936efbb69fe1f689e20134fd8cb2069a3a8d76f5da50b5; old review-folder preset is not runnable.

## Evidence

First trapped event after correction was CP-ERR / render SMMU, FAR9_02fb0000. SMMU capture completed15:39:54, three rings verified; observer cleared12/14 and sent g separately. Raw transcript and blobs work/runs/early1-20261118-*.

Independent logger-review/EARLY1-CHRONOLOGY.md: SMMU L0 contains37 nonzero40-byte records, no497. Post L0 contains57 records; its first37 are byte-identical to SMMU L0. All four497 events, seqe5/e6/e7/e8 from callsite2bec5c, are in the new suffix after SMMU/recovery. Earlier retained CP-hang/error events are present. This supports SMMU-first ordering in this captured window, not a universal causal order across every previous run.

Manual short break-in and existing host-only snapshot completed15:40:34, sizes verified, separate g15:40:35. Tag early1-post-20261118 is explicitly post-SMMU, not an HFI-timeout trap. H counter4/start18; Q0 four pending commands e5..e8, Q1/Q2 drained. Post GMU RX/ACK ends at e4 under the documented retained-ring ordering assumptions. The post counter cannot be projected back to the earlier SMMU state.

## Shutdown and remaining work

End15:41:02 confirmed CANCEL Start4, FLUSH ok, noStartOverride, clean shutdown scheduled. Android wait70 timed out while KD remained running. Repeated cancel again confirmed Start4/flush. Root confirmed break-in and requested !stacks/!locks; sender timed out but command continued. Exact final ACK was subsequently observed after1037 threads and8179 locks scanned (6 held). Full output preserved in work/runs/early1-20261118-shutdown-full-final.log. A Ctrl+C helper was sent while waiting; later Ctrl+Break helper reported failure while the command completed; neither is credited as proof of successful interruption. No new KD command was sent until final ACK and prompt were observed.

Shutdown still had not completed. After saved evidence and twice-confirmed Start4/flush, root used emergency .reboot with AllowDanger15:47:34; consumed/boot_changed1→2 confirmed. Android ELISH_SERIAL boot_completed1 subsequently confirmed. This was an emergency reset, not clean shutdown. No experimental driver was installed: baseline remains p1x. No user physical intervention was required.

Next: resolve concrete SMMU translation/address evidence before another retention patch. Full passive CM3 execution/fault-state capture is not ready. Logger77c can expose an already-read DTCM breadcrumb on a separate boot-timeout path, but this is not the observed497 HFI path and not a continuous heartbeat.
