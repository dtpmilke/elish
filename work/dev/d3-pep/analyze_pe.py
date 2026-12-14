#!/usr/bin/env python3
"""Разбор PE qcpep8250.src.sys: секции, маппинг RVA патчей -> файловое смещение."""
import pefile

SRC = r"C:\elish-pc\work\dev\qcpep-icb\qcpep8250.src.sys"

# Пункты патча: (rva, new_bytes_hex, old_bytes_hex, kd_cmd)
PATCHES = [
    (0x17EB8E, "35",           "32",           "eb +0x17eb8e 35"),
    (0x17EB96, "34",           "33",           "eb +0x17eb96 34"),
    (0x17EBAC, "43 4f",        "53 4e",        "eb +0x17ebac 43 4f"),
    (0x17EBB2, "33",           "34",           "eb +0x17ebb2 33"),
    (0x17EBB6, "36",           "38",           "eb +0x17ebb6 36"),
    (0x17EBBA, "37",           "39",           "eb +0x17ebba 37"),
    (0x17EBBE, "38 00",        "31 31",        "eb +0x17ebbe 38 00"),
    (0x17EBC7, "32",           "34",           "eb +0x17ebc7 32"),
    (0x17EBCF, "31",           "35",           "eb +0x17ebcf 31"),
    (0x1C5BF8, "00 00 00 00 00 91 00 00", "00 00 00 00 00 96 00 00", "eq +0x1c5bf8 0x9100000"),
    (0x1315B8, "c0 03 5f d6",  "f3 53 be a9",  "ed +0x1315b8 d65f03c0"),
    (0x12F0B0, "1c 00 00 14",  "88 03 00 34",  "ed +0x12f0b0 1400001c"),
]

# Ожидаемая строка имён до (от 0x17eb8e, 68 байт), из kd
EXPECT_BEFORE = bytes.fromhex(
    "32 00 4d 4d 32 00 53 48 33 00 53 4e 30 00 53 4e 31 00 53 4e 32 00 43 4f 32 00 49 50 30 00"
    "53 4e 33 00 53 4e 34 00 53 4e 38 00 53 4e 39 00 53 4e 31 31 00 00 00 00 53 4e 31 34 00 00 00 00"
    "53 4e 31 35 00 00")

def hx(b):
    return " ".join(f"{x:02x}" for x in b)

def main():
    pe = pefile.PE(SRC)
    print("== Секции ==")
    print(f"{'Name':10} {'VirtAddr':>10} {'VirtSize':>10} {'RawPtr':>10} {'RawSize':>10} {'end_raw':>10} {'end_virt':>10}")
    for s in pe.sections:
        name = s.Name.rstrip(b"\x00").decode("latin1")
        va, vs, rp, rs = s.VirtualAddress, s.Misc_VirtualSize, s.PointerToRawData, s.SizeOfRawData
        print(f"{name:10} {va:#10x} {vs:#10x} {rp:#10x} {rs:#10x} {rp+rs:#10x} {va+vs:#10x}")

    dd = pe.OPTIONAL_HEADER.DATA_DIRECTORY
    print("\n== Data directories ==")
    for i, d in enumerate(dd):
        if d.VirtualAddress or d.Size:
            nm = pefile.DIRECTORY_ENTRY.get(i, str(i))
            print(f"  [{i:2}] {nm:28} VA={d.VirtualAddress:#x} Size={d.Size:#x}")

    data = open(SRC, "rb").read()
    print(f"\nFile size: {len(data)} ({len(data):#x})")

    print("\n== Маппинг RVA патчей ==")
    for rva, new_h, old_h, cmd in PATCHES:
        sec = None
        for s in pe.sections:
            if s.VirtualAddress <= rva < s.VirtualAddress + max(s.Misc_VirtualSize, s.SizeOfRawData):
                sec = s
                break
        sname = sec.Name.rstrip(b"\x00").decode("latin1") if sec else "?"
        if sec is None:
            print(f"RVA {rva:#x}: НЕТ секции!")
            continue
        n = len(bytes.fromhex(new_h))
        in_raw = (rva - sec.VirtualAddress) + n <= sec.SizeOfRawData
        if in_raw:
            off = sec.PointerToRawData + (rva - sec.VirtualAddress)
            cur = data[off:off + n]
            old = bytes.fromhex(old_h)
            ok = "OK" if cur == old else "!!! НЕ СОВПАДАЕТ"
            print(f"{cmd:32} RVA {rva:#x} -> {sname} off {off:#x}  файл[{hx(cur)}] ожидалось[{hx(old)}] {ok}")
        else:
            print(f"{cmd:32} RVA {rva:#x} -> {sname} ВНЕ SizeOfRawData (raw_end_rva={sec.VirtualAddress+sec.SizeOfRawData:#x}, virt_end={sec.VirtualAddress+sec.Misc_VirtualSize:#x}) — в файле НЕТ")

    print("\n== Строка имён 0x17eb8e.. (68 байт) в файле ==")
    for s in pe.sections:
        if s.VirtualAddress <= 0x17EB8E < s.VirtualAddress + s.SizeOfRawData:
            off = s.PointerToRawData + (0x17EB8E - s.VirtualAddress)
            cur = data[off:off + 68]
            print(f"offset {off:#x}: {hx(cur)}")
            print(f"совпадает с kd-до: {cur == EXPECT_BEFORE}")
            break

if __name__ == "__main__":
    main()
