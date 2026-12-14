import json
import re
import sys
from pathlib import Path
from struct import pack

from decode_cp_snapshot import decode


def enclosed(text, label):
    begin = rf"(?m)^\s*(?:\d+\s*:\s*kd>\s*)?\[ELISH-P2J-{label}-BEGIN\]\s*$"
    end = rf"(?m)^\s*(?:\d+\s*:\s*kd>\s*)?\[ELISH-P2J-{label}-END\]\s*$"
    first = re.search(begin, text)
    if not first:
        return None
    body = text[first.end():]
    last = re.search(end, body)
    if not last:
        raise ValueError(f"Missing end marker for {label}")
    return body[:last.start()]


def values(body, width):
    token = r"[a-f0-9`]+"
    rows = []
    for line in body.splitlines():
        parts = line.strip().split()
        if len(parts) < 2 or len(parts[0].replace("`", "")) != 16:
            continue
        if all(re.fullmatch(token, part, re.I) and len(part.replace("`", "")) == width for part in parts[1:]):
            rows.extend(int(part.replace("`", ""), 16) for part in parts[1:])
    return rows


def main():
    text = Path(sys.argv[1]).read_text(encoding="utf-8", errors="replace")
    if "--latest" in sys.argv[2:]:
        markers = list(re.finditer(r"(?m)^\s*(?:\d+\s*:\s*kd>\s*)?\[ELISH-P2J-CP-BEGIN\]\s*$", text))
        if markers:
            text = text[markers[-1].start():]
    snapshot = enclosed(text, "CP")
    if snapshot is None:
        raise SystemExit("No complete CP snapshot marker")

    cp = values(snapshot, 16)
    if len(cp) != 7:
        raise ValueError(f"Expected 7 QWORDs, found {len(cp)}")
    result = {"cp": decode(pack("<7Q", *cp)), "cp_log": snapshot.strip()}

    fence = enclosed(text, "FENCE")
    if fence is not None:
        words = values(fence, 8)
        if len(words) != 7:
            raise ValueError(f"Expected 7 fence DWORDs, found {len(words)}")
        result["driver_ram_token"] = words[3]
        result["driver_ram_completed"] = words[6]
        result["fence_log"] = fence.strip()

    reset = enclosed(text[text.index(snapshot) + len(snapshot):], "RESET")
    if reset is not None:
        result["reset_log"] = reset.strip()
        result["cp_marker_before_reset_marker"] = text.index(snapshot) < text.index(reset)

    ring = enclosed(text, "RING")
    if ring is not None:
        words = values(ring, 8)
        if len(words) != 0x60:
            raise ValueError(f"Expected 0x60 ring DWORDs, found {len(words):#x}")
        result["ring_tail_first_index"] = int(result["cp"]["wptr_raw"], 16) - len(words)
        result["ring_tail"] = [f"{word:08x}" for word in words]

    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
