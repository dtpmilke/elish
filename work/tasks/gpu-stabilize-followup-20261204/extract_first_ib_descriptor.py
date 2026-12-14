import argparse
import json
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from read_preempt_capture import parse


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("capture", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    snapshots = parse(args.capture.read_text(encoding="utf-8", errors="replace"))
    if len(snapshots) != 1:
        raise ValueError(f"expected one preempt snapshot, got {len(snapshots)}")
    snapshot = snapshots[0]
    markers = snapshot["started_packet_markers"]
    first = int(markers["first_ib_index"])
    start = snapshot["ring_tail_first_index"]
    tail = snapshot["ring_tail"]
    offset = (first - start) % snapshot["capacity_dwords"]
    words = [int(word, 16) for word in tail[offset:offset + 4]]
    if len(words) != 4 or words[0] >> 28 != 7 or words[3] != markers["first_ib_dwords"]:
        raise ValueError("first IB descriptor is not fully present in the captured ring tail")
    gpu_va = words[1] | (words[2] & 0x1FFFF) << 32
    if gpu_va != int(markers["first_ib_gpu_va"], 0):
        raise ValueError("descriptor GPU VA does not match the bound first IB")
    args.output.write_bytes(b"".join(struct.pack("<I", word) for word in words))
    print(json.dumps({"output": str(args.output), "gpu_va": hex(gpu_va), "dwords": words[3], "descriptor_dwords": words}))


if __name__ == "__main__":
    main()
