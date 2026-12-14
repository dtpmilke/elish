import argparse
import json
from pathlib import Path
from struct import unpack_from


RING_BYTES = 0x8000
PAYLOAD_BYTES = 0x30
TRAILER_BYTES = 0x0C
TRAILER_TIMESTAMP_BYTES = {0xA5A55A5A: 0, 0x5A5AA5A5: 8}


def read_contexts(ring, cursor, token):
    if len(ring) != RING_BYTES:
        raise ValueError("Expected the verified default QDI memory-map ring size")
    if not 0 <= cursor <= 0xFFFFFFFF or not 0 <= token <= 0xFFFFFFFF:
        raise ValueError("QDI cursor and submit token must both be unsigned DWORDs")
    doubled = ring + ring
    contexts = []
    for trailer_offset in range(RING_BYTES):
        magic, sequence, tag, size = unpack_from("<IIHH", doubled, trailer_offset)
        if magic not in TRAILER_TIMESTAMP_BYTES or tag != 0x35 or size != PAYLOAD_BYTES:
            continue
        timestamp_bytes = TRAILER_TIMESTAMP_BYTES[magic]
        age = (cursor - trailer_offset - TRAILER_BYTES) % RING_BYTES
        if age + size + timestamp_bytes + TRAILER_BYTES > RING_BYTES:
            continue
        start = (trailer_offset - size - timestamp_bytes) % RING_BYTES
        subtype = unpack_from("<I", doubled, start)[0]
        zero, logged_token = unpack_from("<II", doubled, start + 8)
        if subtype not in (1, 3) or zero != 0 or logged_token != token:
            continue
        context_offset = 0x18 if subtype == 1 else 0x10
        context = unpack_from("<Q", doubled, start + context_offset)[0]
        if context >> 48 != 0xFFFF or context & 7:
            continue
        row = {
            "token": logged_token,
            "context_cpu_va": hex(context),
            "subtype": subtype,
            "sequence": sequence,
            "bytes_from_reservation_head": age,
        }
        if subtype == 1:
            row["table_root_raw"] = hex(unpack_from("<Q", doubled, start + 0x20)[0])
        if timestamp_bytes:
            row["timestamp_raw"] = unpack_from("<Q", doubled, start + size)[0]
        contexts.append(row)
    return sorted(contexts, key=lambda row: row["bytes_from_reservation_head"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Find candidate p2j QDI context records by the observed submit token")
    parser.add_argument("ring", type=Path)
    parser.add_argument("--cursor", type=lambda value: int(value, 0), required=True)
    parser.add_argument("--token", type=lambda value: int(value, 0), required=True)
    args = parser.parse_args()
    print(json.dumps(read_contexts(args.ring.read_bytes(), args.cursor, args.token), indent=2))
