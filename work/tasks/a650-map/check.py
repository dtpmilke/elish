"""Offline cross-check of retained FWT4B queue slots, not a live event log."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
from struct import unpack_from

work = Path(__file__).resolve().parents[2]
data = (work / "runs/fwt4b-post-20261118-hfi-qdata.bin").read_bytes()
digest = sha256(data).hexdigest()
if digest != "d24a45f3e86f78b2635ff6ab99c151c373fbc2143088b0d3e0daa23a0802e6e6":
    raise ValueError("Unexpected capture")
print(digest)
q0 = unpack_from("<1024I", data)
rows = [unpack_from("<4I", data, i) for i in range(4096, 8192, 16)]
starts = [i for i, (h, e, s, _) in enumerate(rows)
          if h == 0x0041030a and e & 0xfffff == 0x20a and s == 0]
print("START slots", len(starts))
patterns = Counter()
for i in starts:
    group = [rows[(i+j) % len(rows)] for j in range(-5, 2)]
    seq = group[5][1] >> 20
    pattern = []
    for j, (h, e, s, _) in enumerate(group):
        valid = (h >> 16 & 15 == 1 and h >> 8 & 255 in (3, 4)
                 and h & 255 == e & 255 and e >> 16 & 15 == 0
                 and e >> 20 == (seq + j - 5) % 4096 and s == 0)
        pattern.append((e & 255, e >> 8 & 255) if valid else None)
        if seq == 0x130:
            print(f"Q1[{(i+j-5)*4%1024:03x}] {h:08x} {e:08x} {s:08x}",
                  "Q0 aligned header hits", [hex(k) for k in range(0,1024,4) if q0[k] == e])
    patterns[tuple(pattern)] += 1
print("ID and request length in DWORDs, None = unverified slot")
for pattern, count in patterns.most_common():
    print(count, pattern)
if len(starts) != 23 or q0[0xc4:0xc6] != (rows[0xbc//4][1], 0):
    raise ValueError("START cross-check failed")
chain = ((3,160), (4,59), (14,2), (30,4), (10,2), (30,4))
if any(p[1:] != chain for p in patterns):
    raise ValueError("Inconsistent START neighbourhood")
pos = 0x3e0
for j, (msg, size) in enumerate(chain):
    header = ((0x12c + j) << 20) | (size << 8) | msg
    if q0[pos] != header or rows[0xac//4+j][1] != header:
        raise ValueError("Queue geometry or echo mismatch")
    print(f"Q0[{pos:03x}] id={msg} size={size}", *[f"{x:08x}" for x in q0[pos+1:pos+size] if size <= 4])
    pos = (pos + ((size+3) & ~3)) % len(q0)
print("PASS 23 matching Q1 chains and one Q0/Q1 pair across wrap")
