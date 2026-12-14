import os

work_dir = r"C:\elish-pc\work"
matches = []
for root, dirs, files in os.walk(work_dir):
    # skip large binary dirs or git
    if ".git" in root or "pulled" in root:
        continue
    for f in files:
        if f.endswith((".py", ".ps1", ".md", ".txt", ".json", ".inf")):
            p = os.path.join(root, f)
            try:
                with open(p, "r", encoding="utf-8", errors="ignore") as fp:
                    content = fp.read()
                    if "FlushTLB" in content:
                        matches.append(p)
            except Exception:
                pass

print("Found FlushTLB in:")
for m in matches:
    print(" ", m)
