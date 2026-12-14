#!/usr/bin/env python3
"""Проверка SYSTEM.v2 read-only: StartOverride нет; BootExecute = 2 строки; соседние значения целы."""
import subprocess

H = "/mnt/c/elish-pc/work/runs/hive-20261108-afterboot/SYSTEM.v2"
def sh(cmds):
    return subprocess.run(["hivexsh", H], input=cmds, capture_output=True, text=True).stdout

# 1) StartOverride по всем службам
svcs = sh("cd \\ControlSet001\\Services\nls\n").split()
left = [s for s in svcs
        if "StartOverride" in sh(f"cd \\ControlSet001\\Services\\{s}\nls\n").split()]
print("StartOverride остались:", left if left else "НИ ОДНОГО (ok)")

# 2) BootExecute декодированный
out = sh("cd \\ControlSet001\\Control\\Session Manager\nlsval BootExecute\n").strip()
print("BootExecute:", out.replace("\n", " | "))

# 3) спот-чек соседей
for k in ("ProtectionMode", "BootShell", "AutoChkTimeout"):
    print(k, "=", sh(f"cd \\ControlSet001\\Control\\Session Manager\nlsval {k}\n").strip()[:80])

# 4) Select
print("Select:", sh("cd \\Select\nlsval\n").strip().replace("\n", " "))
