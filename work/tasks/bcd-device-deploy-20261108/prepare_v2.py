from common import *
# Preserve failed version/attempt. Prepare NEW version, never execute it against ESP here.
source=(D/'write-bcd.sh').read_text()
assert 'hash() {' in source and '$(hash ' in source
fixed=source.replace('hash() {','file_sha256() {').replace('$(hash ','$(file_sha256 ').replace('write-attempted','write-v2-attempted')
assert '$(hash ' not in fixed and 'hash() {' not in fixed
v2=D/'write-bcd-v2.sh';assert not v2.exists();v2.write_text(fixed,encoding='utf8',newline='\n')
s=json.loads((D/'selftest.json').read_text())
# Exercise the COMPLETE shell script on the existing restored 8MiB fixture.
# Keep every identity/mount/payload/battery/marker/error check; replace only write/hash target and expected whole-file hashes.
fixture=fixed.replace('of=/dev/block/sda35','of=test.img').replace('file_sha256 /dev/block/sda35','file_sha256 test.img').replace(OLD,s['before_and_rollback_sha256']).replace(NEW,s['installed_sha256']).replace('write-v2-attempted','write-fixture-v2-attempted')
assert 'of=/dev/block/' not in fixture and 'file_sha256 /dev/block/' not in fixture
probe=D/'write-fixture-v2.sh';assert not probe.exists();probe.write_text(fixture,encoding='utf8',newline='\n')
for f in [v2,probe]:
    p=subprocess.run(BASE+['push',str(f),REMOTE+'/'+f.name],capture_output=True,timeout=30)
    assert p.returncode==0,(p.stdout,p.stderr)
script=f'''cd {REMOTE}
sh -n write-bcd-v2.sh
sh -n write-fixture-v2.sh
test "$(sha256sum write-bcd-v2.sh | cut -d ' ' -f 1)" = {hashfile(v2)}
sh write-fixture-v2.sh
test "$(sha256sum test.img | cut -d ' ' -f 1)" = {s['installed_sha256']}
dd if=original.bcd of=test.img bs=4096 seek={BLOCK} count=8 conv=notrunc,fsync
sync
test "$(sha256sum test.img | cut -d ' ' -f 1)" = {s['before_and_rollback_sha256']}
echo FULL_V2_FIXTURE_ROUNDTRIP_OK'''
print(shell(script,'v2-full-script-selftest'))
assert remote_hash('esp-after-v2-fixture')==OLD
r={'success':True,'root_cause':'Android mksh hash alias expands to alias -t, shadowing function named hash; empty digest causes prewrite guard to fail','fix':'unique function name file_sha256; original writer and one-shot markers preserved','full_script_fixture_test':True,'fixture_rollback_exact':True,'device_esp_unchanged':True,'v2_writer_sha256':hashfile(v2),'no_live_v2_execution':True}
(D/'v2-selftest.json').write_text(json.dumps(r,indent=2),encoding='utf8');print(json.dumps(r,indent=2))
