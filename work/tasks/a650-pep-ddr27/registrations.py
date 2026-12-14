from audit import p,b,h,load,cs,UUID,struct,refs,ids
import re
consumers={n:load(n)[1] for n in ("QCDX","qcsmmu")}
targets={0x154618,0x17f528,0x17f550,0x157360,0x15b870}
for x,y,t in refs(p,b,targets):print("string",hex(t),hex(x),hex(y))
for sec in p.sections:
    if not sec.Characteristics & 0x20000000:continue
    for pc in range(sec.VirtualAddress,sec.VirtualAddress+sec.Misc_VirtualSize-3,4):
        w=struct.unpack_from("<I",b,pc)[0]
        if w>>26!=37:continue
        target=pc+(((w&0x3ffffff)^0x2000000)-0x2000000)*4
        if target not in [0x4fb38,0x4fc08]:continue
        print("call",hex(pc),hex(target),end=" ")
        if target==0x4fb38:
            regs={}
            for i in cs.disasm(b[pc-80:pc],pc-80):
                ops=i.op_str.split(", ")
                if i.mnemonic=="adrp":regs[ops[0]]=int(ops[1][1:],0)
                if i.mnemonic=="add" and ops[1] in regs and ops[2].startswith("#"):
                    regs[ops[0]]=regs[ops[1]]+int(ops[2][1:],0)
            a=regs.get("x2",0)
            if 0<a<len(b)-16:
                guid=b[a:a+16]
                print(hex(a),UUID(bytes_le=guid),[k for k,v in consumers.items() if guid in v],end="")
        print()
