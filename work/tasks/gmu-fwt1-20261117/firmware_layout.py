"""Parse GMU block headers; never infer loaded bytes from allocation extents.

Offline only. A loaded payload is not proof of executable permission or free RAM.
"""
from dataclasses import dataclass
from pathlib import Path
import hashlib
import json
import struct


@dataclass(frozen=True)
class Block:
    header: int
    address: int
    size: int
    kind: int
    value: int

    @property
    def payload(self):
        return self.header + 16


def parse_blocks(data):
    blocks, offset = [], 0
    while offset < len(data):
        if len(data) - offset < 16:
            raise ValueError(f"truncated header at file {offset:#x}")
        address, size, kind, value = struct.unpack_from('<4I', data, offset)
        if size > len(data) - offset - 16 or address + size > 0x100000000:
            raise ValueError(f"invalid payload at file {offset:#x}: size={size:#x}")
        blocks.append(Block(offset, address, size, kind, value))
        offset += 16 + size
    return blocks


def address_to_offset(blocks, address, size=1):
    if size <= 0:
        raise ValueError('range size must be positive')
    found = [b for b in blocks if b.size and
             b.address <= address and address + size <= b.address + b.size]
    if len(found) != 1:
        raise ValueError(f"range {address:#x}+{size:#x}: expected one loaded payload, got {len(found)}")
    return found[0].payload + address - found[0].address


def offset_to_address(blocks, offset):
    found = [b for b in blocks if b.size and b.payload <= offset < b.payload + b.size]
    if len(found) != 1:
        raise ValueError(f"file {offset:#x} is not uniquely inside a payload")
    return found[0].address + offset - found[0].payload


def require_fwt1_layout(data):
    """Fail before outputs are written: historical cave is not loaded code."""
    blocks = parse_blocks(data)
    address_to_offset(blocks, 0x1c84, 4)
    address_to_offset(blocks, 0x9e00, 0x18)
    return blocks


def audit(original, patched):
    if len(original) != len(patched):
        raise ValueError('firmware sizes differ')
    blocks = parse_blocks(original)
    if parse_blocks(patched) != blocks:
        raise ValueError('firmware block headers changed')
    changes = []
    for offset, (before, after) in enumerate(zip(original, patched)):
        if before != after:
            changes.append({'file': hex(offset),
                            'loaded_address': hex(offset_to_address(blocks, offset)),
                            'before': before, 'after': after})
    try:
        require_fwt1_layout(original)
        cave_error = None
    except ValueError as error:
        cave_error = str(error)
    return {
        'original_sha256': hashlib.sha256(original).hexdigest(),
        'patched_sha256': hashlib.sha256(patched).hexdigest(),
        'blocks': [{'header': hex(b.header), 'address': hex(b.address),
                    'size': hex(b.size), 'kind': b.kind, 'value': hex(b.value),
                    'payload': hex(b.payload) if b.size else None,
                    'loaded_end_exclusive': hex(b.address + b.size) if b.size else None}
                   for b in blocks],
        'fwt1_layout_valid': cave_error is None,
        'fwt1_layout_error': cave_error,
        'legacy_cave_file': hex(0x9e00 - 0x624),
        'legacy_cave_actual_address': hex(offset_to_address(blocks, 0x9e00 - 0x624)),
        'counter_file': hex(address_to_offset(blocks, 0x10004500, 4)),
        'counter_note': 'Inside initialized DATA payload; absence of literal references does not prove it is free.',
        'changes': changes,
        'limitations': ['Payload presence does not establish runtime execution or permissions.',
                        'This audit does not prove the causal chain to SMMU FAR 0xc000.'],
    }


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('original', type=Path)
    parser.add_argument('patched', type=Path)
    args = parser.parse_args()
    result = audit(args.original.read_bytes(), args.patched.read_bytes())
    print(json.dumps(result, indent=2))
    raise SystemExit(0 if result['fwt1_layout_valid'] else 2)
