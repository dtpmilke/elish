import ctypes as c
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from struct import unpack_from
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'gpu-swarm-20261204' / 'etl-forensics'))
from exact_forensics_report_data import DXG, EPOCH, RecordCallback, TraceLogfile, advapi, fmt

LOWER = datetime.fromisoformat('2026-12-04T23:14:05.674650+04:00')
UPPER = datetime.fromisoformat('2026-12-04T23:14:09.914000+04:00')
SELECTED = {22, 179, 450, 451, 538, 539, 540, 547, 548, 551, 552}
CONTEXT = 0xFFFF8609EE824B40
FENCE_IDS = {2389, 2390, 2391}


def ticks(time):
    interval = time.astimezone(timezone.utc) - EPOCH
    return (interval.days * 86400 + interval.seconds) * 10_000_000 + interval.microseconds * 10


def audit(path):
    total = Counter()
    window = Counter()
    examples = []
    first, last = ticks(LOWER), ticks(UPPER)

    @RecordCallback
    def on_record(pointer):
        record = pointer.contents
        header = record.header
        if bytes(header.ProviderId) != DXG:
            return
        event = header.EventId
        total[event] += 1
        if first <= header.TimeStamp <= last:
            window[event] += 1
            if event not in SELECTED or not record.data:
                return
            data = c.string_at(record.data, record.data_size)
            if event in (22, 179) and (len(data) < 8 or unpack_from('<Q', data)[0] != CONTEXT):
                return
            if event in (551, 552):
                count = unpack_from('<I', data)[0]
                if len(data) < 4 + count * 28:
                    return
                values = unpack_from(f'<{count}Q', data, 4 + count * 16)
                if FENCE_IDS.isdisjoint(values):
                    return
            if len(examples) < 40:
                examples.append((fmt(header.TimeStamp), event, header.ProcessId, header.ThreadId, data.hex()))

    log = TraceLogfile()
    log.LogFileName = str(path.resolve(strict=True))
    log.ProcessTraceMode = 0x10000000
    log.EventRecordCallback = on_record
    handle = advapi.OpenTraceW(c.byref(log))
    if handle == 0xFFFFFFFFFFFFFFFF:
        raise c.WinError(c.get_last_error())
    try:
        result = advapi.ProcessTrace(c.byref(c.c_uint64(handle)), 1, None, None)
        if result:
            raise c.WinError(result)
    finally:
        advapi.CloseTrace(handle)
    print(path.name, 'EventsLost', log.EventsLost)
    print('selected IDs (whole trace / window)', {event: (total[event], window[event]) for event in sorted(SELECTED)})
    print('all window counts', dict(sorted(window.items())))
    for row in examples:
        print(*row)


if __name__ == '__main__':
    audit(Path(sys.argv[1]))
