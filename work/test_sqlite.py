import sqlite3

conn = sqlite3.connect('work/StateRepository-Machine.srd')
tables = [row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
print(f'Total tables: {len(tables)}')
ok_count = 0
fail_count = 0
for t in tables:
    try:
        c = conn.execute(f'SELECT count(*) FROM "{t}"').fetchone()[0]
        ok_count += 1
    except Exception as ex:
        fail_count += 1
        print(f'Failed table {t}: {ex}')
print(f'Done: {ok_count} OK, {fail_count} Failed')

# Also check SRHistory specifically
try:
    c = conn.execute('SELECT count(*) FROM "SRHistory"').fetchone()[0]
    print(f'SRHistory count: {c}')
except Exception as ex:
    print(f'SRHistory select error: {ex}')

conn.close()
