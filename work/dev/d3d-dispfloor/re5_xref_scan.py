# -*- coding: utf-8 -*-
"""re5: xref-скан ADRP/ADD на ключевые адреса (строка bcm, массив BCM, записи BCM)."""
import struct, pefile

BIN = "qcpep8250.v2a.unsigned.sys"
pe = pefile.PE(BIN)
data = open(BIN, "rb").read()
IMG = 0x140000000

def rva2off(rva):
    return pe.get_offset_from_rva(rva)

# exec-секции
exec_secs = []
for s in pe.sections:
    ch = s.Characteristics
    if ch & 0x20000000:  # IMAGE_SCN_MEM_EXECUTE
        exec_secs.append((s.VirtualAddress, s.Misc_VirtualSize))
print("exec sections:", [(hex(a), hex(v)) for a, v in exec_secs])

def get_u32(rva):
    return struct.unpack_from("<I", data, rva2off(rva))[0]

def sign_extend(val, bits):
    if val & (1 << (bits-1)):
        val -= (1 << bits)
    return val

# сканируем ADRP: 1xx10000 immhi Rd ; ADD imm12 Rn Rd
targets = {
    "str_bcm_log": 0x15cbc8,
    "str_icb_arb_log": 0x15cb60,
    "str_issue_pair": 0x15cb70,
    "str_icb_info": 0x15cbb8,
    "str_icb_standalone": 0x15cbf0,
    "arr_bcm_1b0440": 0x1b0440,
    "bcm_MM0": 0x1b8e50,
    "bcm_MM1": 0x1a1940,
    "bcm_SH0": 0x1bb790,
    "bcm_MC0": 0x1b8490,
    "bcm_ACV": 0x1b4c50,
    "bcm_ALC": 0x1a5af0,
    "str_cpu_bimc_floor": 0x159a80,
}
# сгруппируем по страницам
pages = {}
for name, rva in targets.items():
    pg = rva & ~0xfff
    pages.setdefault(pg, []).append((name, rva))

hits = {name: [] for name in targets}

for sec_rva, sec_va in exec_secs:
    off = rva2off(sec_rva)
    n = sec_va // 4
    for i in range(n):
        insn = struct.unpack_from("<I", data, off + 4*i)[0]
        # ADRP: bits 31=1, 28:24=10000
        if (insn >> 24) & 0x9f == 0x90:
            rd = insn & 0x1f
            immhi = (insn >> 5) & 0x7ffff
            immlo = (insn >> 29) & 3
            imm = sign_extend((immhi << 2) | immlo, 21) << 12
            pc = sec_rva + 4*i
            page = ((pc + IMG) & ~0xfff) + imm
            page_rva = page - IMG
            if page_rva in pages:
                # посмотреть следующие 6 инструкций на ADD imm12 с тем же Rd
                for j in range(1, 7):
                    if i + j >= n: break
                    insn2 = struct.unpack_from("<I", data, off + 4*(i+j))[0]
                    # ADD imm12: 10010001 sh imm12 Rn Rd
                    if (insn2 >> 23) & 0x1ff == 0x122:
                        rn = (insn2 >> 5) & 0x1f
                        rdd = insn2 & 0x1f
                        if rn == rd:
                            imm12 = (insn2 >> 10) & 0xfff
                            if insn2 & (1<<22):  # sh
                                imm12 <<= 12
                            va = page + imm12
                            t_rva = va - IMG
                            for name, trva in pages[page_rva]:
                                if t_rva == trva:
                                    hits[name].append((pc, pc + 4*j))
                            break

for name, lst in hits.items():
    print("\n%s (0x%x): %d xrefs" % (name, targets[name], len(lst)))
    for a, b in lst[:30]:
        print("   ADRP+ADD @ 0x%x .. 0x%x" % (a, b))
