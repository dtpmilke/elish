# as6-decode.py — офлайн-разбор съёма AS6 (первый таймаут HFI до сброса). Только чтение work/runs/as6-*.bin.
# Форматы: E1DG-decode.md (ACK 4dw {hdr, echo, 0, 0}; H2F hdr = seq<<20|size<<8|id; лог GMU {type, ts 19.2MHz, a, b}).
import struct, sys
R = r"C:\elish-pc\work\runs"
def rd(n): return open(R + "\\" + n, "rb").read()
def dw(b, i): return struct.unpack_from("<I", b, i*4)[0]

q = rd("as6-hfi-qdata.bin")
h = rd("as6-H.bin")
g = rd("as6-gmu-log.bin")
l0 = rd("as6-ring-hfi-l0.bin")

print("=== H counters ===")
for off, name in [(0x196c,"tmo cnt"),(0x1970,"gmu starts"),(0x15c8,"?15c8"),(0x1a30,"vote perf"),(0x1a34,"vote bw"),(0x1a38,"vote ?")]:
    print(f"  H+{off:#x} ({name}) = {struct.unpack_from('<I', h, off)[0]:#x}")

print("\n=== Q0 H2F (read=0x244 write=0x248): заголовки по паттернам ===")
# последовательный парсер теряет синхронизацию на PERF_TBL (size 59, выравнивание неочевидно) —
# скан по сигнатурам заголовков надёжнее; индекс = позиция в кольце 0x400 dw
for i in range(0x400):
    v = dw(q, i)
    seq, size, mid = v>>20, (v>>8)&0xff, v&0xff
    kind = None
    if (v & 0xfff) == 0x41e and size == 4: kind = "VOTE"
    elif mid == 3 and size == 0xa0: kind = "BW_TBL"
    elif mid == 4 and size == 0x3b: kind = "PERF_TBL"
    elif v & 0xfffff == 0x20e: kind = "FW_START"
    elif v & 0xfffff == 0x20a: kind = "START"
    elif v & 0xfffff == 0x321: kind = "PREPARE_SLUMBER"
    if kind:
        extra = f" perf={dw(q,(i+2)%0x400):#x} bw={dw(q,(i+3)%0x400):#x}" if kind=="VOTE" else ""
        mark = " <-- UNREAD" if i == 0x244 else ""
        print(f"  [{i:#05x}] seq {seq:#05x} {kind}{extra}{mark}")

print("\n=== Q1 F2H ACK (read=write=0x35c): последние ACK ===")
acks = []
i = 0x1000//4
while i < 0x2000//4:
    hdr = dw(q, i)
    if hdr == 0: i += 4; continue
    echo = dw(q, i+1); err = dw(q, i+2)
    if (hdr & 0xfffff) in (0x1031e, 0x10303, 0x10304, 0x10314, 0x10310) or (hdr>>20) < 0x400:
        acks.append((i-0x1000//4, hdr>>20, echo>>20, echo&0xfffff, err))
        i += 4
    else:
        i += 1
for pos, gseq, rseq, rid, err in acks[-12:]:
    print(f"  [Q1+{pos:#05x}] gmu-seq {gseq:#x} -> req {rseq:#05x} (id {rid:#x}) err={err:#x}")
print(f"  всего ACK: {len(acks)}; последний req seq: {acks[-1][2]:#x}" if acks else "  ACK нет")
has_d6 = [a for a in acks if a[2] == 0xd6]
has_d7 = [a for a in acks if a[2] == 0xd7]
print(f"  ACK на 0xd6: {has_d6 if has_d6 else 'НЕТ'}; ACK на 0xd7: {has_d7 if has_d7 else 'НЕТ'}")

print("\n=== Q2 (err): read=write=0 ===")
print("  пусто" if all(dw(q, 0x2000//4+k)==0 for k in range(16)) else "  ЕСТЬ ДАННЫЕ")

print("\n=== Журнал GMU: голова и хвост ===")
recs = []
for off in range(0, len(g), 16):
    t, ts, a, b = struct.unpack_from("<IIII", g, off)
    if t == 0 and ts == 0: continue
    recs.append((off//16, t, ts, a, b))
head = max(recs, key=lambda r: r[2])
print(f"  записей: {len(recs)}, голова: #{head[0]} ts={head[2]:#x}")
tail = sorted(recs, key=lambda r: r[2])[-30:]
prev = None
for n, t, ts, a, b in tail:
    dt = f"+{ts-prev}" if prev is not None and ts>=prev else ""
    kind = {0x21:"HFI", 0x23:"trace", 0x24:"vote-parse", 0x25:"vote-bw", 0x26:"vote-done"}.get(t, f"t{t:#x}")
    print(f"  #{n:4} ts={ts:#010x} {dt:>8} {kind:10} a={a:#010x} b={b:#010x}")
    prev = ts
r21 = [r for r in recs if r[1]==0x21]
last_recv = [r for r in r21 if r[3]==2]
last_ack = [r for r in r21 if r[3]==3]
if last_recv:
    lr = max(last_recv, key=lambda r: r[2])
    print(f"  последний приём (t21 a=2): #{lr[0]} ts={lr[2]:#x} hdr={lr[4]:#010x} (seq {lr[4]>>20:#x})")
if last_ack:
    la = max(last_ack, key=lambda r: r[2])
    print(f"  последний ACK (t21 a=3): #{la[0]} ts={la[2]:#x} hdr={la[4]:#010x}")
print(f"  голова - последний приём: {(head[2]-max(last_recv,key=lambda r:r[2])[2])/19.2:.1f} мкс" if last_recv else "")

print("\n=== Кольцо L0: первые слова и поиск кодов событий ===")
print("  first 16 dw:", " ".join(f"{dw(l0,i):08x}" for i in range(16)))
codes = {0x1f1:"497 HFI-TMO", 0x200:"512?", 0x5ab:"5ab SMMU", 0xafb:"afb HANG", 0xadB:"adb CP-ERR", 0xc88:"c88", 0xe91:"e91", 0xd6d:"d6d", 0xbd3:"bd3 WDOG", 0x321:"321 SLUMBER", 0x2fb7:"2fb7"}
hits = {}
for i in range(len(l0)//4):
    v = dw(l0, i)
    if v in codes: hits.setdefault(v, []).append(i)
for v, idxs in hits.items():
    print(f"  {codes[v]}: {len(idxs)} шт, первые dw-индексы {idxs[:6]}")
if not hits: print("  коды событий не найдены в лоб — другая раскладка")
