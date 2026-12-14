"""Read the exact boot images and compare their packed DXE firmware files."""
from hashlib import sha1, sha256
from pathlib import Path
import lzma
import struct
import uuid
import zlib


ROOT = Path(__file__).resolve().parents[3]
IMAGE = ROOT / 'data/xe/elish-gpu/next/img'
BASE = IMAGE / 'Mu-elish-dcvs1-pep12c-soid3.img'
TAG = ROOT / 'work/tasks/modules-audit-20261115/mu-v41-local/Mu-elish-v4.1-pep12c-soid3.img'
OLD = IMAGE / 'Mu-elish-v8g-zf0-resi14-mem0-ur20-lpiS3-u1.img'
ACPI = '7e374e25-8e01-4fee-87f2-390c23c606cd'
LZMA = uuid.UUID('ee4e5898-3914-4259-9d6e-dc7bd79403cf').bytes_le


def u24(data, offset):
    return int.from_bytes(data[offset:offset + 3], 'little')


def number(fmt, data, offset):
    return struct.unpack_from('<' + fmt, data, offset)[0]


def extract(path):
    image = path.read_bytes()
    size, page, version = (number('I', image, n) for n in (8, 36, 40))
    assert image[:8] == b'ANDROID!' and version == 1
    stream = zlib.decompressobj(31)
    kernel = stream.decompress(image[page:page + size])
    assert stream.eof
    guid = kernel.index(LZMA)
    section = guid - 4
    start = section + number('H', kernel, guid + 16)
    end = section + u24(kernel, section)
    assert kernel[section + 3] == 2 and 0 < section < start < end <= len(kernel)
    data = lzma.decompress(kernel[start:end], format=lzma.FORMAT_ALONE)
    volume = data.index(b'_FVH') - 40
    limit = volume + number('Q', data, volume + 32)
    offset = volume + number('H', data, volume + 48)
    assert 0 <= volume < offset < limit <= len(data)
    files = {}
    while data[offset:offset + 24] != b'\xff' * 24 and offset + 24 < limit:
        size = u24(data, offset + 20)
        assert 24 <= size and offset + size <= limit
        kind = data[offset + 18]
        if kind != 0xf0:
            guid = str(uuid.UUID(bytes_le=data[offset:offset + 16]))
            assert guid not in files
            files[guid] = data[offset + 24:offset + size]
        offset = (offset + size + 7) & ~7
    print(path.name, sha1(image).hexdigest(), sha256(image).hexdigest(), 'FFS', len(files))
    return files


def sections(body):
    offset = 0
    while len(body) - offset >= 4:
        length = u24(body, offset)
        assert 4 <= length and offset + length <= len(body)
        yield body[offset + 3], body[offset + 4:offset + length]
        offset = (offset + length + 3) & ~3


def tables(files):
    result = set()
    for kind, content in sections(files[ACPI]):
        if kind != 0x19:
            continue
        assert len(content) >= 36 and number('I', content, 4) == len(content)
        signature = content[:4].decode()
        if signature in ('DSDT', 'SSDT'):
            assert sum(content) % 256 == 0
        result.add((signature, content[16:24].decode().strip('\0 '), sha256(content).hexdigest(), sum(content) % 256))
    return result


def ui_name(body):
    for kind, content in sections(body):
        if kind == 0x15:
            return content.decode('utf-16le').strip('\0')
    return '(no UI section)'


if __name__ == '__main__':
    base, tag, old = (extract(path) for path in (BASE, TAG, OLD))
    base_tables, tag_tables = tables(base), tables(tag)
    assert len(base_tables) == 14 and base_tables == tag_tables
    print('Exact ACPI matches with v4.1:', len(base_tables))
    for entry in sorted(base_tables):
        print(*entry)
    print('ACPI differences versus lpiS3-u1:', sorted((a, b) for a, b, _, _ in base_tables - tables(old)))
    for label, other in (('v4.1', tag), ('lpiS3-u1', old)):
        print('vs', label, 'only-current', len(base.keys() - other.keys()), 'only-other', len(other.keys() - base.keys()))
        for guid in sorted(base.keys() & other.keys()):
            if base[guid] != other[guid]:
                print('FFS body differs:', guid, ui_name(base[guid]))
    for label, files in (('current', base), ('v4.1', tag), ('lpiS3-u1', old)):
        print(label, *(f'{needle.decode()}={sum(v.count(needle) for v in files.values())}'
                       for needle in (b'XBL AOP', b'Disp RDump', b'GPU PRR')))
