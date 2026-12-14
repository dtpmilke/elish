from common import *
import sys
assert sys.argv[1:]==['install-reviewed-bcd-no-reboot'],'EXPLICIT MODE REQUIRED'
for name in ['preflight.json','fresh-map.json','selftest.json']:
    assert json.loads((D/name).read_text())['success']
assert (D/'review/RESULT.md').exists(),'REVIEW REQUIRED; coordinator must accept findings before invocation'
assert not (D/'attempt.json').exists(),'ONE SHOT ONLY: never retry after timeout'
assert hashfile(D/'before.img')==OLD and hashfile(D/'fixed.bcd')==FIXED
assert hashfile(D.parent/'bcd-local-fix-20261108/BCD.fixed')==FIXED
identity('identity-before-install')
assert remote_hash('hash-before-install')==OLD
local_script_hash=hashfile(D/'write-bcd.sh')
t=shell('sha256sum '+REMOTE+'/write-bcd.sh','remote-writer-hash');assert t.split()[0]==local_script_hash
(D/'attempt.json').write_text(json.dumps({'utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'script_sha256':local_script_hash,'scope':'32768 BCD bytes only, no reboot','warning':'ONE SHOT; if this exists do not re-run'},indent=2),encoding='utf8')
try:
    p=subprocess.run(BASE+['exec-out','su','-c','sh '+REMOTE+'/write-bcd.sh'],stdin=subprocess.DEVNULL,capture_output=True,timeout=240)
except subprocess.TimeoutExpired as ex:
    (D/'install.stdout').write_bytes(ex.stdout or b'');(D/'install.stderr').write_bytes(ex.stderr or b'')
    (D/'install-status.json').write_text(json.dumps({'success':False,'timeout':True,'state':'UNKNOWN; no retry or reboot; re-inspect read-only'},indent=2),encoding='utf8')
    raise
(D/'install.stdout').write_bytes(p.stdout);(D/'install.stderr').write_bytes(p.stderr)
text=p.stdout.decode(errors='replace');print('RC',p.returncode);print(text);print(p.stderr.decode(errors='replace'))
if p.returncode!=0:
    (D/'install-status.json').write_text(json.dumps({'success':False,'returncode':p.returncode,'rollback_reported': 'ROLLBACK_EXACT_NO_REBOOT' in text,'state':'STOP; see raw logs; do not reboot/retry'},indent=2),encoding='utf8')
    raise SystemExit(1)
assert 'DEPLOY_OK_NO_REBOOT' in text
identity('identity-after-install')
after=snapshot('after',NEW)
# Independent host read-back: construct expected bytes from BEFORE without any FS writes.
changed=0
with (D/'before.img').open('rb') as a,after.open('rb') as z:
    position=0
    while True:
        before=a.read(1048576);actual=z.read(1048576)
        if not before:assert not actual;break
        expected=bytearray(before)
        lo=max(position,OFFSET);hi=min(position+len(before),OFFSET+32768)
        if lo<hi:expected[lo-position:hi-position]=(D/'fixed.bcd').read_bytes()[lo-OFFSET:hi-OFFSET]
        assert actual==expected,('OUTSIDE EXPECTED PATCH',position)
        if before!=actual:changed+=sum(x!=y for x,y in zip(before,actual))
        position+=len(before)
with after.open('rb') as f:f.seek(OFFSET);bcd=f.read(32768)
assert hashlib.sha256(bcd).hexdigest()==FIXED
(D/'installed-BCD').write_bytes(bcd)
r={'success':True,'serial':'ELISH_SERIAL','partition':'/dev/block/sda35','before_sha256':OLD,'after_sha256':NEW,'installed_bcd_sha256':FIXED,'offset':OFFSET,'bytes_written':32768,'changed_bytes':changed,'all_other_partition_bytes_unchanged':True,'no_reboot':True,'utc':datetime.datetime.now(datetime.timezone.utc).isoformat()}
(D/'install-status.json').write_text(json.dumps(r,indent=2),encoding='utf8');print(json.dumps(r,indent=2))
