# GPU experiment family architecture audit

## Result

The GPU work is separated into three layers:

1. `work/dev/elishgpu` and `work/dev/elishgpu-d` are source candidates for a
   read-only gated `ROOT\ELISHGPU` observer. Their C sources differ materially
   (1693 vs 2148 lines and different SHA-256), while INF, SYSTEM helper, and
   build helper are exact copies.
2. `work/dev/d6-gpu`, `d6-gpu-s4`, and `gpu-qcdx-p1b/p1c/p2` are derived qcdx
   binary patch and verification experiments. They do not define the source
   authority for `elishgpu` or a release package.
3. `gpu-clean`, `gpu-cp-init`, `gpu-prep-acpi`, and `pep-gpu0-12comp` are
   diagnostic/evidence branches with KD, ACPI, or PEP scope. They remain
   excluded from execution and source promotion.

## Entropy found

- The two `elishgpu` source candidates share three helper files, but their
  actual driver sources diverge. Treating the directory names as versions
  would hide that choice; the manifest records both as candidates.
- Several qcdx patch trees contain unsigned artifacts and historical signed
  references. Those artifacts are evidence of a patch lineage, not a package
  contract. This audit does not read or alter protected `work/dev/signed`.
- GPU, ACPI, and PEP branches mix static analysis, generated artifacts, and
  device-facing scripts. The boundary records them as evidence so they cannot
  be mistaken for a deployable source tree.

## Canonical decision still open

No canonical GPU source or supported patch output is selected. The next safe
decision requires caller/consumer mapping for the `elishgpu` root observer and
an explicit choice whether the qcdx patch chain is diagnostic-only or part of a
reviewed package. Filename order and artifact presence are insufficient.

## Safety boundary

Only filesystem inventory, text search, and SHA-256 comparisons were used.
No build, signing, KD, SSH/ADB/fastboot, ACPI deployment, registry change, or
device operation was performed.
