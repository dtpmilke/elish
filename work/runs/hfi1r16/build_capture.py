"""Build a pinned r16 observation-only miniport from the r15 unsigned candidate."""
from pathlib import Path
import argparse
import hashlib
import json
import struct
import subprocess
import tempfile

import pefile
from capture import CODE, RING, HEADER, ROW, STAGES, RING_SIZE, MAGIC

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent / "hfi1r10/candidate/qcdxkm8250.unsigned.sys"
SOURCE_HASH = "daf91b3de4ab23cc94dc1528644a8819e881b564f9ad19ce5176330bb718acbd"
# The exact displaced instructions are re-executed at the end of each probe.
# In returned, x19 still holds the callback target before mov w19,#1.
SITES = {
    "dispatch": (0x14244, "e00319aa", "cbnz w22, RET", [
        "str x20,[x17,#32]", "str x25,[x17,#40]", "str x1,[x17,#48]",
        "str x22,[x17,#56]", "str x19,[x17,#64]", "ldr x4,[x20,#8]", "str x4,[x17,#72]",
        "stp x20,x25,[x16,#0x40]", "str x4,[x16,#0x50]"]),
    "raw": (0x1b12c, "e85200b9", "cbz w8, RET", [
        "stp x20,x23,[x17,#32]", "uxtw x4,w8", "uxtw x5,w1", "stp x4,x5,[x17,#48]"]),
    "completed": (0x1b160, "48010032", "", [
        "stp x20,x23,[x17,#32]", "uxtw x4,w9", "stp x8,x4,[x17,#48]"]),
    "preempt": (0x1b1f8, "ea1200b9", "", [
        "stp x20,x23,[x17,#32]", "uxtw x4,w10", "stp x9,x4,[x17,#48]",
        "ldr w4,[x23,#0xc]", "str x4,[x17,#64]"]),
    "build": (0x15f14, "ea0303aa", "", [
        "stp x0,x3,[x17,#32]", "add x4,sp,#48", "uxtw x5,w2",
        "stp x4,x5,[x17,#48]", "ldr w4,[x3]", "str x4,[x17,#64]"]),
    "notify": (0x16030, "e1030091", "", [
        "stp x20,x0,[x17,#32]", "add x7,sp,#48", "stp x19,x7,[x17,#48]",
        "ldr w4,[x7]", "ldr w5,[x7,#8]", "stp x4,x5,[x17,#64]",
        "ldp w4,w5,[x7,#0xc]", "stp x4,x5,[x17,#80]"]),
    "returned": (0x16038, "33008052", "", [
        "ldr x4,[x20,#8]", "stp x20,x4,[x17,#32]", "add x4,sp,#48",
        "stp x19,x4,[x17,#48]"]),
}
# All three original routines have an established x29 frame with set_fp as
# their first unwind opcode. The fragment uses the same phantom parent prolog.
UNWINDS = {
    "dispatch": (0x198ca0, "e1d20ac988c906c884c8028be4", "7833130098ffffff"),
    "raw": (0x1993d8, "e183c9c6c904c88228e4", ""),
    "build": (0x198e88, "e1c80283e4", "78331300d8ffffff"),
}


def align(value, alignment):
    return (value+alignment-1)//alignment*alignment


def assembly():
    lines = [".text", ".p2align 2", ".Lcode:"]
    data_offset = HEADER
    for index,(name,(site,old,guard,payload)) in enumerate(SITES.items()):
        capacity, _ = STAGES[name]
        ret = ".Lret_" + name
        redo = ".Lhead_" + name
        clear = ".Lclear_" + name
        restore = ".Lrestore_" + name
        post = []
        if name == "returned":
            post = ["ldr w4,[sp,#48]","sub w4,w4,#2",f"cbnz w4,{restore}",
                    "ldr w4,[sp,#64]",f"cbz w4,.Lpost_marker"]
        lines += [f".org {512*index}", guard.replace("RET",ret),
                  "sub sp,sp,#48","stp x4,x5,[sp]","stp x6,x7,[sp,#16]","stp x16,x17,[sp,#32]",
                  "adr x16,.Lring",f"add x5,x16,#{0x100+index*8}",redo+":",
                  "ldaxr x6,[x5]","add x6,x6,#1","stlxr w7,x6,[x5]",f"cbnz w7,{redo}",
                  f"add x17,x16,#{data_offset//4096},lsl #12",f"and x5,x6,#{capacity-1}",
                  "add x17,x17,x5,lsl #7",
                  # Claim without waiting for an interrupted writer to the same slot.
                  "ldaxr x4,[x17]",f"tbnz x4,#63,{clear}","sub x5,x6,x4",f"tbnz x5,#63,{clear}",
                  "orr x5,x6,#0x8000000000000000","stxr w7,x5,[x17]",f"cbnz w7,{restore}",
                  "mrs x4,cntvct_el0","mrs x5,mpidr_el1","stp x4,x5,[x17,#8]",
                  "mrs x4,cntfrq_el0","str x4,[x17,#24]",*payload,
                  "stlr x6,[x17]",*post,f"b {restore}",clear+":","clrex",restore+":",
                  "ldp x16,x17,[sp,#32]","ldp x6,x7,[sp,#16]","ldp x4,x5,[sp]","add sp,sp,#48",
                  ret+":",f".inst 0x{int.from_bytes(bytes.fromhex(old),'little'):08x}",
                  f"b .Lcode + ({site + 4 - CODE})"]
        if name == "returned":
            lines.extend([f".org {512*index+0x1c0}",".Lpost_marker:","nop",f"b {restore}"])
        data_offset += capacity*ROW
    return "\n".join(lines + [".org 4096",".Lring:",""])


