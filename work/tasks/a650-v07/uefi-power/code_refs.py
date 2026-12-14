"""Check ARM64 immediate and literal loads for these MMIO windows, then nearby uses."""
import collections
import re
import struct
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN
from check import images, sections

WINDOWS = ((0x02c7d000,0x2000), (0x02c90000,0xa000), (0x03d7d000,0x2000), (0x03d90000,0x9000))
HIGHS = {base >> 16 for base, length in WINDOWS}
DECODER = Cs(CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN)


def mapped_sections(image):
    if image[:2] == b"VZ":
        count = image[4]
        adjustment = struct.unpack_from("<H",image,6)[0] - 40
        table = 40
    else:
        pe, = struct.unpack_from("<I",image,60)
        assert image[pe:pe+4] == b"PE\0\0"
        assert struct.unpack_from("<H",image,pe+4)[0] == 0xaa64
        count, = struct.unpack_from("<H",image,pe+6)
        opt, = struct.unpack_from("<H",image,pe+20)
        table, adjustment = pe+24+opt, 0
    entries = []
    for i in range(count):
        p = table+40*i
        virtual_sz, rva, size, offset = struct.unpack_from("<IIII",image,p+8)
        flags, = struct.unpack_from("<I",image,p+36)
        size = min(virtual_sz, size)
        entries.append((rva, image[offset-adjustment:offset-adjustment+size], flags))
    return entries


def wide(word):
    # MOVN/MOVZ/MOVK (32/64-bit), in the ARM64 move-wide immediate class.
    return ((word>>29)&3, (word>>21&3)*16, word>>5&0xffff, word&31) if word&0x1f800000 == 0x12800000 else None


def in_range(value):
    return any(base <= value < base+size for base,size in WINDOWS)


def scan(image, name):
    segments = mapped_sections(image)
    found = []
    for rva, code, flags in segments:
        if not flags & 0x20000000:
            continue
        for i in range(0,len(code)-3,4):
            word, = struct.unpack_from("<I",code,i)
            op = wide(word)
            if op and op[1] == 16 and op[2] in HIGHS and op[0] in (2,3):
                # Recover an adjacent MOVZ+MOVK or MOVK+MOVZ with distinct lanes.
                kind, shift, high, reg = op
                value = high << shift if kind == 2 else None
                idx = i-4 if kind == 3 else i+4
                use_i = i
                if 0 <= idx <= len(code)-4:
                    pair = wide(struct.unpack_from("<I",code,idx)[0])
                    if pair and pair[3] == reg and pair[1] == 0 and pair[0] == (2 if kind==3 else 3):
                        value = (high << shift) | pair[2]
                        use_i = max(i,idx)
            elif word&0xbf000000 == 0x18000000:  # LDR Wt/Xt, literal
                reg, width = word&31, 8 if word&(1<<30) else 4
                delta = ((word>>5)&0x7ffff)
                addr = rva+i+((delta ^ 0x40000)-0x40000)*4
                value = next((int.from_bytes(seg[addr-base:addr-base+width],"little") for base,seg,_ in segments
                              if base <= addr <= base+len(seg)-width), None)
                use_i = i
            else:
                continue
            if value is None or not in_range(value):
                continue
            tail = []
            for _,_,mnemonic,args in DECODER.disasm_lite(code[use_i+4:use_i+52],rva+use_i+4):
                tail.append(mnemonic+" "+args)
                if (mnemonic in ("ret","b","bl","br","blr") or mnemonic.startswith(("b.","cb","tb")) or
                    (mnemonic.startswith(("str","ldr","ldp","stp")) and re.search(fr"\[x{reg}(?:,|\])",args))):
                    break
            found.append((name,rva+i,value,reg," | ".join(tail)))
    return found


if __name__ == "__main__":
    total, found = 0,[]
    for blob in images():
        for name,_,_,_,parts in sections(blob):
            for tag,start,stop in parts:
                if tag in (0x10,0x12):
                    image = blob[start:stop]
                    found.extend(scan(image,name))
                    if name == "ClockDxe":
                        rva, code, _ = next(entry for entry in mapped_sections(image)
                                            if entry[0] <= 0xabd4 < entry[0]+len(entry[1]))
                        at = 0xabd4-rva
                        _,_,call,target = next(DECODER.disasm_lite(code[at:at+4],0xabd4))
                        assert (call,target) == ("bl","#0xbf08")
                        print("ClockDxe direct call: +0xabd4 -> +0xbf08")
                    if name == "LimitsDxe":
                        rva, code, _ = next(entry for entry in mapped_sections(image)
                                            if entry[0] <= 0x5654 < entry[0]+len(entry[1]))
                        decoded = {addr:(op,args) for addr,_,op,args in DECODER.disasm_lite(
                            code[0x5654-rva:0x5688-rva],0x5654)}
                        assert decoded[0x5654] == ("mov","w20, #0xe574")
                        assert decoded[0x5658] == ("movk","w20, #0x3d7, lsl #16")
                        assert decoded[0x5670] == ("ldr","w9, [x20]")
                        assert decoded[0x5678] == ("str","w9, [x20]")
                        print("LimitsDxe: R/W 0x03d7e574 at +0x5670/+0x5678")
                    total += 1
    assert total == 96
    assert any(n=="ClockDxe" and v==0x03d91024 for n,_,v,_,_ in found)
    assert not any(v < 0x03d00000 for _,_,v,_,_ in found)
    print("PE/TE modules scanned:",total)
    print("Direct immediate/literal candidate counts by image and constant:",
          dict(collections.Counter((n,hex(v)) for n,_,v,_,_ in found)))
    for name,rva,value,reg,tail in found[:35]:
        print(f"{name}+{rva:#x} x{reg}={value:#x}; {tail}")
