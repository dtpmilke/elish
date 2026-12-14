with open("work/runs/early1-20261118-shutdown-full-final.log", "r", errors="ignore") as f:
    text = f.read()

import re
matches = re.findall(r'(\n.*(?:nt!|qcdx|DxgKrnl|win32k).*?\n)', text)
print(f"Total symbol matches: {len(matches)}")
for m in matches[:15]:
    print(m.strip())
