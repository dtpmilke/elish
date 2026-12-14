import argparse
import json
from pathlib import Path
from struct import unpack_from


SECTION_POINTER = 0x32C
SECTION_LENGTH = 0x330
IB1_SECTION = 0xA08
IB1_MAGIC = 0xFADEBAC1
MAX_SECTION_DWORDS = 0x60
MAX_CAPTURE_BYTES = IB1_SECTION + 4 * MAX_SECTION_DWORDS
DWORD = 0xFFFFFFFF


def decode_save(capture, gpu_record):
    if not SECTION_LENGTH + 4 <= len(capture) <= MAX_CAPTURE_BYTES:
        raise ValueError("Captured SAVE prefix is outside the documented bounds")
    section, dwords = unpack_from("<II", capture, SECTION_POINTER)
    if section != (gpu_record + IB1_SECTION) & 0xFFFFFFFF:
        raise ValueError("IB1 section pointer does not match the supplied GPU record")
    if not 9 <= dwords <= MAX_SECTION_DWORDS or IB1_SECTION + 4 * dwords > len(capture):
        raise ValueError("IB1 section length does not fit the captured prefix")
    if (dwords - 6) % 3:
        raise ValueError("IB1 section does not contain whole bank entries")
    magic, bank, base_lo, base_hi, count, position = unpack_from("<6I", capture, IB1_SECTION)
    if magic != IB1_MAGIC:
        raise ValueError("IB1 SAVE section does not have the selector-0 marker")
    banks = [unpack_from("<III", capture, IB1_SECTION + 4 * offset) for offset in range(6, dwords, 3)]
    return {
        "gpu_record": hex(gpu_record),
        "section_gpu_address": hex(gpu_record + IB1_SECTION),
        "section_dwords": dwords,
        "bank_control_raw": hex(bank),
        "ib1_base": hex(base_lo | base_hi << 32),
        "saved_count_raw": count,
        "saved_position_raw": position,
        "bank_slots": [{"base": hex(lo | hi << 32), "count_raw": count} for lo, hi, count in banks],
    }


def compare_save(before, after, gpu_record):
    decoded = decode_save(after, gpu_record)
    end = IB1_SECTION + 4 * decoded["section_dwords"]
    if len(before) < end:
        raise ValueError("Before capture is too short to compare the complete section")
    decoded["section_bytes_changed"] = before[IB1_SECTION:end] != after[IB1_SECTION:end]
    decoded["section_header_changed"] = before[SECTION_POINTER:SECTION_LENGTH + 4] != after[SECTION_POINTER:SECTION_LENGTH + 4]
    return decoded


def replay_anchor(decoded, ib_base, ib_dwords):
    """Return the intermediate selector-0 replay location, given the original IB."""
    if not decoded["section_bytes_changed"]:
        raise ValueError("Freshness of the SAVE section could not be established")
    if not 0 < ib_base < (1 << 49) or ib_base & 3 or not 0 < ib_dwords <= 0xFFFFF:
        raise ValueError("Invalid original first IB address or length")
    if int(decoded["ib1_base"], 0) != ib_base or decoded["saved_count_raw"] != ib_dwords:
        raise ValueError("Saved base and raw count do not match the original first IB")

    bank = int(decoded["bank_control_raw"], 0)
    used_banks = (bank & 0xF) + (bank >> 4)
    if not 0 <= bank <= 0xFF or decoded["section_dwords"] != 6 + 3 * max(used_banks, 1):
        raise ValueError("SAVE bank control does not match the recorded section length")
    if used_banks == 0:
        raise ValueError("The zero-bank RESTORE path does not resume this IB")

    position = decoded["saved_position_raw"]
    if not 0 <= position <= ib_dwords:
        raise ValueError("Saved position is outside the original first IB")
    if (ib_base & DWORD) + 4 * position > DWORD:
        raise ValueError("RESTORE low32 addition would wrap without carrying into the high DWORD")
    return {
        "position_dwords": position,
        "intermediate_gpu_address": hex(ib_base + 4 * position),
        "intermediate_remaining_dwords": ib_dwords - position,
        "at_end_of_ib": position == ib_dwords,
    }


def packet_at_anchor(ib, ib_dwords, position):
    if len(ib) != 4 * ib_dwords or not 0 <= position <= ib_dwords:
        raise ValueError("IB bytes or position do not fit the original descriptor")
    if position == ib_dwords:
        return None

    offset = 0
    while offset <= position:
        header, = unpack_from("<I", ib, 4 * offset)
        kind = header >> 28
        if kind == 4:
            size, number = header & 0x7F, (header >> 8) & 0x7FFFF
            size_parity, number_parity = (header >> 7) & 1, (header >> 27) & 1
        elif kind == 7 and not header & 0x0F004000:
            size, number = header & 0x3FFF, (header >> 16) & 0x7F
            size_parity, number_parity = (header >> 15) & 1, (header >> 23) & 1
        else:
            raise ValueError(f"Unsupported PM4 header at DWORD {offset}")
        if not ((size.bit_count() + size_parity) & 1 and (number.bit_count() + number_parity) & 1):
            raise ValueError(f"PM4 parity check failed at DWORD {offset}")

        end = offset + 1 + size
        if end > ib_dwords:
            raise ValueError(f"PM4 packet at DWORD {offset} extends past the original IB")
        if position < end:
            return {
                "header_offset_dwords": offset,
                "offset_in_packet_dwords": position - offset,
                "packet_type": kind,
                "opcode" if kind == 7 else "register": hex(number),
                "header": hex(header),
                "payload_dwords": size,
            }
        offset = end


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Decode a bounded, same-context SQE093 IB1 SAVE capture")
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    parser.add_argument("--gpu-record", type=lambda value: int(value, 0), required=True)
    parser.add_argument("--binding", type=Path, help="First IB binding produced by bind_first_ib_qdi.py")
    parser.add_argument("--ib-bytes", type=Path, help="Independently verified bytes of that exact first IB")
    args = parser.parse_args()
    if args.ib_bytes and not args.binding:
        parser.error("--ib-bytes requires --binding")
    try:
        result = compare_save(args.before.read_bytes(), args.after.read_bytes(), args.gpu_record)
        if args.binding:
            binding = json.loads(args.binding.read_text(encoding="utf-8-sig"))
            if int(binding["gpu_save_record"], 0) != args.gpu_record:
                raise ValueError("Binding and SAVE record addresses differ")
            anchor = replay_anchor(result, int(binding["first_ib_gpu_va"], 0), binding["first_ib_dwords"])
            result["replay_anchor"] = anchor
            if args.ib_bytes:
                anchor["pm4_packet_containing_anchor"] = packet_at_anchor(
                    args.ib_bytes.read_bytes(), binding["first_ib_dwords"], anchor["position_dwords"]
                )
        print(json.dumps(result, indent=2))
    except (KeyError, ValueError) as exc:
        parser.exit(1, f"{exc}\n")
