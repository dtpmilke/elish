from audit import *
for name in ["QCDX","qcpep"]:
    pe,buf,d=load(name)
    for a in [0x195bb0,0x195e90,0x195e80] if name=="QCDX" else [0x1788c0,0x178da0,0x178d90]:
        print(name,hex(a),UUID(bytes_le=buf[a:a+16]))
    if name=="QCDX":
        for i in cs.disasm(buf[0x28a110:0x28a250],0x28a110):
            print(hex(i.address),i.mnemonic,i.op_str)
for m in re.finditer(rb"[ -~]{5,}|(?:[ -~]\0){5,}",b):
    s=m[0].replace(b"\0",b"")
    if re.search(rb"gpu|gfx|ddr.{0,6}(vote|freq|bw)|busarb|bandwidth",s,re.I) and not b"ICBID" in s: print(hex(m.start()),s[:125])
