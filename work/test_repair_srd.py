import sqlite3
import os

src_path = 'work/StateRepository-Machine.srd'
dst_path = 'work/StateRepository-Machine-repaired.srd'

if os.path.exists(dst_path):
    os.remove(dst_path)

src = sqlite3.connect(src_path)
dst = sqlite3.connect(dst_path)

# Dump schema and data
lines = []
for line in src.iterdump():
    lines.append(line)

print(f"Dumped {len(lines)} SQL lines.")

# Execute in new database
dst.executescript('\n'.join(lines))
dst.commit()

# Check integrity of repaired database
cur = dst.cursor()
cur.execute('PRAGMA integrity_check;')
res = cur.fetchall()
print("Repaired DB integrity_check:", res)

src.close()
dst.close()
