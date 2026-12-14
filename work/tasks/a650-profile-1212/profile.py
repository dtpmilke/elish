"""Host only. Reconstruct the observed PIL allocation pass and derive a typed delta."""
from pathlib import Path
from hashlib import sha256
from Registry import Registry
from copy import deepcopy
from struct import unpack_from
import json, re, zlib, pefile

HERE = Path(__file__).resolve().parent
BASE = HERE.parents[2]
AB = BASE / "work/tasks/gpu-wddm-from-scratch-20261206/render-only-arm64/qcpep-icb-ab"
SOURCE = AB / "Elish-SYSTEM-before-pil-pgcm-20261208.hiv"
OLD = AB / "Elish-SYSTEM-before-pil-venus-20261208.hiv"
DONORS = [BASE/"backup/live-20261123/SYSTEM.hiv",
          BASE/"work/tasks/clean-install-20261206/touch-recovery/old-system-18712.hiv"]
DEVICE = r"ControlSet001\Enum\ACPI\QCOM251B\2&DABA3FF&0\Device Parameters"
SUB = "SubsystemLoad\\"
ORDER = "ADSP SLPI VENUS WCNSS SPSS IPA GFXSUC CDSP MBA".split()
SCRATCH = "64dcd153-52ba-4b4b-b16d-5341b48f0b92"
PINS = {
    SOURCE:"2f3b63f0d8efaf2f42b3dbc097aaa8a49cb6e79fd57c6301006e2004880e3365",
    OLD:"3403affafe014146f4d906c49deecc2df106dd981dea89661b086bbad8c5da4a",
    DONORS[0]:"7d1e028f66f9e6209c94b2322d3e52b8687b1de9938228877d1836b4d1db6f04",
    DONORS[1]:"03c076a47acef5f06df85d0c9a1d91bfaf5ae60828952529c034e35c9703ca49",
}

def require(ok, msg):
    if not ok:
        raise ValueError(msg)

def checked(path, pin):
    data = path.read_bytes()
    require(sha256(data).hexdigest() == pin, f"Input drift: {path.name}")
    return data

def profile(path):
    hive = Registry.Registry(str(path) if isinstance(path,Path) else path)
    require(hive.open("Select").value("Current").value() == 1, "ControlSet mismatch")
    root = hive.open(DEVICE)
    subs = root.subkey("SubsystemLoad")
    require(not subs.values(), "unexpected parent values")
    def values(k):
        require(not k.subkeys() and all(v.value_type() == 4 for v in k.values()), k.name())
        return {v.name(): v.value() for v in k.values()}
    require(values(root.subkey("PilConfig")) == dict(CryptoClockAddress=0,
            CryptoClockEnableMask=0,DisableMasterMPU=0,HypProtectionEnabled=1), "policy drift")
    return {"PGCM":values(root.subkey("PGCM")),
            **{SUB+k.name():values(k) for k in subs.subkeys()}}

def inputs():
    for p,pin in PINS.items():
        checked(p,pin)
    before, old, after, other = map(profile, [SOURCE,OLD,*DONORS])
    require(after == other and set(after) == {"PGCM",SUB+"ADSP",SUB+"GFXSUC"}, "donors disagree")
    require(after[SUB+"GFXSUC"] == before[SUB+"GFXSUC"] == dict(MemoryAddress=0x86820000,
            MemoryAlignment=4096,MemoryReservation=4096), "E4 page drift")
    require(set(before) == {"PGCM",*(SUB+x for x in ORDER)}, "unknown subsystem")
    return before, old, after

