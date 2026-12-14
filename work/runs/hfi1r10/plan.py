"""Build r10 KD commands locally from the exact signed image and a fresh module base."""
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import re
import sys
import pefile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
IMAGE = HERE/'candidate/qcdxkm8250.signed.sys'
DIGEST = '60d7ee50c77f04f62442b1812b16066ba5c941b613772fd17f89f8b84c8159d1'
RETRY_RVA = 0xf40ac
RETRY_BYTES = bytes.fromhex('0a18003400040051e01b00b9')
GATE = 0xf40fc
sys.path.insert(0, str(ROOT/'work/tasks/gmu-fwt1-20261117/hfi1r6'))
from logger import rows


def image():
    data = IMAGE.read_bytes()
    if sha256(data).hexdigest() != DIGEST:
        raise ValueError('signed r10 image mismatch')
    pe = pefile.PE(data=data, fast_load=True)
    cert = pe.OPTIONAL_HEADER.DATA_DIRECTORY[4]
    if not cert.VirtualAddress or cert.Size < 8 or cert.VirtualAddress+cert.Size != len(data) or not pe.verify_checksum():
        raise ValueError('invalid signed r10 PE')
    if pe.get_data(RETRY_RVA, len(RETRY_BYTES)) != RETRY_BYTES:
        raise ValueError('r10 retry guard mismatch')
    if pe.get_data(GATE, 4).hex() != '930600d0':
        raise ValueError('dual launch gate mismatch')
    return pe


def module_base(pc_text, module_text, pe):
    pc = re.search(r'\bpc=([\da-fA-F`]+)\b', pc_text)
    module = re.search(r'(?mi)^([\da-f`]+)\s+([\da-f`]+)\s+qcdxkm8250\s', module_text)
    checksum = re.search(r'(?i)CheckSum:\s+([a-f\d]+)', module_text)
    def address(value):
        return int(value.replace('`',''), 16)
    if not pc or not module or not checksum:
        raise ValueError('missing entry or module evidence')
    base = address(module[1])
    if (base < 0xffff800000000000 or base % 4096 or
        address(pc[1]) != base + pe.OPTIONAL_HEADER.AddressOfEntryPoint or
        address(module[2])-base != pe.OPTIONAL_HEADER.SizeOfImage or
        address(checksum[1]) != pe.OPTIONAL_HEADER.CheckSum):
        raise ValueError('expected first stop at the signed module entry')
    return base


@dataclass(frozen=True)
class Point:
    number: int
    address: int
    body: str

    def install(self):
        return f'bp{self.number} 0x{self.address:x} "' + self.body.replace('"', r'\"') + '"'

    def matches(self, listing):
        item = rows(listing).get(self.number)
        if not item or item[0] != 'e':
            return False
        location, sep, body = item[1].partition('"')
        return (sep and location.replace('`','').lower().split()[0] == f'{self.address:016x}'
                and body.endswith('"') and body[:-1].replace(r'\"','"') == self.body)


def make_points(base, owner):
    import launch
    import delivery
    if not re.fullmatch('[a-f0-9]{32}', owner):
        raise ValueError('invalid run identifier')
    pe = image()
    launch.verify(pe)
    delivery.verify(pe)
    gate = Point(0, base+GATE, f'.echo R10-GATE-{owner}')
    points = []
    used = {GATE}
    for group in (launch, delivery):
        for name, rva, fmt, args in group.SPECS:
            if rva in used:
                raise ValueError(f'duplicate breakpoint RVA {rva:x}')
            used.add(rva)
            common = 'thread=%p cpu=%p sp=%p'
            body = f'.printf "R10-{name} {fmt} {common} owner={owner}", {args}, @$thread, @$prcb, @sp; .echo'
            if name in getattr(group, 'EXTRA', {}):
                body += '; ' + group.EXTRA[name](owner)
            condition = getattr(group, 'FILTERS', {}).get(name)
            if condition:
                body = f'.if ({condition}) {{ {body} }}'
            body = f'.catch {{ {body} }}; gc'
            section = pe.get_section_by_rva(rva)
            if rva % 4 or not section or not section.Characteristics & 0x20000000:
                raise ValueError(f'invalid code address {rva:x}')
            points.append(Point(len(points)+1, base+rva, body))
    if len(points) >= 32:
        raise ValueError('KD software breakpoint limit')
    return gate, points
