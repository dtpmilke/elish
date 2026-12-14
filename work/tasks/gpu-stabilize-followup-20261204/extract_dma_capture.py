import argparse
import json
import re
import struct
from pathlib import Path


LINE = re.compile(
    r"^\s*(?:\d+\s*:\s*kd>\s*)?"
    r"(?P<address>[0-9a-fA-F]{8}(?:`?[0-9a-fA-F]{8})?)\s+"
    r"(?P<words>(?:[0-9a-fA-F]{8}\s+)+)\s*$"
)


def extract(log: str, marker: str, dwords: int):
    begin = f"[ELISH-{marker}-BEGIN]"
    end = f"[ELISH-{marker}-END]"
    blocks = []
    start = 0
    while True:
        left = log.find(begin, start)
        if left < 0:
            break
        right = log.find(end, left + len(begin))
        if right < 0:
            raise ValueError("capture marker has no END")
        words = []
        addresses = []
        for line in log[left + len(begin):right].splitlines():
            match = LINE.match(line)
            if not match:
                continue
            base = int(match.group("address").replace("`", ""), 16)
            row = [int(word, 16) for word in match.group("words").split()]
            addresses.extend(base + index * 4 for index in range(len(row)))
            words.extend(row)
        if len(words) != dwords:
            raise ValueError(f"expected {dwords} DWORDs, got {len(words)}")
        blocks.append((addresses[0] if addresses else None, words))
        start = right + len(end)
    if len(blocks) != 1:
        raise ValueError(f"expected exactly one complete capture, got {len(blocks)}")
    address, words = blocks[0]
    return address, words


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("log", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--marker", default="DMA3900")
    parser.add_argument("--dwords", type=lambda value: int(value, 0), default=0xF3C)
    args = parser.parse_args()
    address, words = extract(args.log.read_text(encoding="utf-8", errors="replace"), args.marker, args.dwords)
    args.output.write_bytes(b"".join(struct.pack("<I", word) for word in words))
    print(json.dumps({"output": str(args.output), "address": hex(address), "dwords": len(words), "bytes": len(words) * 4}))


if __name__ == "__main__":
    main()
