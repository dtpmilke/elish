"""Retrieve the completed Windows ETW test through a read-only mount."""

import hashlib
import os
import shlex
import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parent
PLATFORM_TOOLS = (
    Path(os.environ["LOCALAPPDATA"])
    / "Microsoft/WinGet/Packages/Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe/platform-tools"
)
ADB = [str(PLATFORM_TOOLS / "adb.exe"), "-s", "ELISH_SERIAL"]
BASELINE = "30d72e11dc727bf30cd55786f6908720338bcea988383e924cee0f9b446f26b6"
if subprocess.check_output(ADB + ["shell", "getprop", "ro.product.device"]).strip() != b"elish":
    raise SystemExit("Incorrect tablet")

script = r"""
set -eu
d=/dev/block/by-name/win
test "$(readlink -f "$d")" = /dev/block/sda36
grep -q '^tmpfs /dev tmpfs ' /proc/mounts
m=$(mktemp -d /dev/elish-qcdx-etl.XXXXXX)
if ! /system_ext/bin/mount.ntfs -o ro,norecover "$d" "$m"; then rmdir "$m"; exit 1; fi
trap 'umount "$m" && rmdir "$m"' EXIT
grep -q " $m fuseblk ro," /proc/mounts
q="$m/Windows/System32/DriverStore/FileRepository/qcdx8250.inf_arm64_a5505ccbf9897acf/qcdxkm8250.sys"
test "$(sha256sum "$q" | cut -d ' ' -f 1)" = '__BASELINE__'
root="$m/ProgramData/ElishQcdxGmu-OneShot-20261207"
grep -q ROLLBACK_VERIFIED= "$root/run.log"
for f in qcdx-gmu.etl pnp.txt pnp-error.txt run.log; do
    test -f "$root/$f"
    size=$(stat -c %s "$root/$f")
    printf '%016x' "$size"
    sha256sum "$root/$f" | cut -c 1-64 | tr -d '\n'
    cat "$root/$f"
done
""".replace("__BASELINE__", BASELINE)

data = subprocess.check_output(ADB + ["exec-out", "su -c " + shlex.quote(script)])
offset = 0
for name in ("qcdx-gmu.etl", "pnp.txt", "pnp-error.txt", "run.log"):
    size = int(data[offset:offset + 16], 16)
    digest = data[offset + 16:offset + 80].decode("ascii")
    offset += 80
    payload = data[offset:offset + size]
    offset += size
    if len(payload) != size or hashlib.sha256(payload).hexdigest() != digest:
        raise SystemExit(f"Transfer mismatch for {name}")
    (ROOT / name).write_bytes(payload)
    print(f"{name} bytes={size} sha256={digest}")
if offset != len(data):
    raise SystemExit("Unexpected trailing data")
