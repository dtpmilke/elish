import struct
import sys

def parse_bootstat(path):
    with open(path, 'rb') as f:
        data = f.read()
    print(f"BOOTSTAT size: {len(data)} bytes")
    # Printable strings or headers
    print("Header bytes (first 64):", data[:64].hex())
    # Search for any text or known fields
    # Typically 0x00: Version (DWORD), 0x04: Size (DWORD)
    if len(data) >= 8:
        ver, sz = struct.unpack_from('<II', data, 0)
        print(f"Version: {hex(ver)}, Size: {sz}")
    # Print any ASCII/UTF16 strings in the file
    strings = []
    curr = b""
    for b in data:
        if 32 <= b <= 126:
            curr += bytes([b])
        else:
            if len(curr) >= 4:
                strings.append(curr.decode('ascii'))
            curr = b""
    print("Strings found:", strings[:20])

def search_bcd_strings(path):
    with open(path, 'rb') as f:
        data = f.read()
    print(f"\nBCD size: {len(data)} bytes")
    # Search for paths like .efi, drivers, winload, testsigning, etc.
    words = [b"winload", b"bootmgr", b"testsigning", b"nointegritychecks", b"debug", b"safeboot", b"bootdebug", b"flightingsigning", b"recoveryenabled", b"sos"]
    for w in words:
        pos = 0
        count = 0
        while True:
            idx = data.lower().find(w, pos)
            if idx == -1:
                break
            count += 1
            pos = idx + len(w)
        if count > 0:
            print(f"Found keyword '{w.decode()}' {count} times")

print("--- BOOTSTAT.DAT ---")
parse_bootstat(r"C:\elish-pc\work\BOOTSTAT.DAT")

print("--- BCD PULLED ---")
search_bcd_strings(r"C:\elish-pc\work\BCD_pulled")

print("--- BCD PRE-BOOTSEQ ---")
search_bcd_strings(r"C:\elish-pc\work\BCD_pre_bootseq")
