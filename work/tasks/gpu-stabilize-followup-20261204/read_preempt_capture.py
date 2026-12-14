import json
from pathlib import Path
import re
import sys

from read_kd_capture import enclosed, values


def find_completion_markers(tail, first_index, token, capacity=0x4000):
    def ring_index(offset):
        return (first_index + offset) % capacity

    for start in range(len(tail) - 3):
        if tail[start] != 0x703D8003 or tail[start + 3] != token:
            continue
        gpu_fence = tail[start + 1] | tail[start + 2] << 32
        ccu_writes = []
        first_ib = None
        root_updates = []
        tlb_waits = []
        context_records = []
        offset = start + 4
        while offset < len(tail):
            header = tail[offset]
            kind = header >> 28
            if kind not in (4, 7):
                break
            count = header & (0x3FFF if kind == 7 else 0x7F)
            args = tail[offset + 1:offset + 1 + count]
            if len(args) != count:
                break
            if first_ib is None:
                if header == 0x70D38003:
                    root_updates.append({
                        "index": ring_index(offset),
                        "encoded_root": hex(args[0] | args[1] << 32),
                        "context_id": args[2],
                    })
                if header == 0x70BC8006 and args[1] in (0x2A1FD, 0x121FD):
                    tlb_waits.append(ring_index(offset))
                if header == 0x70D6800F and args[0::3] == [0, 1, 2, 3, 4]:
                    context_records.append(hex(args[4] | (args[5] & 0x1FFFF) << 32))
                if header == 0x70BF8003:
                    first_ib = {
                        "offset": offset,
                        "gpu_va": hex(args[0] | args[1] << 32),
                        "dwords": args[2],
                    }
            if header == 0x70460004 and args[3] == token:
                address = args[1] | args[2] << 32
                if args[0] in (0x1C, 0x1D) and address == gpu_fence + 0x30:
                    ccu_writes.append(offset)
                if args[0] == 0x80000004 and address == gpu_fence + 8:
                    if first_ib is not None and ccu_writes and first_ib["offset"] < ccu_writes[0]:
                        return {
                            "gpu_fence_base": hex(gpu_fence),
                            "start_index": ring_index(start),
                            "smmu_table_update_packets_before_ib": root_updates,
                            "explicit_tlb_wait_indices_before_ib": tlb_waits,
                            "pseudo_id1_gpu_records_before_ib": context_records,
                            "first_ib_index": ring_index(first_ib["offset"]),
                            "first_ib_gpu_va": first_ib["gpu_va"],
                            "first_ib_dwords": first_ib["dwords"],
                            "ccu_timestamp_indices": [ring_index(index) for index in ccu_writes],
                            "completion_index": ring_index(offset),
                        }
                    break
            if header == 0x703D8003:
                break
            offset += count + 1
    return None


def read_ring_tail(entry, capacity, wptr):
    ring = enclosed(entry, "PREEMPT-RING")
    wrapped = enclosed(entry, "PREEMPT-RING-WRAP")
    if ring is not None and wrapped is not None:
        raise ValueError("Multiple ring layouts for one preempt snapshot")
    if ring is not None:
        tail = values(ring, 8)
        if len(tail) != 0x100 or not 0x100 <= wptr < capacity:
            raise ValueError("Invalid contiguous preempt ring tail")
        return tail
    if wrapped is not None:
        markers = re.findall(
            r"(?m)^\s*(?:\d+\s*:\s*kd>\s*)?\[ELISH-P2J-PREEMPT-RING-WRAP-(BEGIN|END)\]\s*$",
            entry,
        )
        if markers != ["BEGIN", "END"] or capacity != 0x4000 or not 0 <= wptr < 0x100:
            raise ValueError("Invalid wrapped preempt ring tail")
        addresses = []
        words = []
        for line in wrapped.splitlines():
            parts = line.split()
            if not parts or not re.fullmatch(r"[a-fA-F0-9]{8}`?[a-fA-F0-9]{8}", parts[0]):
                continue
            if len(parts) < 2 or any(not re.fullmatch(r"[a-fA-F0-9]{8}", word) for word in parts[1:]):
                raise ValueError("Malformed DWORD line in wrapped preempt ring tail")
            base = int(parts[0].replace("`", ""), 16)
            addresses.extend(base + 4 * index for index in range(len(parts) - 1))
            words.extend(int(word, 16) for word in parts[1:])
        if len(words) != 0x200:
            raise ValueError("Expected two 0x100-DWORD sections in wrapped preempt ring tail")
        head = addresses[0x100]
        expected = list(range(head + 0xFC00, head + 0x10000, 4)) + list(range(head, head + 0x400, 4))
        if addresses != expected:
            raise ValueError("Unexpected address order in wrapped preempt ring tail")
        return words[wptr:0x100 + wptr]
    return None


def parse(log):
    marker = r"(?m)^\s*(?:\d+\s*:\s*kd>\s*)?\[ELISH-P2J-PREEMPT-RAM-BEGIN\]\s*$"
    starts = [match.start() for match in re.finditer(marker, log)]
    snapshots = []
    for start, end in zip(starts, starts[1:] + [len(log)]):
        entry = log[start:end]
        ram = enclosed(entry, "PREEMPT-RAM")
        words = values(ram, 8)
        mode = values(ram, 16)
        if len(words) not in (9, 11) or len(mode) != 1:
            raise ValueError("Unexpected layout in a preempt RAM snapshot")
        snapshot = {
            "capacity_dwords": words[0],
            "cpu_cached_rptr": hex(words[1]),
            "cpu_wptr": hex(words[2]),
            "submitted": words[3],
            "started": words[4],
            "completed": words[6],
            "fence_at_0x28": hex(words[7]),
            "fence_at_0x54": hex(words[8]),
            "preempt_mode_bits": hex(mode[0]),
            "preempt_mode_bit26": bool(mode[0] & (1 << 26)),
            "ram_log": ram.strip(),
        }
        for register, field in (("x20", "device_cpu_va"), ("x1", "preempt_fence")):
            match = re.search(rf"(?mi)^\s*{register}=([0-9a-f]{{16}})\s*$", ram)
            if match:
                snapshot[field] = hex(int(match[1], 16))
        if len(words) == 11:
            snapshot["rptr_shadow_slot_at_0x18"] = hex(words[9])
            snapshot["ccu_timestamp_slot_at_0x30"] = words[10]
        tail = read_ring_tail(entry, words[0], words[2])
        if tail is not None:
            snapshot["ring_tail_first_index"] = (words[2] - len(tail)) % words[0]
            snapshot["ring_tail"] = [f"{word:08x}" for word in tail]
            markers = find_completion_markers(tail, snapshot["ring_tail_first_index"], words[4], words[0])
            if markers is not None:
                snapshot["started_packet_markers"] = markers
                if len(words) == 11:
                    snapshot["matching_ccu_timestamp_visible"] = words[10] == words[4]
        snapshots.append(snapshot)
    return snapshots


if __name__ == "__main__":
    text = Path(sys.argv[1]).read_text(encoding="utf-8", errors="replace")
    print(json.dumps(parse(text), indent=2))
