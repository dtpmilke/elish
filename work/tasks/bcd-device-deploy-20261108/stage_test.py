from common import *
assert json.loads((D/'preflight.json').read_text())['success']
assert json.loads((D/'fresh-map.json').read_text())['success']
assert hashfile(D/'before.img')==OLD and hashfile(D/'fixed.bcd')==FIXED
assert not (D/'selftest.json').exists()
fixture=bytearray(bytes(range(256))*(8*1024*1024//256));fixture[OFFSET:OFFSET+32768]=(D/'original.bcd').read_bytes()
probe=D/'test.img';assert not probe.exists();probe.write_bytes(fixture)
probe_old=hashfile(probe)
fixture[OFFSET:OFFSET+32768]=(D/'fixed.bcd').read_bytes();probe_new=hashlib.sha256(fixture).hexdigest()
# mkdir fails if the one-shot Android staging path already exists.
p=subprocess.run(BASE+['shell','mkdir',REMOTE],capture_output=True,timeout=20)
assert p.returncode==0,(p.stdout,p.stderr)
for filename in ['fixed.bcd','original.bcd','test.img','write-bcd.sh']:
    p=subprocess.run(BASE+['push',str(D/filename),REMOTE+'/'+filename],capture_output=True,timeout=60)
    assert p.returncode==0,(filename,p.stdout,p.stderr)
script=f'''cd {REMOTE}
sh -n write-bcd.sh
test "$(sha256sum test.img | cut -d ' ' -f 1)" = {probe_old}
test "$(sha256sum fixed.bcd | cut -d ' ' -f 1)" = {FIXED}
test "$(sha256sum original.bcd | cut -d ' ' -f 1)" = ef029b6e01c1c282bdbfc4ff52eda0f471731ffcb8450c75724577d7a2c4e460
dd if=fixed.bcd of=test.img bs=4096 seek={BLOCK} count=8 conv=notrunc,fsync
sync
test "$(wc -c < test.img | tr -d ' ')" = 8388608
test "$(sha256sum test.img | cut -d ' ' -f 1)" = {probe_new}
dd if=original.bcd of=test.img bs=4096 seek={BLOCK} count=8 conv=notrunc,fsync
sync
test "$(sha256sum test.img | cut -d ' ' -f 1)" = {probe_old}
echo ANDROID_REGULAR_FILE_ROUNDTRIP_OK'''
text=shell(script,'android-selftest');print(text)
identity('identity-after-selftest');assert remote_hash('hash-after-selftest')==OLD
r={'success':True,'writer_android_sh_syntax_ok':True,'regular_file_roundtrip_exact':True,'bytes':8388608,'seek_blocks':BLOCK,'count_blocks':8,'before_and_rollback_sha256':probe_old,'installed_sha256':probe_new,'device_esp_still_original':True,'partition_write_executed':False}
(D/'selftest.json').write_text(json.dumps(r,indent=2),encoding='utf8');print(json.dumps(r,indent=2))
