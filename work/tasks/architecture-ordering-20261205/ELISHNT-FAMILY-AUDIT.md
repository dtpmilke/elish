# `elishnt` experiment family audit

## Result

The workspace contains eight distinct source nodes from the historical base
through r10. `team-elishnt-r8` is an exact SHA-256 copy of `elishnt-r7`; the
other r8c/r8d/r8e/r9/r10 nodes are distinct source variants. The reports record
the main lineage edges, including r8e → r9 → r10.

`ELISHNT-FAMILY.json` and `verify-elishnt-family.ps1` check source hashes, line
counts, report presence, declared lineage tokens, the exact r7/r8 copy, and the
staged `pack2.ps1` references to r6 through r10. `pack2.ps1` and
`pack2-push.sh` are explicitly `not-executed`; their text is evidence of a
staged experiment, not a supported package contract.

## Ownership boundary

- `team-elishnt-r10` is the latest local evidence node, not a canonical source.
- `pack2.ps1` can stage several named artifacts (`elishnt-r6.sys` through
  `elishnt-r10.sys`) and changes service state; this proves variant orchestration,
  not that all variants remain supported or that r10 supersedes every earlier
  behavior.
- No release source or public package authority is declared for this family;
  the new registry module remains `unresolved`.
- The exact r7/r8 copy is recorded so it cannot silently drift or be mistaken
  for an independent implementation.

No signed artifacts, `work/dev/signed`, device, boot/BCD, live KD, or pack2
execution path was touched.
