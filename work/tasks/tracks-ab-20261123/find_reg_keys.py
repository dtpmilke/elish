import re

with open(r"C:\elish-pc\work\releases\gpu-p2e-stable\qcdxkm8250.sys", "rb") as f:
    data = f.read()

# Registry value names are typically PascalCase or camelCase UTF-16LE strings
u16_candidates = []
for m in re.finditer(b"(?:[A-Za-z0-9_]\x00){3,}", data):
    s = m.group(0).decode("utf-16le")
    # filter for common registry name patterns
    if any(s.startswith(p) for p in ["Enable", "Disable", "Force", "Use", "Max", "Min", "UBWC", "Flush", "Cache", "Memory", "Gpu", "Dbg", "Debug"]):
        u16_candidates.append(s)

print("Unique registry candidates found:")
for s in sorted(set(u16_candidates)):
    print(s)
