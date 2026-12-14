"""Offline comparison of a GPU0 capture with SSD3 and the compiled driver's resource code."""
import argparse
import hashlib
import re
import struct
import subprocess
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
TEST = HERE.parent/"tests/test_wddm_render.exe"
TASKS = HERE.parents[1]
HEADER = struct.Struct("<IIIHHI")
ROW = struct.Struct("<BBH16s")

def require(ok, why):
    if not ok:
        raise ValueError(why)

def pinned(path, pin):
    data=path.read_bytes()
    require(hashlib.sha256(data).hexdigest()==pin, "Source changed: "+path.name)
    return data

def verify_power_shape(dsl):
    def number(word):
        return {b"Zero": 0, b"One": 1}[word] if word in (b"Zero", b"One") else int(word, 0)
    blocks=dsl.split(b'"COMPONENT",')[1:]
    expected=[2,2,3,3,3,2,2,2,2,2,2,2]
    require(len(blocks)==len(expected),"GPU0 component count")
    for index,block in zip([*range(1,12),0],blocks):
        require(number(block.strip().split(b",",1)[0])==index,"H1MD/H0MD index")
        states=[number(x) for x in re.findall(rb'"FSTATE",\s+(\w+)',block)]
        require(states==list(range(expected[index])),"F-state list for GPU0 "+str(index))
    require(b'"cx_gdsc"' in blocks[0].split(b'"FSTATE",')[1],"missing CX request")
    print("PASS SSD3 GPU0 H1MD/H0MD 12 components, 27 F-states, CX request at 1/F0")

def profile():
    folder=TASKS/"clean-install-20261206/gpu-ssh"
    aml=pinned(folder/"live-SSD3.aml","d06300e142a99124892a8a700102d9b77bb72c8c76de0109e5b7ac50874bda3e")
    dsl=pinned(folder/"live-SSD3.dsl","1943b6d6a7fb959f225a7e83cffb885bf21455d1dca5439f87411db4376a7d96")
    verify_power_shape(dsl)
    lines=dsl.splitlines()[32:52]
    data=bytes(int(x,16) for line in lines for x in re.findall(rb"0x([0-9a-fA-F]{2})",line.split(b"//")[0]))
    require(len(data)==158 and aml.count(data)==1 and sum(aml)%256==0,"SSD3 checksum or GPU0 buffer")
    pos=0
    descriptors=[]
    while pos<len(data)-2:
        tag,length=struct.unpack_from("<BH",data,pos)
        payload=data[pos+3:pos+3+length]
        if tag==0x86 and length==9 and payload[0]==1:
            descriptors.append((3,*struct.unpack_from("<II",payload,1)))
        elif tag==0x89 and length==6 and payload[:2]==b"\1\1":
            descriptors.append((2,struct.unpack_from("<I",payload,2)[0],0))
        else:
            raise ValueError("Unrecognized SSD3 descriptor")
        pos+=3+length
    require(len(descriptors)==14 and data[pos:]==b"\x79\0","SSD3 layout")
    require([(i,x) for i,(t,x,_) in enumerate(descriptors) if t==2]==[(2,115),(5,332),(12,206),(13,207)],"GSI order")
    live=pinned(TASKS/"a650-v06/gpu-resources.log","0a648837920fca9036e0f76dcad385b96af87493722cf10f3dbd6ccb86928f80")
    ranges=[(int(a,16),int(b,16)) for a,b in re.findall(rb"0x(\w{16}) - 0x(\w{16})",live)]
    require(b"REV_0D1E" in live and ranges==[(x,x+n-1) for t,x,n in descriptors if t==3],"0D1E memory windows")
    return descriptors

def synth(rows,translated):
    buf=bytearray(HEADER.pack(1,0,0,1,1,len(rows)))
    for i,(typ,v,n) in enumerate(rows):
        if typ==3:
            payload=struct.pack("<QI4x",v,n)
        else:
            payload=struct.pack("<HHIQ",7 if translated else 0,0,0x90+i if translated else v,1 if translated else 0)
        buf.extend(ROW.pack(typ,1,0,payload))
    return bytes(buf)

