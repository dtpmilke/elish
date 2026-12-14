# CP8 delta to accepted CP7 helper

`driver-cp-snapshot8.ps1` is a separate version based on accepted CP7 SHA25623a18a341a583e83078dec27125e46d6b930b7ec006d70e16ca330991992d778. CP7 production/proof/tests remain unchanged.

CP8 requires explicit epoch StopKind HANG or SMMU, with kind-specific exact StopPC. SMMU additionally requires a canonical/aligned saved ContextAddress. Optional SourceKind is for explicit caller binding and ValidateOnly branch selection; when supplied at runtime it must match the epoch. H8's versioned HANG epoch writer emits StopKindHANG; the SMMU writer already emits StopKindSMMU/ContextAddress.

HANG Install guards are unchanged. SMMU Install instead requires the original module+3bac stop, x21 equal to original ContextAddress, readable Event through3b, node0 DWORD Event+38==0, a canonical/aligned/readable Adapter from Event+20, and H=poi(Adapter+638) equal to the original source H and t18. Only then does it apply the same H magic/active/D-owner/vtable checks and install the same190a4 one-shot observer. The arm metadata records SourceKind and ContextAddress; Capture checks those against the original hashed epoch as well as H/D/Boot. Capture itself remains the same naturally reached post-read RAM path.

Sender acknowledgement state, exact raw ACK interval, current generation/creation checks before/after read, exactly-one anchored ACK, exclusive artifacts, no retry/rearm,7s+1s sender budget and3900-character cap including128 reserve are preserved. No additional MMIO or helper invocation is introduced.

Final offline validation:17/17 unittest methods PASS in `driver-cp8-tests.txt`, including full HANG and SMMU Install→Capture mocks; explicit missing/unknown/lowercase kind, wrong kind-PC, null/misaligned/missing context and source-hash refusals; four acknowledged SMMU node/context/derived-H/Adapter guard refusals; ordered generated guard checks; all accepted CP7 sender failure cases. Target guard refusal mocks exercise the sender/end-marker fail-closed contract, while static generated-order checks establish which KD predicates were emitted; they are not a hardware KD evaluator. Production ValidateOnly for SMMU yields command lengths1956/3185/1695 includingACK reserve. PS5.1 parsing passes. No live command was executed.

Helper SHA256:e836f63d3b4468de2601a1dac5da1d3d7f11623280d249fa7bcd4e12ff9c0466. Tests SHA256:083d3e26646ef9a4537cce69ac4cce137806161ee23c23b063c430c336baec87. Independent review is required before runtime use.
