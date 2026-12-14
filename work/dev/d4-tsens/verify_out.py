#!/usr/bin/env python3
# Проверка выходных файлов блока: sha1 + PE machine + импорты map.
import struct, hashlib, os, re, sys
os.chdir(os.path.dirname(os.path.abspath(__file__)))
files = ["elishtsens.c", "build.sh", "elishtsens.inf", "elishtsens_system.cmd", "INSTALL.md",
         "out/elishtsens.unsigned.sys", "out/elishtsens.map"]
for f in files:
    h = hashlib.sha1(open(f, "rb").read()).hexdigest().upper()
    print("%s  %8d  %s" % (h, os.path.getsize(f), f))
d = open("out/elishtsens.unsigned.sys", "rb").read()
e = struct.unpack_from("<I", d, 0x3C)[0]
m = struct.unpack_from("<H", d, e + 4)[0]
print("PE machine: 0x%04X (0xAA64=ARM64), sig=%r" % (m, d[e:e+4]))
imports = set()
for line in open("out/elishtsens.map", encoding="utf-8", errors="replace"):
    mm = re.match(r"\s+([A-Za-z_][A-Za-z0-9_@]+)\s", line)
    if mm:
        name = mm.group(1)
        if name.split("@")[0] in ("MmMapIoSpaceEx", "MmUnmapIoSpace", "ZwSetValueKey", "ZwOpenKey",
                                  "ZwCreateKey", "ZwClose", "ZwFlushKey", "RtlQueryRegistryValues",
                                  "RtlZeroMemory", "RtlCopyUnicodeString", "RtlInitUnicodeString",
                                  "ExAllocatePool2", "ExFreePoolWithTag", "IoCreateDevice",
                                  "IoDeleteDevice", "IoAttachDeviceToDeviceStack", "IoDetachDevice",
                                  "IoAllocateWorkItem", "IoFreeWorkItem", "IoQueueWorkItem",
                                  "IoCompleteRequest", "IoGetCurrentIrpStackLocation", "IoCallDriver",
                                  "IoSkipCurrentIrpStackLocation", "IoForwardIrpSynchronously",
                                  "KeInitializeTimerEx", "KeSetTimerEx", "KeCancelTimer",
                                  "KeInitializeDpc", "KeFlushQueuedDpcs", "KeDelayExecutionThread",
                                  "PoStartNextPowerIrp", "PoCallDriver", "InterlockedExchange"):
            imports.add(name.split("@")[0])
print("импорты (найдено в map):", ", ".join(sorted(imports)) or "НЕ НАЙДЕНО — проверить вручную")
