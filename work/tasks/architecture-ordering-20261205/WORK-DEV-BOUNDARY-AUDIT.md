# `work/dev` boundary audit

## Result

The immediate-child boundary of `work/dev` is now explicit: 114 directories are
covered by four review groups. This is a visibility and regression gate only;
it does not claim that an experiment is canonical and it does not authorize
deletion.

## Groups

- `patch-chain`: 36 directories covered by the existing p1d..p2k chain gate.
- `registry-referenced`: 22 directories referenced by the source registry;
  registry reference is not the same as canonical authority.
- `policy-excluded`: `signed`, kept outside inspection and execution because
  the project policy forbids touching signed artifacts.
- `inventory-only`: 55 directories explicitly named but not yet analyzed.

## Follow-up

The next useful slices are caller/owner audits for the repeated experiment
families (`chg-*`, `backlight*`, `wifi-*`, `elishnt*`, and `thermal-ctl*`) and
evidence-only review of the remaining GPU/PEP branches. Any canonicality or
deletion decision must be made from callers, hashes, build inputs, and recorded
results—not from directory names.

The gate is intentionally immediate-child-only. It will fail if a new
`work/dev` branch appears without an explicit state, preventing silent entropy
growth while deeper slices are still pending.
