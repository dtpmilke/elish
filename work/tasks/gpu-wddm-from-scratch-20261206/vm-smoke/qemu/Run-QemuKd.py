import os
from pathlib import Path
import subprocess
import sys
import time


root = Path(__file__).resolve().parent
log = root / Path(sys.argv[1]).name
kd = Path(os.environ["ProgramFiles(x86)"]) / "Windows Kits/10/Debuggers/x64/kd.exe"
pipe = r"com:pipe,port=\\.\pipe\ElishA6xxQemuSmoke,resets=0,reconnect"
boot_break = "nt!DebugService2+0x5:"
boot_file = "kd-qemu-dxg-start.kd" if sys.argv[2:] == ["dxg-start"] else "kd-qemu-init.kd"
boot_commands = (root / boot_file).read_bytes()
crash_commands = (root / "kd-after-break.txt").read_bytes()

with subprocess.Popen(
    [kd, "-d", "-k", pipe, "-logou", log],
    stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    creationflags=subprocess.CREATE_NO_WINDOW | subprocess.BELOW_NORMAL_PRIORITY_CLASS,
) as debugger:
    deadline = time.monotonic() + 1800
    boots = 0
    crash_seen = False
    while time.monotonic() < deadline and debugger.poll() is None:
        if log.exists():
            contents = log.read_bytes().decode("utf-16-le", errors="replace")
            current_boots = contents.count(boot_break)
            if current_boots > boots:
                debugger.stdin.write(boot_commands)
                debugger.stdin.flush()
                boots = current_boots
            if not crash_seen and "nt!DbgBreakPointWithStatus:" in contents:
                debugger.stdin.write(crash_commands)
                debugger.stdin.flush()
                crash_seen = True
        time.sleep(0.5)
    if debugger.poll() is None:
        debugger.terminate()
