from trace import b,cs,h,p,tasks,struct,re
from hashlib import sha256
if not __debug__:raise RuntimeError("asserts required")
print(h)
assert struct.unpack_from("<Q",b,0x16ddc0)[0]==p.OPTIONAL_HEADER.ImageBase+0x1ede30
assert b[0x233da8:0x233dac]==b"NAS\0"
for a,op in {
0x1e8700:"mov w1, #6",0x1e8708:"bl #0x13390",0x1e87b0:"mov w1, #7",0x1e87b8:"bl #0x13390",
0x133b4:"adrp x8, #0x16d000",0x133b8:"add x8, x8, #0xdc0",0x133bc:"str x8, [x9]",
0x13418:"add x9, x8, #0x48",0x1341c:"mov w8, #0",0x13420:"str w8, [x9]",
0x1ee188:"bl #0x43db0",0x1ee1ac:"b.eq #0x1ee344",
0x1ee2e4:"mov x2, #3",0x1ee2e8:"adrp x8, #0x233000",0x1ee2ec:"add x1, x8, #0xda8",
0x1ee30c:"b.ne #0x1ee324",0x1ee314:"add x9, x8, #0x48",0x1ee318:"mov w8, #2",0x1ee31c:"str w8, [x9]",
0x1eb170:"cmp w8, #6",0x1eb17c:"cmp w8, #7",0x1eb1ac:"add x12, x8, #0x48",
0x1eb1d0:"ldr w6, [x12]",0x1eb1ec:"bl #0x1f3648",0x1f366c:"str w6, [sp, #0x78]",
0x1f3c60:"add x9, x8, #0x54",0x1f3c64:"ldr w8, [sp, #0x78]",0x1f3c68:"str w8, [x9]",
0x991e0:"add x9, x8, #0x54",0x991ec:"ldr w1, [x9]",0x991f4:"bl #0x103b10",
0x103b20:"orr w9, w8, w1",0x103b24:"str w9, [x0, #0x80]",0x107e10:"orr w9, w8, #1"
}.items():
    i=next(cs.disasm(b[a:a+4],a))
    assert i.mnemonic+" "+i.op_str==op,(a,i.mnemonic,i.op_str)
print("PASS BUSARB descriptor +48 default 0, NAS prefix -> 2, via W6 to action +54 and client OR +80")
for file,digest in [("live-SSD3.dsl","1943B6D6A7FB959F225A7E83CFFB885BF21455D1DCA5439F87411DB4376A7D96"),
                    ("live-dsdt.dsl","ED7B29FB9A4A94FCADCC03740E24F54D6F15C1DA9EF7DA7C2E472EB6C15FE56A")]:
    raw=(tasks/"clean-install-20261206/gpu-ssh"/file).read_bytes()
    assert sha256(raw).hexdigest().upper()==digest
    text=raw.decode("utf-8-sig")
    prefix=r'"BUSARB",\s*Package \(0x05\)\s*{\s*0x03,\s*"ICBID_MASTER_GFX3D",\s*"ICBID_SLAVE_EBI1",\s*(One|Zero),\s*Zero\s*}'
    hits=list(re.finditer(prefix,text))
    assert len(hits)==2
    for i,m in enumerate(hits):
        state=re.findall(r'"FSTATE",\s*(One|Zero),',text[:m.start()])[-1]
        assert state==("Zero","One")[i] and m[1]==("One","Zero")[i]
        assert not re.fullmatch(prefix,m[0].replace("0x05","0x06").replace("}",', "NAS"}'))
    print("PASS",file,digest,"F0/F1 GFX3D EBI1 five elements, no NAS, action adds 0")
print("Client OR preserves prior flags. Does not prove live client flags or a hardware ACK.")
