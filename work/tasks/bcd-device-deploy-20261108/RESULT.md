# Device deployment — STOP before partition write; BCD NOT installed

## Attempt1
User authorized BCD-only installation without reboot. Independent reviewer accepted writer. Android dd regular-file selftest had passed. deploy.py attempted original write-bcd.sh once, received rc0/empty output, then failed mandatory DEPLOY_OK marker check. No retry performed.

RO inspection found write-attempted marker, no running writer, full ESP hash still 858780c1e479629e4872d482d1e4e68f8704b77805ff33d9c00dc66f6bfe59bb. Same original hash reconfirmed after v2 fixture tests. Thus installed state is still original, not fixed. No reboot.

## Proven cause
readonly-guard-trace.stderr shows Android mksh expanding `hash fixed.bcd` to `alias -t fixed.bcd`, producing empty digest; first payload hash guard fails before WRITE_BEGIN and dd. The function name `hash` collided with a predefined mksh alias. Original script and one-shot attempt/marker retained. exec-out/su rc0 did NOT prove script completion; host marker check correctly rejected it. Exact reason for propagated rc0 is not yet established; do not rely on it alone.

## Minimal correction tested, not deployed
write-bcd-v2.sh: only function `hash` -> `file_sha256`, its call sites, and new one-shot marker. Writer SHA256 497ceddf0e7327998405e4676fc09b2b86dd64326d45729d00c16b1cf1d4daa1.

prepare_v2.py exit0, v2-selftest.json. FULL script executed on restored Android regular8MiB fixture, with only output/hash target and expected fixture hashes substituted (identity/mount/battery/payload guards kept); verified expected complete fixture hash, manually restored fixture by original BCD and verified full original fixture hash. v2 real ESP writer was NOT executed. Android syntax checks passed. Entire ESP original hash unchanged.

Initial dd-only fixture test missed shell helper-name collision; syntax-only check and independent review did not detect it either. Do not use that test alone as whole-writer acceptance.

## Current safety state
STOP after attempt1 error as promised: no clearing markers, no blind repeats. Old source BCD defect remains. Fresh full before.img is safe original backup; existing ESP data unchanged. No SYSTEM/StartOverride/FAT repair/log changes.

Next requires explicit agreement to a NEW v2 attempt (not rerunning attempt1), refreshed original hash/identity and new audited driver with separate attempt-v2.json. Prefer proven shell -T su stdin transport with mandatory completion marker and explicit captured child status, not treating empty rc0 as success. No reboot permission.
