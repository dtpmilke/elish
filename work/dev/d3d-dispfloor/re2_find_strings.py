# -*- coding: utf-8 -*-
"""re2: поиск строк ICB/арбитра по всему бинарю (RVA для .rdata/.data)."""
import pefile

BIN = "qcpep8250.v2a.unsigned.sys"
pe = pefile.PE(BIN)
data = open(BIN, "rb").read()

def off2rva(off):
    return pe.get_rva_from_offset(off)

needles = [b"ICB", b"icb", b"PepIssue", b"BUSARB", b"BusArb", b"Arb", b"arb",
           b"keepalive", b"KeepAlive", b"keep_alive", b"floor", b"Floor",
           b"bcm", b"BCM", b"vote", b"Vote", b"VOTE",
           b"aggregate", b"Aggregate", b"commit", b"Commit",
           b"min_vote", b"MinVote", b"init_avg", b"cmd-db", b"CmdDb", b"cmd_db"]
seen = set()
for needle in needles:
    start = 0
    while True:
        idx = data.find(needle, start)
        if idx < 0:
            break
        # извлечь полную C-строку
        s = idx
        while s > 0 and 0x20 <= data[s-1] < 0x7f:
            s -= 1
        e = idx
        while e < len(data) and 0x20 <= data[e] < 0x7f:
            e += 1
        if e - s >= 3:
            try:
                rva = off2rva(s)
                key = (s, data[s:e])
                if key not in seen:
                    seen.add(key)
                    print("0x%06x (off 0x%06x): %s" % (rva, s, data[s:e].decode("ascii", "replace")))
            except Exception:
                pass
        start = idx + 1
