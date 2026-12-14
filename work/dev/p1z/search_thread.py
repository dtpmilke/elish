with open("work/runs/early1-20261118-shutdown-full-final.log", "r", errors="ignore") as f:
    lines = f.readlines()

tid = "ffff9d0fb395d080"
for i, line in enumerate(lines):
    if tid in line and "Threads:" not in line and "Threads Waiting" not in line and "Fast Resource" not in line and "Resource @" not in line:
        print(f"Match at line {i}:")
        for j in range(max(0, i - 10), min(len(lines), i + 25)):
            print(f"{j:4d}: {lines[j]}", end="")
        print("-" * 50)
