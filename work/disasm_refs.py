import pefile
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

path = r'C:\elish-pc\data\xe\elish-gpu\ref\qcdxkm8250.sys'
pe = pefile.PE(path)
data = open(path, 'rb').read()

md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
md.detail = True

def scan_section(sec_name, target_rvas):
    target_pages = {rva: (rva & ~0xFFF) for rva in target_rvas}
    target_offsets = {rva: (rva & 0xFFF) for rva in target_rvas}
    
    sec = next(s for s in pe.sections if s.Name.decode().strip('\x00') == sec_name)
    raw = data[sec.PointerToRawData : sec.PointerToRawData + sec.SizeOfRawData]
    base_va = pe.OPTIONAL_HEADER.ImageBase + sec.VirtualAddress
    base_rva = sec.VirtualAddress
    
    print(f"Scanning {sec_name} (RVA 0x{base_rva:x}..0x{base_rva+len(raw):x})...")
    
    # Track register values for ADRP
    # Since ARM64 is 4-byte aligned:
    for i in range(0, len(raw)-8, 4):
        code = raw[i:i+8]
        instrs = list(md.disasm(code, base_va + i))
        if len(instrs) >= 2:
            ins1, ins2 = instrs[0], instrs[1]
            if ins1.mnemonic == 'adrp' and ins2.mnemonic in ('add', 'ldr'):
                # Check target
                # ADRP computes PC-page + imm
                pc_page = (ins1.address) & ~0xFFF
                # Let's check operands
                # In capstone, ins1.operands[1].imm gives the page
                imm_page = ins1.operands[1].imm
                for rva, t_page in target_pages.items():
                    target_va_page = (pe.OPTIONAL_HEADER.ImageBase + t_page)
                    if imm_page == target_va_page:
                        # Check second instruction offset
                        if ins2.operands[-1].type == 2: # immediate
                            offset = ins2.operands[-1].imm
                            if offset == target_offsets[rva]:
                                print(f"MATCH for RVA 0x{rva:x} at VA 0x{ins1.address:x} (offset 0x{sec.PointerToRawData + i:x}):")
                                # Disassemble context
                                ctx_code = raw[max(0, i-16) : min(len(raw), i+64)]
                                ctx_base = base_va + max(0, i-16)
                                for c_ins in md.disasm(ctx_code, ctx_base):
                                    prefix = "-> " if c_ins.address in (ins1.address, ins2.address) else "   "
                                    print(f"{prefix}0x{c_ins.address:x}: {c_ins.mnemonic} {c_ins.op_str}")
                                print("-" * 50)

# DisableDCVS RVA = 0x147980
# MinClampPstate RVA = 0x342878
scan_section('.text', [0x147980, 0x342878])
scan_section('PAGE', [0x147980, 0x342878])
