"""Offline cross-check of the 12 December GPU0 switch and matching triage dump."""
from pathlib import Path
import hashlib
import re
import struct

here = Path(__file__).resolve().parent
src = here.parent / 'qcdx-0d1e'
node = r'ACPI\VEN_QCOM&DEV_253A&SUBSYS_MTP08250&REV_0D1E\0'

def check(ok, label):
    if not ok:
        raise ValueError(label)

def verify_switch(log):
    lines = log.splitlines()
    def position(pattern):
        return next(i for i, line in enumerate(lines) if re.fullmatch(pattern, line))
    gpu = re.escape(node)
    order = [
        'BOOT=2026-12-12T15:25:45.1887630\\+04:00',
        'node=' + gpu + ' service=BasicDisplay problem=0 status=0180200a',
        'SWITCH_RC=0',
        'NODE=' + gpu + ' SERVICE=QCDX STATUS=Error PROBLEM=CM_PROB_FAILED_POST_START',
        'DEVPKEY_Device_ProblemCode=43',
        r'QCDX\s+Stopped',
        'SWITCH_NOT_HEALTHY',
        'node=' + gpu + ' service=QCDX problem=43 status=01802400',
        'INSTALL_OK mode=2 reboot=0',
        'RESTORE_RC=0',
        'NODE=' + gpu + ' SERVICE=BasicDisplay STATUS=OK PROBLEM=CM_PROB_NONE',
        'DEVPKEY_Device_ProblemCode=0',
    ]
    positions = [position(p) for p in order]
    check(positions == sorted(positions), 'switch chronology')
    return [i + 1 for i in positions]

log = (src / 'switch.log').read_text(encoding='utf-8-sig')
print('switch.log lines', verify_switch(log))
for bad in (log.replace('problem=43', 'problem=0'), log.replace('REV_0D1E', 'REV_011E'),
            'RESTORE_RC=0\n' + log):
    try:
        verify_switch(bad)
    except (StopIteration, ValueError):
        continue
    raise ValueError('accepted negative control')

cfg = Path(r'C:\Program Files (x86)\Windows Kits\10\Include\10.0.26100.0\shared\cfg.h').read_text(encoding='latin1')
for name, mask in [('DN_DRIVER_LOADED', 2), ('DN_STARTED', 8), ('DN_HAS_PROBLEM', 1024),
                   ('CM_PROB_FAILED_POST_START', 43)]:
    value = re.search(r'#define\s+' + name + r'\s+\(?(0x[0-9a-fA-F]+)', cfg)
    check(value and int(value[1], 16) == mask, name)
    if name.startswith('DN_'):
        print(name, 'BasicDisplay before / QCDX failed:', bool(0x0180200a & mask), bool(0x01802400 & mask))

b = (src / 'elish-109-3602b0cd447b.dmp').read_bytes()
check(hashlib.sha256(b).hexdigest() == '3602b0cd447bbb7c8d69ece222b1f5dff10f53cda1ea616e682119b82fca3c23', 'dump identity')
# Layout specific to this dump, from .dumpdebug and lm, not a generic dump reader.
offset = 0xf5e8
count, = struct.unpack_from('<Q', b, offset)
check(count == 18, 'unloaded count')
records = []
for i in range(count):
    pos = offset + 8 + i * 56
    n, capacity, ptr, name, start, end = struct.unpack_from('<HH4xQ24sQQ', b, pos)
    check(n <= capacity <= 24 and n % 2 == 0 and start < end, 'record bounds')
    if name[:n].decode('utf-16le').lower().startswith('qcdx'):
        records.append((pos, start, end))
check(records == [(0xf628, 0xfffff800238e0000, 0xfffff80023c40000)], 'QCDX range')
for token in ('qcdx', 'dev_253a', 'rev_0d1e', 'oem7.inf', 'basicdisplay'):
    print(token, 'ASCII / UTF16LE hits', *(b.lower().count(token.encode(enc)) for enc in ('ascii', 'utf-16le')))
print('PASS: QCDX stopped before restore, one unloaded entry, no unload timestamp in record')
