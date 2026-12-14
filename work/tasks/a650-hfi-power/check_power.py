"""Offline comparison of saved ARM64 code and host contexts. No target I/O."""
import hashlib
from pathlib import Path
import re
import struct
import sys
import pefile

tasks=Path(__file__).resolve().parents[1]
runs=tasks.parent/"runs"
root=tasks.parents[1]
sys.path.insert(0,str(tasks/"a650-pep-id"))
from inspect_pep import cs,load

def require(ok,why):
    if not ok:
        raise ValueError(why)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def verify_code():
    pe,b,digest=load("QCDX")
    print("December",digest)
    sections=[(0x2bc810,0x2bc8e8,"9cc58501fcca6caf34a0985c92e1bf451469dc7a5ab07a3f5414d2c1e5a93657"),
              (0x2bd0f8,0x2bd104,"9c2e9617e2a8efe3d1e300a8720d603d1aca52229fff649d801920b5d8cbac99"),
              (0x2b6e28,0x2b6e58,"ba4c88359261caa8d336ae7e4e7d5f922c74453e7a85bea59f8e9222356e7d9e")]
    for start,end,expected in sections:
        require(sha(b[start:end])==expected,hex(start))
    for name,path,pin in [
        ("p1x",tasks.parent/"dev/signed/qcdxkm8250-s4a-p1x.sys","00c52ca3325deba86d59d3c76eb35e342872a5ccae65a4576801c991c670e507"),
        ("R9",runs/"hfi1r9/live/hfi1r9/qcdxkm8250.signed.sys","b8c2e307f09e26a35fca7690f8d31b6a4d575e8dd78000c1c3f264a5ecc7dced")]:
        raw=path.read_bytes()
        require(sha(raw)==pin,name)
        image=pefile.PE(data=raw,fast_load=True).get_memory_mapped_image()
        for start,end,_ in sections:
            require(image[start:end]==b[start:end],(name,hex(start)))
        print(name,pin,"all three windows identical")
    for pc,_,op,args in cs.disasm_lite(b[0x2bc830:0x2bc8e8],0x2bc830):
        print(f"{pc:x}",op,args)
    # Identify direct ADD page + unsigned offset references only. No claim of completeness.
    hits=[]
    for sec in pe.sections:
        if not sec.Characteristics&0x20000000:
            continue
        for addr in range(sec.VirtualAddress,sec.VirtualAddress+sec.Misc_VirtualSize-3,4):
            word=struct.unpack_from("<I",b,addr)[0]
            if word&0xfffffc00!=0x91407800:
                continue
            for pc,_,op,args in cs.disasm_lite(b[addr+4:addr+40],addr+4):
                if f"[x{word&31}, #0x390]" in args:
                    hits.append((hex(pc),op,args))
    print("NAP short direct references",hits)
    return struct.unpack_from("<3I",b,0x2bd0f8)

def registers():
    ref=root/"data/share/drv/linux-ref"
    kgsl=(ref/"xiaomi-elish-r-oss/drivers/gpu/msm/a6xx_reg.h").read_text()
    drm=(ref/"v6.6/drivers/gpu/drm/msm/adreno/a6xx_gmu.xml.h").read_text()
    def value(text,key):
        return int(re.search(r"#define\s+"+key+r"\s+(0x[\da-fA-F]+)",text)[1],16)
    for name,off in [("PWR_COL_INTER_FRAME_CTRL",0x1e300),("GPU_NAP_CTRL",0x1e390),
                     ("RPMH_CTRL",0x1e3a0)]:
        addr=0x3d00000+4*value(kgsl,"A6XX_GMU_"+name)
        require(addr==0x3d6a000+4*value(drm,"REG_A6XX_GMU_"+name)==0x3d60000+off,name)
        print(name,hex(addr))
    require(value(drm,"A6XX_GMU_GPU_NAP_CTRL_HW_NAP_ENABLE")==1,"NAP mask")

def model(flags,nap_in,literals):
    off,on,hyst=literals
    inter=off if flags&0x80 else on
    if flags&0x100:
        inter &= ~3
    nap=nap_in if flags&0x10 else nap_in|1
    rpmh=0xf11 if flags&0x20 else 0xef11
    if not flags&0x40:
        rpmh|=0x1000
    return inter,nap,rpmh,hyst

def main():
    literals=verify_code()
    registers()
    flags=set()
    files=sorted(runs.glob("*-hfi-q118.bin"))+[
        runs/"hfi1r8/capture/hfi1-hfi-q118.bin",runs/"hfi1r9/live/capture/hfi1r9-hfi-q118.bin"]
    for file in files:
        name=file.name[:-len("-hfi-q118.bin")]
        if name=="fwt2b-fwt2":
            continue  # stale B copy, see RESULT-FWT2.md
        context=file.with_name(name+"-H.bin").read_bytes()
        flag=struct.unpack_from("<Q",context,0x1080)[0]
        flags.add(flag)
        print(name,"H+1080",hex(flag))
    require(flags=={0x18146bfff0},"different flags")
    flag=flags.pop()
    for initial in (0,1,0x1f0,0x1f1):
        out=model(flag,initial,literals)
        require(out==(0x09c40400,initial,0xf11,0xa1680),out)
        print("initial NAP",hex(initial),"model IFPC/NAP/RPMh/hyst",*map(hex,out))
    require(model(0,0,literals)[:3]==(0x09c40407,1,0xff11),"opposite branch")
    require(model(0x100,0,literals)[0]==0x09c40404,"partial mask")
    print("PASS - inferred initialization only, no live register readback")

if __name__=="__main__":
    main()
