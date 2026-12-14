import os, sys

def check_file(path):
    try:
        with open(path, "rb") as f:
            data = f.read()
    except Exception:
        return
    # In ARM64:
    # mov x0, #0x14e -> 0xd28029c0 (little-endian: c0 29 80 d2)
    # mov w0, #0x14e -> 0x528029c0 (little-endian: c0 29 80 52)
    # or mov x1, #0x14e -> 0xd28029c1 / mov w1 -> 0x528029c1
    # also raw dword 0x0000014e -> b"\x4e\x01\x00\x00"
    hits = []
    for op, name in [
        (b"\xc0\x29\x80\xd2", "mov x0, 0x14e"),
        (b"\xc0\x29\x80\x52", "mov w0, 0x14e"),
    ]:
        idx = 0
        while True:
            idx = data.find(op, idx)
            if idx == -1: break
            hits.append((hex(idx), name))
            idx += 4
    if hits:
        print(f"{os.path.basename(path)}: {hits}")

search_dirs = [
    r"C:\elish-pc\data\xe\elish-gpu\drivers",
    r"C:\elish-pc\data\xe\elish-sensors",
    r"C:\elish-pc\data",
]

seen = set()
for sdir in search_dirs:
    for root, dirs, files in os.walk(sdir):
        for f in files:
            if f.lower().endswith(".sys"):
                p = os.path.join(root, f)
                if p not in seen:
                    seen.add(p)
                    check_file(p)
