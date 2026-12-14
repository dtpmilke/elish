"""Read only relevant PnP registrations from archived Windows SYSTEM hives."""
from hashlib import sha256
from pathlib import Path
from Registry import Registry
from Registry.RegistryParse import ParseException
import re
from uuid import UUID

tasks = Path(__file__).resolve().parents[1]
guid = "{9833C712-3292-4FFB-B0F4-2BD20E1F7F66}"
paths = [
    tasks / "usb-bootfix-20261122/backup/SYSTEM",
    tasks / "gpu-stabilize-followup-20261204/usb-ssh-repair-20261205g/SYSTEM.hiv",
    tasks / "clean-install-20261206/gpu-ssh/elish-adreno-rollback-20261207-154247176/SYSTEM.hiv",
]
pil = tasks / "gpu-wddm-from-scratch-20261206/render-only-arm64/qcpep-icb-ab"
paths.extend(sorted(pil.glob("Elish-SYSTEM-before-pil-*-20261208.hiv")))
backup = tasks / "clean-install-20261206/driver-backup"
interfaces = set()
providers = {"{55BECA03-BA2C-4FBC-9EFC-EE8ECA56F0C7}", "{99F8BBDB-5B65-444B-ADBE-5B87EFEDD76C}"}
mmu = r"ACPI\VEN_QCOM&DEV_2509&SUBSYS_MTP08250&REV_0002\1"

def value(key, name):
    try:
        return key.value(name).value()
    except Registry.RegistryValueNotFoundException:
        return None

def inspect(path):
    hive = Registry.Registry(str(path))
    cs = "ControlSet%03d" % hive.open("Select").value("Current").value()
    print(path.relative_to(tasks), sha256(path.read_bytes()).hexdigest(), cs)
    for svc in ("qcsmmu", "qciommu"):
        try:
            key = hive.open(cs + rf"\Services\{svc}\Parameters\1")
            print(svc, value(key, "Guid"))
        except Registry.RegistryKeyNotFoundException:
            print(svc, "no Parameters/1")
    found = []
    pep = []
    for cls in hive.open(cs + r"\Control\DeviceClasses").subkeys():
        for link in cls.subkeys():
            dev = str(value(link, "DeviceInstance"))
            if cls.name().upper() != guid and not any(
                    tag in (link.name()+dev).upper() for tag in
                    ("QCOM259B", "QCOM2519", "DEV_2509")):
                continue
            if cls.name().upper() == guid:
                found.append(dev.upper())
            if cls.name().upper() in providers:
                svc = value(hive.open(cs + "\\Enum\\" + dev), "Service")
                print("PEP", cls.name(), dev, svc)
                if dev.upper().startswith("ACPI\\QCOM2519\\") and str(svc).lower() == "qcpep":
                    pep.append(cls.name().upper())
            interfaces.add((cls.name(),dev.upper().split("\\")[1]))
    print("target registrations", found)
    if found != [mmu]:
        raise ValueError("Unexpected GPU SMMU registration")
    if sorted(pep) != sorted(providers):
        raise ValueError("PEP candidates missing or ambiguous")
    owner = hive.open(cs + "\\Enum\\" + mmu)
    print("provider", value(owner, "Service"), value(owner, "Driver"))
    if str(value(owner, "Service")).lower() != "qcsmmu":
        raise ValueError("Unexpected GPU SMMU owner")

def compare():
    live = (tasks/"a650-v06/live.log").read_text(encoding="utf-8-sig")
    binaries = {}
    for service, path in (
        ("QCDX", next(backup.glob("qcdx*/qcdxkm8250.sys"))),
        ("qcpep", pil/"backup/qcpep8250.sys"),
        ("qciommu", next(backup.glob("qciommu*/qciommu8250.sys"))),
        ("qcsmmu", next(backup.glob("qcsmmu*/qcsmmu8250.sys")))):
        raw = path.read_bytes()
        digest = sha256(raw).hexdigest().upper()
        if not re.search(rf"SERVICE {service} .*sha256={digest}",live,re.I):
            raise ValueError(f"Missing hash for {service} {digest}")
        print(path.relative_to(tasks),digest)
        binaries[service] = raw
    for name, dev in sorted(interfaces):
        print(dev, name, "GUID literals", [s for s,raw in binaries.items() if UUID(name).bytes_le in raw])

if __name__ == "__main__":
    verified = 0
    for path in paths:
        try:
            inspect(path)
            verified += 1
        except ParseException as exc:
            print("UNREADABLE",path.relative_to(tasks),str(exc))
    if verified < 5:
        raise ValueError("Insufficient complete snapshots")
    compare()
    print("PASS", verified, "complete snapshots of", len(paths))
