"""Offline command builder for an exclusive, acknowledged, stopped KD session.

Callers must serialize the bl read and mutation against every other KD sender,
keep the target stopped between them, and verify bl again after each mutation.
Use plain bl output only. No API here contacts a debugger or resumes a target.
"""
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import re
import struct

IMAGE = Path(__file__).resolve().parents[3] / 'dev/signed/qcdxkm8250-s4a-p1x.sys'
IMAGE_SHA256 = '00c52ca3325deba86d59d3c76eb35e342872a5ccae65a4576801c991c670e507'
CALL_RVA = 0x2bec58
LOGGER_RVA = 0x10920
LOGGER_RET_RVA = 0x10958
RETURN_RVA = CALL_RVA + 4
BP_ID = 18
PROMPT = re.compile(r'^(?:[0-9]+: kd>\s*)+')
ROW = re.compile(r'(\d+)\s+([ed])\s+(?:(?:Enable|Disable)\s+Clear\s+)?(.+)')
ADDRESS = r'[a-fA-F0-9]{8}`?[a-fA-F0-9]{8}'


def verify_image(image):
    data = Path(image).read_bytes()
    if sha256(data).hexdigest() != IMAGE_SHA256:
        raise ValueError('signed P1X image hash mismatch')
    pe = struct.unpack_from('<I', data, 0x3c)[0]
    sections = struct.unpack_from('<H', data, pe + 6)[0]
    optional = struct.unpack_from('<H', data, pe + 20)[0]
    call_ok = text_ok = False
    for index in range(sections):
        offset = pe + 24 + optional + index * 40
        name = data[offset:offset + 8].rstrip(b'\0')
        _, rva, size, raw = struct.unpack_from('<4I', data, offset + 8)
        if name == b'PAGE' and rva <= CALL_RVA - 4 and RETURN_RVA + 4 <= rva + size:
            words = struct.unpack_from('<3I', data, raw + CALL_RVA - 4 - rva)
            # MOV W0,#0x497; BL 0x10920; ADRP X8 at the return site.
            imm26 = words[1] & 0x03ffffff
            delta = (imm26 ^ 0x02000000) - 0x02000000
            if (words[0] == 0x528092e0 and words[1] >> 26 == 0x25
                    and CALL_RVA + 4 * delta == LOGGER_RVA and words[2] == 0x90fff468):
                call_ok = True
        if name == b'.text' and rva <= LOGGER_RVA and LOGGER_RET_RVA + 4 <= rva + size:
            flags = struct.unpack_from('<I', data, offset + 36)[0]
            epilogue = struct.unpack_from('<II', data, raw + LOGGER_RET_RVA - 4 - rva)
            # LDP FP,LR,[SP],#16 followed by RET LR.
            text_ok = flags & 0x28000000 == 0x28000000 and epilogue == (0xa8c17bfd, 0xd65f03c0)
    if not (call_ok and text_ok):
        raise ValueError('unexpected logger call or section')


def rows(output):
    result = {}
    for line in output.splitlines():
        line = PROMPT.sub('', line.strip()).strip()
        if not line:
            continue
        match = ROW.fullmatch(line)
        if not match:
            raise ValueError('unrecognized bl output')
        bp_id = int(match[1])
        if bp_id in result:
            raise ValueError('duplicate breakpoint ID')
        result[bp_id] = (match[2], match[3])
    return result


@dataclass(frozen=True)
class LoggerPlan:
    base: int
    owner: str

    @property
    def address(self):
        return self.base + LOGGER_RVA

    @property
    def return_address(self):
        return self.base + RETURN_RVA

    @property
    def marker(self):
        return f'[HFI-LOGGER-STOP:{self.owner}]'

    @property
    def body(self):
        return (f'.if (@w0 == 0x497) {{ .if (@lr == 0x{self.return_address:x}) '
                f'{{ .echo {self.marker}; r pc; r lr; r w0 }} .else {{ gc }} }} .else {{ gc }}')

    def install(self, bl_output):
        entries = rows(bl_output)
        if BP_ID in entries:
            raise ValueError('ID18 occupied')
        for _, row in entries.values():
            location = row.split('"', 1)[0].lower().replace('`', '')
            if f'{self.address:016x}' in location or re.search(r'qcdxkm8250\+0x0*10920\b', location):
                raise ValueError('existing breakpoint at logger')
        return f'bp{BP_ID} 0x{self.address:x} "{self.body}"'

    def check(self, bl_output):
        """True for the exact enabled software breakpoint; refuse foreign ID18."""
        entry = rows(bl_output).get(BP_ID)
        if entry is None:
            return False
        state, row = entry
        pattern = rf'({ADDRESS})\s+0001\s+\(0001\)\s+(?:qcdxkm8250\+0x0*10920\s+)?"(.*)"'
        m = re.fullmatch(pattern, row)
        if (not m or int(m[1].replace('`', ''), 16) != self.address or m[2] != self.body
                or state != 'e'):
            raise ValueError('ID18 does not match owned enabled software breakpoint')
        return True

    def clear(self, bl_output):
        return f'bc {BP_ID}' if self.check(bl_output) else None


def make_logger(base, owner, image=IMAGE):
    if type(base) is not int or not 0xffff000000000000 <= base <= 0xffffffffffffffff - 0x35b000 or base % 0x1000:
        raise ValueError('expected aligned live kernel module base')
    if not isinstance(owner, str) or not re.fullmatch('[0-9a-f]{32}', owner):
        raise ValueError('expected lowercase hex owner nonce')
    verify_image(image)
    return LoggerPlan(base, owner)


