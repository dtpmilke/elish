"""Decode local ETL event payloads using the project's x64 EVENT_RECORD reader."""
from pathlib import Path
import runpy
import ctypes as c
from uuid import UUID
from collections import Counter
import sys

root = Path(__file__).resolve().parent
lib = runpy.run_path(str(root.parent/'gpu-nfsu-plan-20261125/read-etl-events-20261204.py'))
api = lib['api']
class Record(c.Structure):
    _fields_ = [('header', lib['EventHeader']), ('context', c.c_uint32),
                ('count', c.c_uint16), ('size', c.c_uint16),
                ('ext', c.c_void_p), ('data', c.c_void_p)]

assert Record.data.offset == 96
qcdx = UUID('be491bba-e5b9-4ec1-bbc3-d439deb7df48').bytes_le
counts = Counter()
rows = []
@lib['RecordCallback']
def callback(event):
    entry = event.contents
    guid = bytes(entry.ProviderId)
    if guid == qcdx or (guid == lib['DXG'] and entry.EventId in (138,139,549)):
        r = c.cast(event,c.POINTER(Record)).contents
        data = c.string_at(r.data,r.size) if r.size else b''
        rows.append((entry.TimeStamp,entry.ThreadId,entry.EventId,data))
        counts[entry.EventId] += 1

log = lib['TraceLogfile']()
log.LogFileName = str(Path(sys.argv[1]).resolve(strict=True))
log.ProcessTraceMode = 0x10000000
log.EventRecordCallback = callback
handle = api.OpenTraceW(c.byref(log))
if handle == 0xffffffffffffffff:
    raise c.WinError(c.get_last_error())
try:
    rc = api.ProcessTrace(c.byref(c.c_uint64(handle)),1,None,None)
    if rc:
        raise c.WinError(rc)
finally:
    api.CloseTrace(handle)
print(counts, 'EventsLost field', log.EventsLost)
for t,tid,num,data in rows:
    print(lib['format_time'](t),tid,num,data.hex(' ',4))
