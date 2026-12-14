"""Check all GUID fields in the candidate against the archived provider registrations."""
from pathlib import Path
import re
from uuid import UUID
from check import providers, guid

src = Path(__file__).resolve().parents[1] / "a650-v076/src"
for filename, symbol, expected in [
    ("a650_resource.c", "pep_candidates[]", providers),
    ("a650_smmu.c", "gpu_smmu_device_interface", {guid}),
]:
    block = (src/filename).read_text().split(symbol + " =", 1)[1].split(";", 1)[0]
    nums = [int(s,16) for s in re.findall(r"0x[0-9a-fA-F]+",block)]
    if len(nums) != 11 * len(expected):
        raise ValueError(filename)
    actual = set()
    for i in range(0,len(nums),11):
        a,b,c,*tail = nums[i:i+11]
        raw = a.to_bytes(4,"little")+b.to_bytes(2,"little")+c.to_bytes(2,"little")+bytes(tail)
        actual.add("{"+str(UUID(bytes_le=raw)).upper()+"}")
    if actual != expected:
        raise ValueError(actual)
    print("PASS",filename,*sorted(actual))
