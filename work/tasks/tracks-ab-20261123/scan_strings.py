import re

with open(r"C:\elish-pc\work\releases\gpu-p2e-stable\qcdxkm8250.sys", "rb") as f:
    data = f.read()

# UTF-16LE strings (common for Windows registry key names in drivers)
u16_matches = re.findall(b"(?:[\x20-\x7e]\x00){4,}", data)
for m in u16_matches:
    s = m.decode("utf-16le")
    s_lower = s.lower()
    if any(k in s_lower for k in ["flush", "uche", "cache", "ubwc", "glyph", "coherent", "tlb", "wb", "wc", "alloc", "submit", "invalidate"]):
        print(f"U16: {s}")

# ASCII strings
ascii_matches = re.findall(b"[\x20-\x7e]{4,}", data)
for m in ascii_matches:
    s = m.decode("latin1")
    s_lower = s.lower()
    if any(k in s_lower for k in ["flush", "uche", "cache", "ubwc", "glyph", "coherent", "tlb", "wb", "wc", "alloc", "submit", "invalidate"]):
        print(f"ASCII: {s}")
