"""Plain Windows boot: adb reboot bootloader -> fastboot boot <UEFI image>.
No kd, no BCD changes, no flashing. Records what it did."""
from pathlib import Path
import sys, json, hashlib, subprocess, time, datetime

ADB = "C:/Users/localuser/AppData/Local/Microsoft/WinGet/Packages/Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe/platform-tools/adb.exe"
D = Path(__file__).resolve().parent
IMAGE = Path("C:/elish-pc/data/xe/elish-gpu/next/img/Mu-elish-v8g-zf0-resi14-mem0-ur20-lpiS3-u1.img")
SERIAL = "ELISH_SERIAL"


def run(args, name, timeout=60):
    p = subprocess.run(args, capture_output=True, timeout=timeout)
    (D / (name + ".stdout")).write_bytes(p.stdout)
    (D / (name + ".stderr")).write_bytes(p.stderr)
    out = p.stdout.decode(errors="replace") + p.stderr.decode(errors="replace")
    print(f"[{name}] rc={p.returncode}\n{out.strip()}", flush=True)
    return p.returncode, out


assert IMAGE.is_file(), f"image missing: {IMAGE}"
with IMAGE.open("rb") as f:
    sha1 = hashlib.file_digest(f, "sha1").hexdigest()
assert sha1.startswith("e95616d9"), f"unexpected image sha1 {sha1}"

FB = str(Path(ADB).with_name("fastboot.exe")) if ADB != "adb" else "fastboot"
print(f"image: {IMAGE}\nsha1: {sha1}\nfastboot: {FB}", flush=True)

rc, state = run([ADB, "get-state"], "adb-state")
assert rc == 0 and state.strip() == "device", ("adb not ready", rc, state)

run([ADB, "reboot", "bootloader"], "reboot-bootloader")
end = time.monotonic() + 90
while True:
    p = subprocess.run([FB, "devices"], capture_output=True, timeout=15)
    lines = p.stdout.decode(errors="replace").splitlines()
    if any(l.split()[:1] == [SERIAL] for l in lines):
        print("fastboot sees", SERIAL, flush=True)
        break
    assert time.monotonic() < end, f"fastboot did not see {SERIAL}: {lines}"
    time.sleep(2)

rc, _ = run([FB, "-s", SERIAL, "boot", str(IMAGE)], "fastboot-boot", timeout=240)
D.joinpath("boot-plain.json").write_text(json.dumps({
    "utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
    "mode": "plain fastboot boot, no kd, no BCD change",
    "image": str(IMAGE), "image_sha1": sha1, "fastboot_boot_rc": rc,
    "meaning": "image accepted; not proof of Windows boot",
}, indent=2))
print("BOOT_SUBMITTED" if rc == 0 else f"BOOT_FAILED rc={rc}")