def make_text():
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        (d/"ring.S").write_text(assembly(), encoding="ascii")
        subprocess.run(["clang","--target=aarch64-none-elf","-c",str(d/"ring.S"),"-o",str(d/"ring.o")],check=True)
        reloc = subprocess.check_output(["llvm-readobj","--relocations",str(d/"ring.o")],text=True)
        if "R_AARCH64" in reloc: raise ValueError("Unresolved ring relocation")
        subprocess.run(["llvm-objcopy","-O","binary","--only-section=.text",str(d/"ring.o"),str(d/"code")],check=True)
        return bytearray((d/"code").read_bytes())


def build(out):
    source = SOURCE.read_bytes()
    if hashlib.sha256(source).hexdigest()!=SOURCE_HASH: raise ValueError("Wrong r15 source image")
    pe = pefile.PE(data=source,fast_load=True)
    if pe.OPTIONAL_HEADER.SizeOfImage!=CODE or pe.FILE_HEADER.Machine!=0xaa64 or not pe.verify_checksum():
        raise ValueError("Unexpected ARM64 image layout")
    image = bytearray(source)
    text = make_text()
    if len(text)!=4096 or RING != CODE+4096: raise ValueError("Diagnostic section size changed")
    sections_end = pe.sections[-1].get_file_offset()+40
    if sections_end+80>pe.OPTIONAL_HEADER.SizeOfHeaders or any(source[sections_end:sections_end+80]):
        raise ValueError("Insufficient section headers")
    ex=pe.OPTIONAL_HEADER.DATA_DIRECTORY[3]
    pdata=pe.get_offset_from_rva(ex.VirtualAddress+ex.Size-1)+1
    slots=len(SITES)*8
    if any(image[pdata:pdata+slots]) or ex.Size+slots>pe.sections[4].SizeOfRawData:
        raise ValueError("Insufficient runtime function table space")
    # Code and data get separate sections. The ring has one initialized 4 KiB
    # header; the loader zero-fills the remainder in resident writable memory.
    header=bytearray(HEADER)
    struct.pack_into("<8s4I",header,0,MAGIC,2,ROW,RING_SIZE,len(STAGES))
    xoff=512*len(SITES)
    hooks={}
    for index,(name,(site,old,_,_)) in enumerate(SITES.items()):
        original=pe.get_offset_from_rva(site)
        if image[original:original+4]!=bytes.fromhex(old):raise ValueError(name+" original bytes changed")
        stub=CODE+512*index
        struct.pack_into("<I",image,original,0x14000000 | (((stub-site)//4)&0x03ffffff))
        ugroup="dispatch" if name=="dispatch" else "raw" if name in ("raw","completed","preempt") else "build"
        parent,prolog,handler=UNWINDS[ugroup]
        parent_bytes=pe.get_data(parent,40)
        if bytes.fromhex(prolog) not in parent_bytes or (handler and bytes.fromhex(handler) not in parent_bytes):
            raise ValueError("Parent unwind data changed")
        sequence=bytes.fromhex("e5"+prolog)
        length=align(len(sequence),4)
        uw=struct.pack("<I",128|(bool(handler)<<20)|(1<<21)|((length//4)<<27))
        uw+=sequence.ljust(length,b"\xe3")+bytes.fromhex(handler)
        text[xoff:xoff+len(uw)]=uw
        struct.pack_into("<II",image,pdata+8*index,stub,CODE+xoff)
        hooks[name]=dict(source_rva=site,source_bytes=old,stub_rva=stub,unwind_rva=CODE+xoff)
        xoff+=len(uw)
    if xoff>4096:raise ValueError("Unwind data overflow")
    struct.pack_into("<I",image,ex.get_field_absolute_offset("Size"),ex.Size+slots)
    ps=pe.sections[4]
    if ps.Name.rstrip(b'\0')!=b'.pdata': raise ValueError("Unexpected unwind table")
    struct.pack_into("<I",image,ps.get_file_offset()+8,ex.Size+slots)
    def add_section(offset,name,rva,virtual_size,data,flags):
        struct.pack_into("<8sIIIIIIHHI",image,offset,name,virtual_size,rva,len(data),len(image),0,0,0,0,flags)
        image.extend(data)
    add_section(sections_end,b'.r16text',CODE,4096,text,0x68000020)
    add_section(sections_end+40,b'.r16log',RING,RING_SIZE,header,0xc8000040)
    struct.pack_into("<H",image,pe.FILE_HEADER.get_field_absolute_offset("NumberOfSections"),len(pe.sections)+2)
    opt=pe.OPTIONAL_HEADER
    for key,value in (("SizeOfImage",RING+RING_SIZE),("SizeOfCode",opt.SizeOfCode+len(text)),
                      ("SizeOfInitializedData",opt.SizeOfInitializedData+HEADER)):
        struct.pack_into("<I",image,opt.get_field_absolute_offset(key),value)
    check=pefile.PE(data=image,fast_load=True)
    struct.pack_into("<I",image,opt.get_field_absolute_offset("CheckSum"),check.generate_checksum())
    if not pefile.PE(data=image,fast_load=True).verify_checksum():raise ValueError("PE checksum mismatch")
    out.mkdir(exist_ok=True,parents=True)
    (out/"qcdxkm8250.unsigned.sys").write_bytes(image)
    manifest=dict(source_sha256=SOURCE_HASH,image_sha256=hashlib.sha256(image).hexdigest(),ring_rva=RING,
                  ring_size=RING_SIZE,code_rva=CODE,post_preempt_rva=CODE+512*6+0x1c0,header_magic=MAGIC.decode(),hooks=hooks)
    (out/"manifest.json").write_text(json.dumps(manifest,indent=2)+"\n",encoding="utf-8")
    return manifest


if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out",type=Path,default=HERE/"candidate")
    print(json.dumps(build(ap.parse_args().out),indent=2))
