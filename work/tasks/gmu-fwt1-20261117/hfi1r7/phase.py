"""Read and classify the current L0 snapshot during one confirmed KD stop."""
import hashlib
import math
from pathlib import Path
import re
import struct
import sys
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'hfi1r6'))
from wire import Wire, break_id

SLOT_RVA = 0x1c6b80
SIZE = 0x2800
RECORD = struct.Struct('<Q8I')
ADDRESS = re.compile(r'[0-9a-fA-F]{8}`?[0-9a-fA-F]{8}')


def address(token):
    if not ADDRESS.fullmatch(token):
        raise ValueError('incomplete KD address')
    return int(token.replace('`', ''), 16)


def check_range(start, size, alignment):
    if (type(start) is not int or not 0xffff800000000000 <= start <= (1 << 64) - size
            or start % alignment):
        raise ValueError('invalid kernel address range or alignment')


def pointer_command(base):
    check_range(base, 0x35b000, 4096)
    return f'dq 0x{base + SLOT_RVA:x} L1'


def dump_command(ptr):
    check_range(ptr, SIZE, 8)
    return f'dd 0x{ptr:x} L0xa00'


def decode_pointer(output, base):
    words = output.split()
    if len(words) != 2 or address(words[0]) != base + SLOT_RVA:
        raise ValueError('unexpected pointer-cell output')
    ptr = address(words[1])
    check_range(ptr, SIZE, 8)
    return ptr


class PhaseWire(Wire):
    """A dd is authorized once, at the cursor of the confirmed pointer read."""
    _next_dump = None

    def allow_read(self, command):
        if command == pointer_command(self.adapter.pins.module_base):
            return True
        if command.startswith('dd '):
            return self._next_dump == (command, self.cursor, break_id(self.probe))
        return super().allow_read(command)

    def command(self, kdtext, timeout):
        base = self.adapter.pins.module_base
        try:
            reply = super().command(kdtext, timeout)
        finally:
            self._next_dump = None
        if kdtext == pointer_command(base):
            ptr = decode_pointer(reply.output, base)
            self._next_dump = dump_command(ptr), reply.cursor, break_id(reply.probe)
        return reply


def decode_dump(output, ptr):
    data = bytearray()
    for line in output.splitlines():
        words = line.split()
        if len(words) < 2 or address(words[0]) != ptr + len(data):
            raise ValueError('missing, repeated or noncontiguous L0 rows')
        for word in words[1:]:
            if not re.fullmatch(r'[0-9a-fA-F]{8}', word):
                raise ValueError('unreadable or malformed L0 word')
            data.extend(struct.pack('<I', int(word, 16)))
        if len(data) > SIZE:
            raise ValueError('excess L0 bytes')
    if len(data) != SIZE:
        raise ValueError('incomplete L0 dump')
    return bytes(data)


def read_phase(wire, base, *, timeout=12.):
    if base != wire.adapter.pins.module_base or not math.isfinite(timeout) or timeout <= 0:
        raise ValueError('invalid phase read base or budget')
    deadline = wire.adapter.now() + timeout

    def remaining():
        left = deadline - wire.adapter.now()
        if left < 1:
            raise ValueError('phase read budget exhausted')
        return left

    stop = break_id(wire.probe)
    first = wire.command(pointer_command(base), remaining())
    if break_id(first.probe) != stop:
        raise ValueError('stop changed during pointer read')
    ptr = decode_pointer(first.output, base)
    last = wire.command(dump_command(ptr), remaining())
    if break_id(last.probe) != stop or first.cursor == last.cursor:
        raise ValueError('no distinct confirmed data reply at original stop')
    # Wire.output is derived from the validated, complete raw ACK interval.
    data = decode_dump(last.output, ptr)
    records = []
    matched_slots = []
    for slot, (ts, seq, lr, *args, event_id) in enumerate(RECORD.iter_unpack(data)):
        if not any((ts, seq, lr, event_id, *args)):
            continue
        rva = (lr - base) & 0xffffffff
        records.append(dict(slot=slot, sequence=seq, timestamp=ts, rva=rva, id=event_id, args=args))
        if (event_id, rva) == (0x497, 0x2bec5c):
            matched_slots.append(slot)
    summary = dict(status='TIMEOUT_RECORDED' if matched_slots else 'NO_TIMEOUT', bytes=len(data),
                   sha256=hashlib.sha256(data).hexdigest(), record_count=len(records),
                   matched_slots=matched_slots, records=records, pointer=ptr, break_since=stop,
                   cursors=[first.cursor, last.cursor])
    wire.adapter._write(f'phase-{uuid4().hex}.json', summary)
    return summary
