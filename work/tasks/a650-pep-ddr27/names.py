from audit import *
def names(name,spans):
    pe,buf,d=load(name)
    for start,end in spans:
        print(name,hex(start))
        regs={}
        for i in cs.disasm(buf[start:end],start):
            ops=i.op_str.split(", ")
            if i.mnemonic=="adrp":regs[ops[0]]=int(ops[1][1:],0)
            if i.mnemonic in ("bl","blr"): print(hex(i.address),i.mnemonic,i.op_str)
            if i.mnemonic=="add" and ops[1] in regs and ops[2].startswith("#"):
                a=regs[ops[1]]+int(ops[2][1:],0)
                raw=buf[a:a+160]
                s=re.match(rb"(?:[ -~]\0){4,}|[ -~]{4,}",raw)
                print(hex(i.address),hex(a),s[0].replace(b"\0",b"") if s else "")
names("qcpep",[(0x145ff0,0x146200),(0xc69e0,0xc6c20),(0xb57a0,0xb59a0)])
names("QCDX",[(0x295a30,0x295ca0),(0x2b9fe0,0x2ba340)])
