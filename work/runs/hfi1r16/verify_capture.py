"""Execute real ARM64 probe stubs offline, including their original instructions."""
import argparse
import hashlib
import json
from pathlib import Path
import random
import struct
import sys
import tempfile

import capstone
import pefile

from build_capture import CODE, RING, RING_SIZE, SITES, HERE, build
from capture import decode, STAGES

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--unicorn-path", type=Path, help="Optional directory containing the Unicorn Python package")
    args=ap.parse_args()
    if args.unicorn_path: sys.path.insert(0,str(args.unicorn_path))
    from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_CODE
    import unicorn.arm64_const as reg
    with tempfile.TemporaryDirectory() as tmp:
        manifest=build(Path(tmp))
        assert manifest==json.loads((HERE/"candidate/manifest.json").read_text())
        image=pefile.PE(data=(Path(tmp)/"qcdxkm8250.unsigned.sys").read_bytes(),fast_load=True)
    code=image.get_data(CODE,4096)
    cpu=Uc(UC_ARCH_ARM64,UC_MODE_ARM)
    base=0x10000000
    cpu.mem_map(base,0x600000)
    cpu.mem_write(base+CODE,code)
    cpu.mem_write(base+RING,image.get_data(RING,4096))
    scratch=0x20000000
    cpu.mem_map(scratch,0x100000)
    a,h,page,out,sp,os_handle=(scratch+0x1000*i for i in (1,2,3,4,5,6))
    target=0x1990000
    cpu.mem_write(a+8,struct.pack("<Q",os_handle))
    md=capstone.Cs(capstone.CS_ARCH_ARM64,0)
    mrs={}
    for j,name in enumerate(SITES):
        start=base+CODE+j*512
        for i in md.disasm(code[j*512:(j+1)*512],start):
            if i.mnemonic=="mrs":
                rd,sr=i.op_str.split(", ")
                mrs[i.address]=(getattr(reg,"UC_ARM64_REG_"+rd.upper()),sr)
    hit=[]
    def hook(uc,pc,size,user):
        if pc in mrs:
            rd,which=mrs[pc]
            value={"cntvct_el0":10000+len(hit),"mpidr_el1":0x80000001,"cntfrq_el0":19200000}[which]
            uc.reg_write(rd,value)
            uc.reg_write(reg.UC_ARM64_REG_PC,pc+4)
        if pc==base+manifest["post_preempt_rva"]:hit.append("post")
    cpu.hook_add(UC_HOOK_CODE,hook)
    regs=[getattr(reg,f'UC_ARM64_REG_X{i}') for i in range(31)]
    def run(name,settings,expected,orig_sp=sp):
        site,orig,_,_=SITES[name]
        rng=random.Random(site)
        values=[rng.getrandbits(64) for _ in regs]
        for i,v in settings.items():values[i]=v
        for r,v in zip(regs,values):cpu.reg_write(r,v)
        cpu.reg_write(reg.UC_ARM64_REG_SP,orig_sp)
        cpu.reg_write(reg.UC_ARM64_REG_NZCV,0xb0000000)
        cpu.mem_write(base+site,image.get_data(site,4))
        cpu.emu_start(base+site,base+site+4,count=250)
        assert cpu.reg_read(reg.UC_ARM64_REG_PC)==base+site+4,name
        for i,r in enumerate(regs):assert cpu.reg_read(r)==expected.get(i,values[i]),(name,i)
        assert cpu.reg_read(reg.UC_ARM64_REG_SP)==orig_sp and cpu.reg_read(reg.UC_ARM64_REG_NZCV)==0xb0000000,name

    run("dispatch",{22:1,25:h},{0:h})   # Filter a different node.
    run("dispatch",{0:h,1:out,19:target,20:a,22:0,25:h},{0:h})
    run("raw",{1:0x100020,8:0,20:h,23:out},{})
    run("raw",{1:0x100020,8:0x100000,20:h,23:out},{})
    assert struct.unpack("<I",cpu.mem_read(out+0x50,4))[0]==0x100000
    run("completed",{8:page,9:19,10:4,20:h,23:out},{8:5})
    cpu.mem_write(out+12,struct.pack("<I",20))
    run("preempt",{9:page,10:19,20:h,23:out},{})
    assert struct.unpack("<I",cpu.mem_read(out+16,4))[0]==19
    run("build",{0:a,2:0,3:out},{10:out})
    for typ in (1,2):
        cpu.mem_write(sp,struct.pack("<5I",typ,0,18+typ,0 if typ==1 else 19,0))
        run("notify",{0:os_handle,19:target,20:a},{1:sp})
        run("returned",{19:target,20:a},{19:1})
    result=decode(cpu.mem_read(base+RING,RING_SIZE))
    assert hit==["post"] and result["adapter"]==a and result["engine"]==h
    assert result["records"]["completed"][0]["fence"]==19
    assert result["records"]["preempt"][0]["last_completed"]==19
    assert [r["fence"] for r in result["records"]["notify"]]==[19,20]
    assert result["records"]["notify"][-1]["last_completed"]==19
    assert all(r["frequency"]==19200000 for records in result["records"].values() for r in records)
    assert all(result["coverage"][n]["head"]== (2 if n in ("notify","returned") else 1) for n in STAGES)
    # Slot wraps onto an interrupted writer. A committed false result must never appear.
    raw_base=base+RING+4096+STAGES["dispatch"][0]*128
    cpu.mem_write(base+RING+0x108,struct.pack("<Q",4096))
    cpu.mem_write(raw_base+128,struct.pack("<Q",(1<<63)|1))
    run("raw",{1:0x100000,8:0x100000,20:h,23:out},{})
    assert cpu.mem_read(raw_base+128,8)==struct.pack("<Q",(1<<63)|1)
    assert decode(cpu.mem_read(base+RING,RING_SIZE))["coverage"]["raw"]["head"]==4097
    print(json.dumps({"hooks_emulated":list(SITES),"registers_preserved_except_original_outputs":True,
                      "original_memory_effects_verified":True,"post_markers":len(hit),
                      "in_flight_slot_preserved":True,"image_sha256":manifest["image_sha256"]},indent=2))
if __name__=="__main__": main()
