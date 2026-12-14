#!/usr/bin/env python3
"""Собирает скрипт hivexsh для SYSTEM.v2:
1) удалить StartOverride у 16 служб (Windows перезаписала после загрузки);
2) BootExecute: добавить 'autocheck autochk /p \\DosDevices\\C:' (полная проверка C: при загрузке).
setval перезаписывает ВСЕ значения узла -> читаем lsval Session Manager, меняем только BootExecute."""
import subprocess, sys

H = "/mnt/c/elish-pc/work/runs/hive-20261108-afterboot/SYSTEM.v2"
SO = ["atapi","EhStorTcgDrv","intelide","nvdimm","nvmedisk","pciide","pmem",
      "qcgpio_i","QcTrEE_i","scmbus","storahci","stornvme","storvsc","TPM","vmbus","vpci"]

def sh(cmds, write=False):
    r = subprocess.run(["hivexsh"] + (["-w"] if write else []) + [H],
                       input=cmds, capture_output=True, text=True)
    return r.stdout

# 1) все значения Session Manager
out = sh("cd \\ControlSet001\\Control\\Session Manager\nlsval\n")
pairs = []
for line in out.splitlines():
    line = line.strip()
    if not line or "=" not in line:
        continue
    k, v = line.split("=", 1)
    k = k.strip().strip('"')
    pairs.append((k, v.strip()))
assert any(k == "BootExecute" for k, _ in pairs), "BootExecute не найден"

def utf16z(s):
    return (s + "\0").encode("utf-16-le")

be = utf16z("autocheck autochk /p \\DosDevices\\C:") + utf16z("autocheck autochk *") + b"\0\0"
be_hex = "hex:7:" + ",".join(f"{b:02x}" for b in be)

def norm(v):
    """lsval-формат -> setval-формат (hivexsh принимает hex:N:.., dword:0x.., string:..)."""
    if v.startswith("dword:"):
        return "dword:0x" + format(int(v[6:], 16), "x")
    if v.startswith("hex("):
        t, b = v[4:].split("):", 1)
        return f"hex:{t}:{b}"
    if v.startswith("str("):
        t, s = v[4:].split("):", 1)
        s = s.strip().strip('"').replace("\\\\", "\\")
        raw = (s + "\0").encode("utf-16-le")
        return f"hex:{t}:" + ",".join(f"{b:02x}" for b in raw)
    return v

lines = []
for s in SO:
    lines.append(f"cd \\ControlSet001\\Services\\{s}\\StartOverride")
    lines.append("del")
lines.append("cd \\ControlSet001\\Control\\Session Manager")
lines.append(f"setval {len(pairs)}")
for k, v in pairs:
    lines.append(k if k != "@" else "@")
    lines.append(be_hex if k == "BootExecute" else norm(v))
lines.append("commit")
script = "\n".join(lines) + "\n"
open("/mnt/c/elish-pc/work/runs/hive-20261108-afterboot/apply-v2.txt", "w").write(script)
print(f"значений Session Manager: {len(pairs)}; StartOverride к удалению: {len(SO)}")
print("новый BootExecute:", be_hex[:80], "...")
