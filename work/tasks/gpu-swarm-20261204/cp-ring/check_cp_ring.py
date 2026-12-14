from argparse import ArgumentParser
from collections import Counter
from hashlib import sha256
from itertools import groupby
from pathlib import Path
from struct import unpack
from uuid import UUID

from capstone import CS_ARCH_ARM64, CS_MODE_ARM, Cs
from pefile import PE


ROOT = Path(__file__).resolve().parents[4]
STOCK = ROOT / "work/pulled_gpu/qcdx/qcdxkm8250.sys"
P2J = ROOT / "work/dev/p2j/qcdxkm8250-s4a-p2j.unsigned.sys"
P1W = ROOT / "work/dev/p1w/qcdxkm8250-s4a-p1w.unsigned.sys"


def load(path, expected_sha256=None):
    data = path.read_bytes()
    digest = sha256(data).hexdigest()
    if expected_sha256 is not None and digest != expected_sha256:
        raise ValueError(f"Unexpected SHA-256 for {path}: {digest}")
    pe = PE(data=data, fast_load=True)
    print(f"{path.name}: {len(data)} B, {digest}")
    return pe, data


def section_ranges(pe):
    return {
        s.Name.rstrip(b"\0").decode(): (s.PointerToRawData, s.SizeOfRawData, s.VirtualAddress)
        for s in pe.sections
    }


def count_diff(stock, p2j, sections, catalog):
    byte_counts = Counter()
    run_counts = Counter()
    for different, group in groupby(range(len(stock)), key=lambda i: stock[i] != p2j[i]):
        if not different:
            continue
        start = next(group)
        length = 1 + sum(1 for _ in group)
        name, offset, section_rva = next(
            ((n, raw_offset, rva) for n, (raw_offset, raw_size, rva) in sections.items()
             if raw_offset <= start < raw_offset + raw_size),
            ("file headers", 0, 0),
        )
        byte_counts[name] += length
        run_counts[name] += 1
        if catalog:
            print(f"{name:12s} off={start:#08x} rva={start - offset + section_rva:#08x} length={length}")
    print(f"Raw diff: {sum(byte_counts.values())} bytes, {sum(run_counts.values())} contiguous runs")
    for name in byte_counts:
        print(f"  {name}: {byte_counts[name]} bytes, {run_counts[name]} runs")


def show_disasm(pe, *ranges):
    decoder = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
    for start, stop in ranges:
        for ins in decoder.disasm(pe.get_data(start, stop - start), start):
            print(f"  0x{ins.address:06x}: {ins.bytes.hex()} {ins.mnemonic} {ins.op_str}")


def main():
    parser = ArgumentParser(description="Inspect local Adreno driver images and their common PE range.")
    parser.add_argument("--catalog", action="store_true", help="print every differing contiguous file range")
    args = parser.parse_args()
    stock_pe, stock = load(STOCK, "ff4846e4533708e4efd3a18971eefcd2ea438b10d31f266d569c65d9eae70ed5")
    p2j_pe, p2j = load(P2J, "b6ed5d8c98aeaa13d4f2d28ce4ae9ca76e04c0dc919521dbf90b757497479f93")
    p1w_pe, _ = load(P1W)
    p2j_layout = section_ranges(p2j_pe)
    if section_ranges(stock_pe) != p2j_layout:
        raise ValueError("PE layouts differ")
    security = stock_pe.OPTIONAL_HEADER.DATA_DIRECTORY[4]
    print(f"Stock certificate table: file offset {security.VirtualAddress:#x}, {security.Size} bytes")
    if len(stock) != len(p2j) and (security.VirtualAddress, security.Size) != (len(p2j), len(stock) - len(p2j)):
        raise ValueError("Stock-only tail differs from the certificate table")
    count_diff(stock[:len(p2j)], p2j, p2j_layout, args.catalog)

    print("p1w-vs-p2j key executable ranges:")
    for lo, hi in [(0x1C304, 0x1CB90), (0x1DFA0, 0x1E090), (0x2B8B98, 0x2B8C58)]:
        if p1w_pe.get_data(lo, hi - lo) != p2j_pe.get_data(lo, hi - lo):
            raise ValueError(f"p1w/p2j differ in the checked range {lo:#x}..{hi:#x}")
        print(f"  [{lo:#x}, {hi:#x}): identical")

    print("Ring branch, size leaf, emitter, budget call:")
    show_disasm(p2j_pe, (0x1C6C0, 0x1C718), (0x1C8B8, 0x1C924), (0x1DFA0, 0x1E088), (0x2B8BC8, 0x2B8C54))
    print("Ring literals (not CPU instructions):")
    for rva in (0x1E088, 0x1E08C):
        word, = unpack("<I", p2j_pe.get_data(rva, 4))
        print(f"  0x{rva:06x}: 0x{word:08x}")

    print("Engine DDI registrations and implementation:")
    show_disasm(p2j_pe, (0x138C4, 0x138D8), (0x139D0, 0x139E0), (0x13B84, 0x13B9C),
                (0x13D58, 0x13D70), (0x13DAC, 0x13DC0), (0x153E0, 0x154D0),
                (0x299FD0, 0x29A408), (0x2B72B4, 0x2B72CC))
    print("Internal preempt and ring publication:")
    show_disasm(p2j_pe, (0x1CD30, 0x1CD60), (0x1CE44, 0x1CE9C), (0x1A94C, 0x1A990))

    print("ETW/WPP registration and UUIDs:")
    show_disasm(p2j_pe, (0x29336C, 0x2933F0), (0x2931AC, 0x2931C8),
                (0x8B14C, 0x8B158), (0x291E70, 0x291E7C), (0x29A584, 0x29A59C))
    for rva in (0x1968E0, 0x195A10, 0x194AC8, 0x194AB8, 0x196130, 0x195B10, 0x195B70, 0x195BC0):
        print(f"  0x{rva:06x}: {UUID(bytes_le=p2j_pe.get_data(rva, 16))}")


if __name__ == "__main__":
    main()
