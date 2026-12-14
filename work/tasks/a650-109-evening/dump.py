import hashlib, os, shlex, struct, subprocess, sys
from pathlib import Path

here = Path(__file__).resolve().parent
adb = [str(Path(os.environ['LOCALAPPDATA']) / 'Microsoft/WinGet/Packages/Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe/platform-tools/adb.exe'), '-s', 'ELISH_SERIAL']
for field, expected in [('ro.product.device', b'elish'), ('ro.serialno', b'ELISH_SERIAL'), ('sys.boot_completed',b'1')]:
    if subprocess.check_output(adb+['shell','getprop',field],timeout=12).strip()!=expected:
        sys.exit('Wrong device or Android not ready')
print('Android elish ELISH_SERIAL', flush=True)

def read_dump(n):
    script = r'''
set -eu
d=/dev/block/by-name/win
test "$(readlink -f "$d")" = /dev/block/sda36
grep -q '^tmpfs /dev tmpfs ' /proc/mounts
if grep -qE '^/dev/block/(sda36|by-name/win) ' /proc/mounts; then exit 2; fi
m=$(mktemp -d /dev/elish-109.XXXXXX)
if ! /system_ext/bin/mount.ntfs -o ro,norecover "$d" "$m"; then rmdir "$m"; exit 1; fi
trap 'umount "$m" && rmdir "$m"' EXIT
grep -q " $m fuseblk ro," /proc/mounts
f="$m/pagefile.sys"
test -f "$f"
size=$(stat -c %s "$f")
test "$size" -ge BYTES
printf '%016x' "$size"
head -c BYTES "$f" | sha256sum | cut -c 1-64 | tr -d '\n'
head -c BYTES "$f"
umount "$m"
trap - EXIT
rmdir "$m"
printf UNMOUNTED
'''.replace('BYTES',str(n))
    result=subprocess.check_output(adb+['exec-out','su -c '+shlex.quote(script)])
    if not result.endswith(b'UNMOUNTED') or len(result)!=n+89:
        sys.exit('Transfer or unmount failed: '+repr(result[:100] if b'PAGEDU64' not in result[:100] else len(result)))
    data=result[80:-9]
    if result[16:80].decode().lower()!=hashlib.sha256(data).hexdigest():
        sys.exit('SHA mismatch')
    print('VERIFIED bytes',n,'UNMOUNTED',flush=True)
    return int(result[:16],16),data

size,h=read_dump(8192)
if h[:8]!=b'PAGEDU64':
    sys.exit('No active PAGEDU64')
length=struct.unpack_from('<Q',h,0xfa0)[0]
code=struct.unpack_from('<I',h,0x38)[0]
print('BUGCHECK',hex(code),'ARGS',*[hex(x) for x in struct.unpack_from('<4Q',h,0x40)],'LENGTH',length,flush=True)
if code!=0x109 or not 8192<=length<=min(size,64*1024*1024):
    sys.exit('Unexpected code or size')
_,dump=read_dump(length)
if dump[:8192]!=h:
    sys.exit('Changed header')
digest=hashlib.sha256(dump).hexdigest()
out=here/('elish-109-'+digest[:12]+'.dmp')
with out.open('xb') as f:
    f.write(dump)
print(out.name, digest)
