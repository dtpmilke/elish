"""Read-only check of the E190 Android boot image, FV and captured AML."""
import hashlib
import lzma
import re
import struct
import uuid
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
IMAGE = ROOT / "data/xe/elish-gpu/next/img/Mu-elish-dcvs1-pep12c-soid3.img"
CAPTURE = ROOT / "work/tasks/clean-install-20261206/gpu-ssh"
SHA256 = "e190c0b04d2e3bb0c018101f1501b7ba5d63126ae0e14aa3cf391ae6fab77fdf"
LZMA_GUID = uuid.UUID("ee4e5898-3914-4259-9d6e-dc7bd79403cf").bytes_le


def images():
    raw = IMAGE.read_bytes()
    assert raw[:8] == b"ANDROID!" and hashlib.sha256(raw).hexdigest() == SHA256
    kernel_length, page_size = (struct.unpack_from("<I", raw, offset)[0] for offset in (8, 36))
    fd = zlib.decompress(raw[page_size:page_size + kernel_length], 31)
    assert fd.count(LZMA_GUID) == 1
    guid_at = fd.index(LZMA_GUID)
    payload_offset, = struct.unpack_from("<H", fd, guid_at + 16)
    section = guid_at - 4
    size = int.from_bytes(fd[section:section + 3], "little")
    assert fd[section+3] == 2
    fv = lzma.decompress(fd[section + payload_offset:section + size], format=lzma.FORMAT_ALONE)
    return fd, fv


def maps(blob):
    for hit in re.finditer(b"HYP" + bytes(29), blob):
        entries = []
        at = hit.start()
        while at + 72 <= len(blob):
            name, base, length = struct.unpack_from("<32sQQ", blob, at)
            if not re.fullmatch(rb"[A-Za-z0-9_ ]+\x00+", name):
                break
            entries.append((name.rstrip(b"\0").decode(), base, length))
            at += 72
        if entries and entries[-1][0] == "APSS_HM":
            yield hit.start(), entries


def sections(blob):
    """FFS files and immediate sections in this image's two FV volumes."""
    base = blob.index(b"_FVH") - 40
    fv_length, = struct.unpack_from("<Q", blob, base+32)
    header_length, = struct.unpack_from("<H", blob, base+48)
    pos = base + ((header_length+7) & ~7)
    end = base + fv_length
    while pos+24 <= end:
        if blob[pos:pos+24] == b"\xff"*24:
            break
        guid = uuid.UUID(bytes_le=blob[pos:pos+16])
        kind = blob[pos+18]
        size = int.from_bytes(blob[pos+20:pos+23], "little")
        assert 24 <= size < 0xffffff and pos+size <= end
        name, parts = str(guid), []
        if kind not in (1, 0xf0):
            offset = pos+24
            while offset+4 <= pos+size:
                length = int.from_bytes(blob[offset:offset+3], "little")
                tag = blob[offset+3]
                assert 4 <= length < 0xffffff and offset+length <= pos+size
                start, stop = offset+4, offset+length
                if tag == 0x15:
                    name = blob[start:stop].decode("utf-16le").rstrip("\0")
                parts.append((tag, start, stop))
                offset += (length+3) & ~3
        yield name, kind, pos, pos+size, parts
        pos += (size+7) & ~7


def main():
    fd, fv = images()
    known_map = None
    for volume, data, expected_copies in (("FD", fd, 1), ("inner FV", fv, 2)):
        entries = list(maps(data))
        assert len(entries) == expected_copies
        files = list(sections(data))
        for start, records in entries:
            name, *_ = next(item for item in files if item[2] <= start < item[3])
            if known_map is None:
                known_map = records
            assert known_map == records and len(records) == 35
            print(f"{volume}: {name}, map at {start:#x}, {len(records)} descriptors")
        print("FFS files", len(files), "executable sections",
              sum(tag in (0x10,0x12) for _,_,_,_,parts in files for tag,_,_ in parts))
    for name, address, length in known_map:
        if name in ("GPU_CC", "GPU_GMU_CX_BLK", "PIL Reserved"):
            print(f"{name}: base={address:#010x} size={length:#x}")
    for address in (0x03d00000, 0x03d6a000, 0x03d7d000, 0x03d7e574, 0x03d90000, 0x03d9106c, 0x03da0000):
        matches = [n for n, start, length in known_map if start <= address < start+length]
        print(f"{address:#010x}: overlaps={matches}")
        assert not matches
    for file in ("live-dsdt.aml", "live-SSD3.aml"):
        capture = (CAPTURE / file).read_bytes()
        header = capture[:8]
        assert fv.count(header) == 1
        start = fv.index(header)
        image = fv[start:start+len(capture)]
        changes = [i for i,(a,b) in enumerate(zip(image, capture)) if a != b]
        assert changes == ([9,66,67,134] if file=="live-dsdt.aml" else [])
        assert sum(image)%256 == 0 and sum(capture)%256 == 0
        print(f"{file}: FV offset {start:#x}, captured SHA256 {hashlib.sha256(capture).hexdigest()}, changed offsets {changes}")


if __name__ == "__main__":
    main()
