from common import *
script=(D/'write-bcd.sh').read_text().split('rollback() {')[0]
assert script.count('test ! -e write-attempted')==1
assert script.count('( set -C; : > write-attempted )')==1
script=script.replace('test ! -e write-attempted','').replace('( set -C; : > write-attempted )','').replace('set -eu','set -eux')
assert 'dd if=' not in script and '> write-attempted' not in script
try:print(shell(script,'readonly-guard-trace'))
except AssertionError as ex:
    print('GUARD_FAILED',ex)
    print((D/'readonly-guard-trace.stderr').read_text(errors='replace'))
print('HOST ORIGINAL',hashfile(D/'original.bcd'))
