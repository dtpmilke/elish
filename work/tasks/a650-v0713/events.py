"""Decode local ETL event payloads using the project's x64 EVENT_RECORD reader."""
from pathlib import Path
import runpy
import ctypes as c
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
counts = Counter()
rows = []
@lib['RecordCallback']
def callback(event):
    entry = event.contents
    guid = bytes(entry.ProviderId)
    if guid == lib['DXG'] and entry.EventId in (222,223):
        r = c.cast(event,c.POINTER(Record)).contents
        data = c.string_at(r.data,r.size) if r.size else b''
        rows.append((entry.TimeStamp,entry.DescriptorRemainder[0],entry.EventId,data))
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
if log.EventsLost:
    raise ValueError('ETL reports losses')
from power import decode
import json, hashlib
path=Path(sys.argv[1])
sets=decode(rows)
with path.open('rb') as stream:
    digest=hashlib.file_digest(stream,'sha256').hexdigest()
print(json.dumps(dict(trace=path.name,sha256=digest,snapshots=sets),indent=2))
