import sqlite3

conn = sqlite3.connect('work/StateRepository-Machine.srd')
cur = conn.cursor()
cur.execute("SELECT sql FROM sqlite_master WHERE name='SRHistory';")
print(cur.fetchone()[0])
conn.close()