def maps():
    img = checked(BASE/"data/xe/elish-gpu/next/img/Mu-elish-dcvs1-pep12c-soid3.img",
        "e190c0b04d2e3bb0c018101f1501b7ba5d63126ae0e14aa3cf391ae6fab77fdf")
    fd = zlib.decompress(img[2048:],31)
    name,start,size,hob,kind = unpack_from("<32sQQII",fd,0xabf0)
    require((name.rstrip(b"\0"),start,size,hob,kind)==(b"PIL Reserved",0x86200000,0xc500000,1,5),"UEFI")
    txt = checked(BASE/"archive/cleanup-20261110/work/mimo/win-physmem-20261105.txt",
        "9e0200a2b6b08a0cb9a71a0acf1e84f4cc745c989d7ffb07870fbffb5a6bd4c8")
    raw = bytes.fromhex(re.search(rb"REG_RESOURCE_LIST\s+([0-9A-Fa-f]+)",txt)[1].decode())
    require(len(raw)==440 and unpack_from("<I",raw,16)[0]==21,"RAM descriptor count")
    ram=[]
    for off in range(20,len(raw),20):
        typ,_,flags,addr,n = unpack_from("<BBHQI",raw,off)
        require((typ,flags) in [(3,0),(7,512)],"RAM descriptor")
        ram.append((addr,addr+(n<<8 if flags else n)))
    require(sum(b-a for a,b in ram)==0x168286000,"RAM total")
    tree = checked(BASE/"data/share/elish.dts",
        "c2f39056acd365a7f98dfc2ca33d3d0394a91317ef28557ecd41a32f9afd7f3e").decode("utf8")
    dt={}
    for key,a,n in re.findall(r"pil_(\w+)_region@\w+ \{[^}]*?reg = <0x00 (0x\w+) 0x00 (0x\w+)>",tree):
        dt[key]=(int(a,16),int(a,16)+int(n,16))
    require(dt["adsp"]==(0x8bb00000,0x8e000000) and dt["spss"]==(0x8e000000,0x8e100000),"DT")
    return (start,start+size),ram,dt

def overlap(x,y):
    return max(x[0],y[0]) < min(x[1],y[1])

def simulate(config):
    # Model one PGCM range. The caller marks a fixed non-pool address eligible
    # directly (+6F2C..6F68). This is NOT proof of an actual successful mapping.
    pg=config["PGCM"]
    start=pg["BaseAddress"]
    pool=(start,start+pg["Size"])
    free=[pool]
    assigned={}
    for name in [*ORDER,SCRATCH]:
        item=config.get(SUB+name,{})
        n=item.get("MemoryReservation",0)
        addr=item.get("MemoryAddress",0)
        align=item.get("MemoryAlignment",0)
        if name==SCRATCH:
            addr,n,align=0,0x4000,0x1000
        if not n:
            continue
        require(n%4096==0 and (not align or align & (align-1)==0),name)
        if addr and not (pool[0]<=addr and addr+n<=pool[1]):
            require(not overlap((addr,addr+n),pool), f"partial pool overlap {name}")
        else:
            # +6AD0 first fit. +6A18 prepends prefix then suffix, then rejected
            # nodes are restored to the front in their original order.
            for i,(lo,hi) in enumerate(free):
                a=addr or (((lo+align-1)&-align) if align else lo)
                if lo<=a and a+n<=hi:
                    addr=a
                    free[i:i+1]=[(b,e) for b,e in ((a+n,hi),(lo,a)) if b<e]
                    break
            else:
                raise ValueError(f"no space for {name}")
        require(addr%4096==0 and addr+n<=2**32 and (not align or addr%align==0),name)
        require(not any(overlap((addr,addr+n),r) for r in assigned.values()),"collision "+name)
        assigned[name]=(addr,addr+n)
    return pool,assigned,free

