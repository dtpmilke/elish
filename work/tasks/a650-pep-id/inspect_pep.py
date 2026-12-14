"""Read-only ARM64 interface identity checks for the saved elish driver set."""
from pathlib import Path
from hashlib import sha256
from uuid import UUID
import re, struct
import pefile
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN

tasks = Path(__file__).resolve().parents[1]
backup = tasks/"clean-install-20261206/driver-backup"
live = (tasks/"a650-v06/live.log").read_text(encoding="utf-8-sig")
files = {
    "qcpep":tasks/"gpu-wddm-from-scratch-20261206/render-only-arm64/qcpep-icb-ab/backup/qcpep8250.sys",
    "qcsmmu":next(backup.glob("qcsmmu*/qcsmmu8250.sys")),
    "QCDX":next(backup.glob("qcdx*/qcdxkm8250.sys")),
}
ids = ["55beca03-ba2c-4fbc-9efc-ee8eca56f0c7","99f8bbdb-5b65-444b-adbe-5b87efedd76c"]
cs = Cs(CS_ARCH_ARM64,CS_MODE_LITTLE_ENDIAN)

def load(name):
    raw = files[name].read_bytes()
    digest = sha256(raw).hexdigest().upper()
    if not re.search(rf"SERVICE {name} .*sha256={digest}",live,re.I):
        raise ValueError(name)
    pe = pefile.PE(data=raw, fast_load=True)
    if pe.FILE_HEADER.Machine != 0xaa64:
        raise ValueError("not ARM64")
    return pe, pe.get_memory_mapped_image(),digest

def pages(buf,pc):
    w, = struct.unpack_from("<I",buf,pc)
    if w & 0x9f000000 != 0x90000000:
        return None
    delta = ((w >> 29) & 3) | ((w >> 3) & 0x1ffffc)
    return (pc & ~4095) + (((delta ^ 0x100000) - 0x100000)<<12), w & 31

def refs(pe,buf,targets):
    wanted = {v & ~4095 for v in targets}
    for sec in pe.sections:
        if not sec.Characteristics & 0x20000000:
            continue
        start = sec.VirtualAddress
        end = start + sec.Misc_VirtualSize
        for pc in range(start,end-3,4):
            p = pages(buf,pc)
            if not p or p[0] not in wanted:
                continue
            for at in range(pc+4,min(pc+64,end-3),4):
                w, = struct.unpack_from("<I",buf,at)
                if w & 0xffc00000 == 0x91000000 and (w>>5)&31 == p[1]:
                    address = p[0]+((w>>10)&4095)
                    if address in targets:
                        yield pc,at,address
                    break

if __name__ == "__main__":
    for name in files:
        pe,buf,digest = load(name)
        print(name,digest)
        for uid in ids:
            data = UUID(uid).bytes_le
            at = buf.index(data)
            ptr = struct.pack("<Q",pe.OPTIONAL_HEADER.ImageBase+at)
            indirect = [m.start() for m in re.finditer(re.escape(ptr),buf)]
            print(uid[:8],hex(at),"copies",buf.count(data),"ptr",list(map(hex,indirect[:8])))
            for pc,x,t in refs(pe,buf,[at]+indirect):
                print(" ",hex(pc),hex(x),hex(t))
