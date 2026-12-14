import sqlite3
import shutil

shutil.copyfile('work/StateRepository-Machine.srd', 'work/StateRepository-Machine-testrepair.srd')

conn = sqlite3.connect('work/StateRepository-Machine-testrepair.srd')
cur = conn.cursor()

# Try deleting corrupt rows or clearing SRHistory
print("Executing repair...")
try:
    # Delete from sqlite_stat1 if needed
    cur.execute("DELETE FROM sqlite_stat1;")
    # Delete corrupted records from SRHistory
    cur.execute("DELETE FROM SRHistory;")
    cur.execute("REINDEX;")
    conn.commit()
    cur.execute("VACUUM;")
    conn.commit()
    print("Vacuum and reindex successful.")
except Exception as e:
    print("Error during repair:", e)

cur.execute("PRAGMA integrity_check;")
res = cur.fetchall()
print("Integrity check after repair:", res)

conn.close()
