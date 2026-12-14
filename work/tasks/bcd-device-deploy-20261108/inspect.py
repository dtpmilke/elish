from common import *
# Read-only inspection after ambiguous rc=0 with empty output. NO writer invocation.
text=shell(f'''cd {REMOTE}
pwd
ls -l fixed.bcd original.bcd write-bcd.sh write-attempted 2>/dev/null || true
wc -c write-bcd.sh
sha256sum write-bcd.sh
cat write-bcd.sh
if test -e write-attempted; then echo WRITE_MARKER_PRESENT; else echo NO_WRITE_MARKER; fi
ps -A | grep -E 'write-bcd|sha256sum|dd' || true''','inspect-after-empty-invocation')
print(text)
print('ESP_SHA256',remote_hash('inspect-esp-hash'))
identity('inspect-identity')
