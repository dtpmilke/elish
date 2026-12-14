# NEXT — state after RO review

## State
- review = PASS on the local artifact: hashes match, BCD Elements diff == 1 (24000002\Element REG_SZ -> REG_MULTI_SZ, exact GUID + double NUL), full registry values diff == 2 (element + \Description\KeyName BCD00000000 -> BCD00000001).
- No artifacts changed. write boundary respected: only review/RESULT.md, review/NEXT.md, review/check.py created. Nothing written to BCD/SYSTEM/docs/boards.
- Card t_2a38374d NOT closed.

## Changed
- Added review/check.py (independent RO helper), review/RESULT.md, review/NEXT.md.

## Rollback
- Delete C:/elish-pc/work/tasks/bcd-local-fix-20261108/review/ if unwanted. No other side effects.

## Next step (coordinator)
1. Narrow verify.py: assert diff set == exactly {24000002\Element, \Description\KeyName}, per-path expectations (type 7 + raw bytes for the element; REG_SZ BCD00000001 for KeyName). No broad ignore, no wildcard on \Description.
2. Decide policy on \Description\KeyName: accept as service rename of the stock-bcdedit-mounted store, or require it normalized before any transfer. Not a boot parameter either way.
3. Only after that: separate device-side task for bootability. device "unknown" is NOT a reason to edit device elements; leave device/osdevice untouched.

## Stop conditions
- Any further diff appears, hash of BCD.fixed changes, GUID key missing, or type != 7 -> FAIL / re-review.
- No device/adb/fastboot/kd actions from this task.
