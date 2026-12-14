from common import *
import sys
assert sys.argv[1:]==['install-v2-bcd-no-reboot'],'EXPLICIT MODE REQUIRED'
for name in ['preflight.json','fresh-map.json','selftest.json','v2-selftest.json']:
    assert json.loads((D/name).read_text())['success']
assert (D/'review/RESULT.md').exists()
assert not (D/'attempt-v2.json').exists(),'ONE SHOT ONLY; STOP after errors'
assert hashfile(D/'before.img')==OLD and hashfile(D/'fixed.bcd')==FIXED
assert hashfile(D.parent/'bcd-local-fix-20261108/BCD.fixed')==FIXED
writer=D/'write-bcd-v2.sh'
writer_hash=hashfile(writer)
assert writer_hash==json.loads((D/'v2-selftest.json').read_text())['v2_writer_sha256']
# Independently restrict delta against previously reviewed script.
original=(D/'write-bcd.sh').read_text()
expected=original.replace('hash() {','file_sha256() {').replace('$(hash ','$(file_sha256 ').replace('write-attempted','write-v2-attempted')
assert writer.read_text()==expected
identity('identity-before-v2-install')
assert remote_hash('hash-before-v2-install')==OLD
text=shell('sha256sum '+REMOTE+'/write-bcd-v2.sh\ntest ! -e '+REMOTE+'/write-v2-attempted','remote-v2-writer-check')
assert text.split()[0]==writer_hash
attempt={'utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'script_sha256':writer_hash,'scope':'NEW user-authorized v2 attempt; 32768 BCD bytes only; no reboot in this script','prior_attempt_preserved':True}
with (D/'attempt-v2.json').open('x',encoding='utf8') as f:json.dump(attempt,f,indent=2)
try:
    text=shell('set +e\nsh '+REMOTE+'/write-bcd-v2.sh\nrc=$?\nprintf "WRITER_V2_RC=%s\\n" "$rc"\ntest "$rc" -eq 0\n', 'install-v2',timeout=240)
    assert 'WRITER_V2_RC=0' in text and 'DEPLOY_OK_NO_REBOOT' in text
    print(text,flush=True)
    identity('identity-after-v2-install')
    after=snapshot('after-v2',NEW)
    changed=0;fixed=(D/'fixed.bcd').read_bytes()
    with (D/'before.img').open('rb') as a,after.open('rb') as z:
        position=0
        while True:
            before=a.read(1048576);actual=z.read(1048576)
            if not before:
                assert not actual
                break
            expected=bytearray(before)
            lo=max(position,OFFSET);hi=min(position+len(before),OFFSET+len(fixed))
            if lo<hi:expected[lo-position:hi-position]=fixed[lo-OFFSET:hi-OFFSET]
            assert actual==expected,('UNEXPECTED BYTES',position)
            if before!=actual:changed+=sum(x!=y for x,y in zip(before,actual))
            position+=len(before)
    with after.open('rb') as f:
        f.seek(OFFSET);bcd=f.read(32768)
    assert hashlib.sha256(bcd).hexdigest()==FIXED and changed==1004
    (D/'installed-v2-BCD').write_bytes(bcd)
    result={'success':True,'serial':'ELISH_SERIAL','partition':'/dev/block/sda35','before_sha256':OLD,'after_sha256':NEW,'installed_bcd_sha256':FIXED,'offset':OFFSET,'bytes_written':32768,'changed_bytes':changed,'all_other_partition_bytes_unchanged':True,'no_reboot':True,'utc':datetime.datetime.now(datetime.timezone.utc).isoformat()}
except BaseException as error:
    result={'success':False,'error':repr(error),'state':'STOP; no retry or reboot; read-only inspection required'}
    (D/'install-v2-status.json').write_text(json.dumps(result,indent=2),encoding='utf8')
    raise
(D/'install-v2-status.json').write_text(json.dumps(result,indent=2),encoding='utf8')
print(json.dumps(result,indent=2))