def inspect(raw,translated):
    with tempfile.TemporaryDirectory(dir=HERE) as folder:
        a,b=Path(folder)/"assigned.bin",Path(folder)/"windows.bin"
        a.write_bytes(raw)
        b.write_bytes(translated)
        p=subprocess.run([str(TEST),"--resource-pair",str(a),str(b)],capture_output=True,text=True,timeout=10)
        return p.returncode,p.stdout.strip()

def lines(path):
    require(path.stat().st_size<=1024*1024,"capture too long")
    b=path.read_bytes()
    text=b.decode("utf-16" if b.startswith(b"\xff\xfe") else "utf-8-sig")
    data={}
    for line in text.splitlines():
        key,sep,val=line.partition("=")
        require(sep and key not in data and val,"bad field")
        data[key]=val
    require(set(data)==set("scope id pdo service status problem uptime_ms raw translated stable".split()),"fields")
    require(data["stable"]=="1" and data["pdo"].startswith("\\Device\\"),"PDO changed")
    require(re.fullmatch("[0-9a-f]{8}",data["status"]) and data["uptime_ms"].isdecimal(),"status/time")
    return data

def analyze(d):
    require(d["scope"]=="elish-observation","host control is not GPU0")
    require(re.fullmatch(r"ACPI\\VEN_QCOM&DEV_253A&SUBSYS_MTP08250&REV_(011E|0D1E)\\0",d["id"],re.I),"unexpected GPU")
    require(d["problem"].isdecimal(),"problem code")
    raw,translated=(bytes.fromhex(d[k]) for k in ("raw","translated"))
    require(len(raw)==len(translated)==300 and raw!=translated,"missing or indistinguishable resource pair")
    code,text=inspect(raw,translated)
    require(code==0,"driver rejected this pair "+text)
    print("OBSERVATION",d["id"],d["service"],"problem",d["problem"],text)
    print("Resource correspondence only. No ISR ownership or active power inferred.")

def test():
    rows=profile()
    a,b=synth(rows,False),synth(rows,True)
    code,text=inspect(a,b)
    require(code==0 and "slot=5 vector=149 level=7 group=0 affinity=1" in text,text)
    print("SYNTHETIC vector only:",text)
    print("PASS 14 SSD3 descriptors and 10 historical 0D1E memory windows")
    for i in range(len(rows)):
        for which in (0,1):
            pair=[bytearray(a),bytearray(b)]
            # Alter every memory address or descriptor type. Altering only the
            # translated vector is legal, so use a zero vector for that case.
            start=HEADER.size+i*ROW.size
            if rows[i][0]==2 and which==1:
                pair[1][start+8:start+12]=bytes(4)
            else:
                pair[which][start]^=1
            require(inspect(*pair)[0]==3,"accepted malformed row "+str(i))
    for x,y,rc in [(b,a,3),(a,a,3),(a[:-1],b,2),(a,b+b"\0",2),(bytes(300),b,3)]:
        require(inspect(x,y)[0]==rc,"accepted malformed pair")
    print("PASS 33 invalid driver inputs rejected")
    ctrl=lines(HERE/"control.log")
    require(ctrl["scope"]=="host-control" and ctrl["id"].startswith("PCI\\"),"not a host control")
    for k in ("raw","translated"):
        blob=bytes.fromhex(ctrl[k])
        h=HEADER.unpack_from(blob)
        require(h[0]==1 and len(blob)==HEADER.size+ROW.size*h[-1],"host wire layout")
    try:
        analyze(ctrl)
    except ValueError as exc:
        require("host control" in str(exc),"incorrect negative case")
    else:
        raise ValueError("host accepted as GPU0")
    print("PASS actual PC PDO raw + translated read twice, host rejected as elish")

if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("--capture",type=Path)
    args=cli.parse_args()
    if args.capture:
        profile()
        analyze(lines(args.capture))
    else:
        test()
