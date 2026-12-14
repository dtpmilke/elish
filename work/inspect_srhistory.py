import sqlite3

conn = sqlite3.connect('work/StateRepository-Machine.srd')
cur = conn.cursor()

cur.execute("SELECT rowid, * FROM SRHistory WHERE PackageIdentity IS NULL;")
rows = cur.fetchall()
print(f"Rows with PackageIdentity IS NULL: {len(rows)}")
for r in rows:
    print(r)

cur.execute("SELECT rowid, * FROM SRHistory ORDER BY rowid DESC LIMIT 10;")
print("\nLatest 10 rows in SRHistory:")
for r in cur.fetchall():
    print(r)

conn.close()
