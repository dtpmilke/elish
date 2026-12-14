"""Disassemble selected SEC ranges of hash-checked E190, with image-relative RVAs."""
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"a650-v07"/"uefi-power"))
from code_refs import DECODER, images, mapped_sections, sections

fd, _ = images()
blob = next(fd[a:b] for _,_,_,_,parts in sections(fd) for tag,a,b in parts if tag==18)
segments = mapped_sections(blob)
code_rva, code, _ = next(s for s in segments if s[2]&0x20000000)


def show(start,stop):
    for address,size,mnemonic,operands in DECODER.disasm_lite(
            code[start-code_rva:stop-code_rva],start):
        print(f"{address:04x} {mnemonic:6} {operands}")


if __name__=="__main__":
    offsets = [int(n,16) for n in sys.argv[1:]]
    for start,stop in zip(offsets[::2],offsets[1::2]):
        show(start,stop)