def verify_dump(old):
    driver=checked(AB/"pil-debug-images/qcpil8250.sys",
        "6150bc12988be9b40786d46bddfcde01d7a0d105487b562bdf6f6e15668a6cb4")
    m=pefile.PE(data=driver).get_memory_mapped_image()
    require(m[0x4bb0:0x4bd0].hex()=="0c0088520d0082520b4d099bca0000b048c11191092940a9692900a96c350229","scratch initialization")
    rows=checked(AB/"guarded-101-pil-table-decoded.log",
        "9d63153691293f25a353a4cfe21d8dccfb2788d58880e4d32fd511c89f4410c1").decode().splitlines()
    _,assigned,free=simulate(old)
    require(len(rows)==10 and rows[-1].split()[1]==SCRATCH,"PIL table")
    for i,line in enumerate(rows):
        cols=line.split()
        n,align,addr=[int(x,16) for x in cols[2:5]]
        name=(ORDER+[SCRATCH])[i]
        item=old.get(SUB+name,{})
        require(int(cols[0])==i and int(cols[14],16)==int(n>0),"eligibility "+name)
        if n:
            require(assigned[name]==(addr,addr+n),"address "+name)
            require(align==(4096 if name==SCRATCH else item.get("MemoryAlignment",0)),name)
        else:
            require(not item.get("MemoryReservation",0) and item.get("MemoryAddress",0)==addr,name)
    # +6C44..6C50 pops the head BEFORE +6CC8 calls MmAddPhysicalMemory.
    # Its status is unknown. Only the tail is observable in the saved list.
    checked(AB/"guarded-101-pil-pending-ranges.log",
        "51ce9e54c2a235259890260ea026e34d5d2b797f9295c828d67800e25ed46706")
    with (AB/"bugcheck-guarded-101-ffff8080a4492980.dmp").open("rb") as f:
        require(sha256_stream(f)=="16e92cf5b05456c2aa402905fb0adc84db9875bc558ffe9da9d7be02c2ed5b91","dump")
        tail=[]
        for off,link in [(0x212991f0,0xffffdb0baf6e63a0),(0x212993a0,0)]:
            f.seek(off)
            nxt,a,n=unpack_from("<QQQ",f.read(24))
            require(nxt==link,"free list linkage")
            tail.append((a,a+n))
    require(free[0]==(0x98904000,0x9a500000) and free[1:]==tail,"pending list")
    print("PASS 10 PIL records and both remaining dump nodes. First pop inferred only.")

def sha256_stream(f):
    digest=sha256()
    for chunk in iter(lambda:f.read(1024*1024),b""):
        digest.update(chunk)
    return digest.hexdigest()

def audit(config,regions):
    reserve,ram,dt=regions
    pool,assigned,free=simulate(config)
    ranges={"PGCM":pool,**assigned,**{f"free{i}":r for i,r in enumerate(free)}}
    outside=[k for k,(a,b) in ranges.items() if not reserve[0]<=a<b<=reserve[1]]
    hits=[k for k,r in ranges.items() if any(overlap(r,s) for s in ram)]
    return dict(ranges={k:[hex(a),hex(b)] for k,(a,b) in ranges.items()},
                outside=outside,ram=hits,dt_at_implicit=[k for k,r in dt.items() if overlap(r,assigned[SCRATCH])])

def delta(a,b):
    return [{"path":k,"from":a.get(k),"to":b.get(k)} for k in sorted(a.keys()|b.keys()) if a.get(k)!=b.get(k)]

def run():
    before,old,after=inputs()
    regions=maps()
    verify_dump(old)
    results={}
    for key,cfg in [("before_venus",old),("before_pgcm",before),("donor",after)]:
        results[key]=s=audit(cfg,regions)
        print(key,"outside",s["outside"],"RAM",s["ram"],"implicit",s["ranges"][SCRATCH],"DT",s["dt_at_implicit"])
    require("VENUS" in results["before_venus"]["ram"] and "SPSS" in results["before_pgcm"]["ram"],"known collisions")
    require(not results["donor"]["outside"] and not results["donor"]["ram"],"RAM conflict")
    require(results["donor"]["dt_at_implicit"]==["spss"],"SPSS ownership unresolved")
    for name,change in [("no spare",{"Size":0x2500000}),("unaligned",{"BaseAddress":0x8bb00001})]:
        bad=deepcopy(after)
        bad["PGCM"].update(change)
        try:
            simulate(bad)
        except ValueError:
            continue
        raise ValueError("accepted "+name)
    journal=dict(source_sha256=PINS[SOURCE],device=DEVICE,value_type="REG_DWORD",deploy=False,
                 forward=delta(before,after),undo=delta(after,before),audit=results)
    (HERE/"pil-plan.json").write_text(json.dumps(journal,indent=2)+"\n",encoding="utf8")
    print("PASS historical profile and negative cases. Hardware deployment blocked.")
    return before,after

if __name__=="__main__":
    run()
