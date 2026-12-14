Goal: after BCD audit review, prepare a corrected LOCAL COPY of BCD with one-shot debug bootsequence.
Prerequisite: recovery-bcd-audit accepted. No work before coordinator approval.
Scope: local scratch only. No tablet, adb/SSH/kd/fastboot, no deployment, signing or source BCD overwrite. Never guess element representation: verify with supported BCD tooling where possible. Device debug must never be armed without a working KD transport plan.
Deliverables: corrected local BCD, file-based reproducible script, original/modified hashes, exact semantic diff and rollback, RESULT.md <=1500 characters.
Acceptance: bootsequence targets {69680f4d-d8d9-11f1-a795-000000005aad}; correct list type/encoding; no unrelated BCD changes; independent verification before deploy.
Budget: <=10 tool calls, 180 seconds. Stop with blocker if native BCD validation needs elevation. No repeated broad registry cleanup.
