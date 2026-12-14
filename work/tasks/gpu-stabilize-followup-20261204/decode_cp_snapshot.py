import json
import sys
from pathlib import Path
from struct import Struct


SNAPSHOT = Struct("<QIIIIQI4xQI4x")


def decode(data):
    if len(data) != SNAPSHOT.size:
        raise ValueError(f"Expected {SNAPSHOT.size:#x} bytes, got {len(data):#x}")

    ring_base, wptr, rptr, capacity, control, ib1, ib1_left, ib2, ib2_left = SNAPSHOT.unpack(data)
    count_bits = control & 0x3F
    capacity_valid = count_bits < 31 and capacity == 2 << count_bits
    pointers_valid = capacity_valid and wptr < capacity and rptr < capacity
    return {
        "ring_base": hex(ring_base),
        "control": hex(control),
        "capacity_dwords": capacity,
        "capacity_matches_control": capacity_valid,
        "wptr_raw": hex(wptr),
        "rptr_raw": hex(rptr),
        "pointers_in_range": pointers_valid,
        "distance_dwords": (wptr - rptr) % capacity if pointers_valid else None,
        "ib1_base": hex(ib1),
        "ib1_remaining_raw": hex(ib1_left),
        "ib2_base": hex(ib2),
        "ib2_remaining_raw": hex(ib2_left),
    }


if __name__ == "__main__":
    path = Path(sys.argv[1])
    print(json.dumps(decode(path.read_bytes()), indent=2))
