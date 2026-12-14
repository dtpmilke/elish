"""Correlate archived E4, firmware, DSDT and BCM records. No device or registry access."""
from profile import (HERE,BASE,AB,DONORS,SOURCE,SUB,SCRATCH,checked,require,inputs,simulate,
                     maps,audit,Registry,pefile,unpack_from,json,re,deepcopy,delta)
import runpy

CLEAN=BASE/"work/tasks/clean-install-20261206"
BACKUP=CLEAN/"driver-backup"
PEP=BACKUP/"qcpep.wd8250.inf_arm64_5946bbfc6d49db89/qcpep8250.sys"
GPU=BACKUP/"qcdx8250.inf_arm64_a5505ccbf9897acf"
DISPLAY=("ACV","ALC","MC0","SH0","MM0","MM1","MM2")
POLICY=r"ControlSet001\Services\qcpep\Parameters"

def firmware(before,after):
    files={
      "ADSP":("qcadsp8250.mbn","c806c90dc9b348325ce35d41906c2c627bfced8a577677d874fb509be6067720"),
      "SLPI":("qcslpi8250.mbn","f4f6c788bf8ac786cb6131706339b191ccca37bf80c6bd8ee3c546185b3a1927"),
      "VENUS":("qcvss8250.mbn","3757169b8200fab43ae09eec61a78ddb83208760af3beb3879e58d64527143f1"),
      "GFXSUC":("qcdxkmsuc8250.mbn","f6051bc3858d712fe1d707cd919b99ab363fb8512c5218384b129a3f2786405f")}
    for name,(file,pin) in files.items():
        p,=BACKUP.glob("*/"+file)
        b=checked(p,pin)
        if name=="GFXSUC":
            checked(GPU/"qcdxkmsuc8280.mbn",pin)
        require(b[:6]==b"\x7fELF\x01\x01",file)
        off=unpack_from("<I",b,28)[0]
        size,num=unpack_from("<HH",b,42)
        segments=[]
        for i in range(num):
            typ,pos,_,pa,n,mem,flags,_=unpack_from("<8I",b,off+size*i)
            if typ==1 and mem and ((flags>>24)&7)!=2:
                require(n<=mem and pos+n<=len(b),file)
                segments.append((pa,pa+mem))
        span=max(b for a,b in segments)-min(a for a,b in segments)
        pages=(span+4095)&~4095
        old=before[SUB+name]["MemoryReservation"]
        new=after.get(SUB+name,{}).get("MemoryReservation")
        print(name,"ELF span",hex(span),"previous",hex(old),"donor",hex(new) if new else "excluded")
        require((pages>old)==(name in ["ADSP","SLPI"]),name)
        if new:
            require(new==pages,name+" size")
    checked(GPU/"qcdxkm8250.sys","30d72e11dc727bf30cd55786f6908720338bcea988383e924cee0f9b446f26b6")

def check_e4(after):
    kd=checked(BASE/"work/runs/gpu-e4-20261105-kd.log",
        "47bb27768e31da14daae7c42bf9173eada7b3b3db4fe4c3a54004cafdcd60e2d").decode("ascii","replace").splitlines()
    _,assigned,free=simulate(after)
    for line,name in [(208,"ADSP"),(212,"GFXSUC"),(215,SCRATCH)]:
        size,align,base=[int(x,16) for x in kd[line-1].split()[1:4]]
        require(assigned[name]==(base,base+size) and align==(0x100000 if name=="ADSP" else 4096),name)
    require(free==[(0x8e004000,0x8e100000)],"remainder")
    require(kd[289:297]==["GMURES","w23=00000001","ZAPLOAD","w0=00000000","ZAPAUTH",
                          "w0=00000000","ZAPRES","w0=00000001"] and "STARTFAIL" in kd[303:309],"E4")
    print("PASS E4 all three addresses, sizes and alignments. ZAP OK then STARTFAIL on older build.")

def check_dsdt():
    # Compare the compiled table as well as the archived ASL disassembly.
    _,fv=runpy.run_path(str(BASE/"work/tasks/a650-v07/uefi-power/check.py"))["images"]()
    aml=checked(CLEAN/"gpu-ssh/live-dsdt.aml","f5558896740982abc028a987f254725fb85b69e872b6917a438d069c02af3cb2")
    start=fv.index(aml[:8])
    blob=fv[start:start+len(aml)]
    require([i for i,(x,y) in enumerate(zip(blob,aml)) if x!=y]==[9,66,67,134],"DSDT")
    dsl=checked(CLEAN/"gpu-ssh/live-dsdt.dsl","ed7b29fb9a4a94fcadcc03740e24f54d6f15c1da9ef7da7c2e472eb6c15fe56a").decode("ascii","replace")
    for dev,hid,sta in [("SPSS","QCOM2599",0),("SCSS","QCOM2521",0),("CDSP","QCOM2523",0),("ADSP","QCOM251D",15)]:
        body=dsl.split("Device ("+dev+")",1)[1].split("Device (",1)[0]
        require(hid in body and ("Return (0x%02X)"%sta) in body.split("Method (_STA",1)[1].split("}",1)[0],dev)
        idx=blob.index(hid.encode()+b"\0")
        require(b"_STA" in blob[idx:idx+96] and idx>134,dev)
    print("PASS pep12c DSDT matched outside four offsets. Static _STA SPSS/SCSS/CDSP=0 ADSP=15.")

def bcm():
    aop=checked(BASE/"work/dev/d3d-dispfloor/aop_a.img",
        "e843bb9d60fdc6f7fc67da711c6733a7ba13076c32828a5a5c729ef1bee8e12e")
    # This is the embedded array, not a reconstructed runtime cmd-db header.
    resources={}
    for i in range(37):
        name,_,_,addr,n,offset=unpack_from("<8sIIIHH",aop,0x1e4e0+24*i)
        name=name.rstrip(b"\0").decode()
        require(n==8 and offset==8*i and name not in resources and addr>>16==5,name)
        resources[name]=hex(addr)
    variants={
        "baseline":(AB/"backup/qcpep8250.sys","167ca99636e9a955d2249e423009c1787026bdb756ebd1bd289ea3041a06d648"),
        "names":(AB/"qcpep8250-lpi-icb-names.signed.sys","12675df11d333d90c6a5ca54a48c1d5236473c8e7d339b6c0efd6076e1899e75"),
        "merged":(PEP.with_name(PEP.name+".bak-pre-elishpep"),"1efb8e22ba9c9f6e360868a6662062668b8663d987b012645b0d843a27e48a13"),
        "guarded":(AB/"qcpep8250-merged-boost-guard.signed.sys","5cc241139149c3d51415017b4e0d99bb09471dd0ca1b1e9779a74505362a701f"),
        "backup":(PEP,"698b8b7fb17f59640358e8b8f7244c244ec31eb6a57628bc44584fd368381178"),
        "v2a":(PEP.with_name(PEP.name+".v2a"),"b389a9955b3c9fe66afd011283583ddef82ffe07aeec6d6430e7b5c14fac040a")}
    images={}
    tables={}
    for tag,(p,pin) in variants.items():
        pe=pefile.PE(data=checked(p,pin))
        m=images[tag]=pe.get_memory_mapped_image()
        def ptr(rva):
            return unpack_from("<Q",m,rva)[0]-pe.OPTIONAL_HEADER.ImageBase
        table={}
        for i in range(25):
            rec=ptr(0x1b0440+8*i)
            pos=ptr(rec)
            name=m[pos:pos+8].split(b"\0")[0].decode()
            require(name and name not in table and 0x17eb60<=pos<0x17ebd8,tag)
            table[name]=rec
        require(unpack_from("<Q",m,0x1b0440+200)[0]==0,tag)
        absent=sorted(table.keys()-resources.keys())
        require(absent==(["SN14","SN15"] if tag=="baseline" else []),tag)
        tables[tag]=table
        for key in DISPLAY:
            r=table[key]
            require(r==tables["baseline"][key] and images["baseline"][r:r+0xa8]==m[r:r+0xa8],key)
        print(tag,"missing",absent,"GEM",hex(unpack_from("<Q",m,0x1c5bf8)[0]))
    require(images["backup"][4096:]==images["v2a"][4096:],"v2a mismatch")
    require(all(tables[t]==tables["names"] for t in variants if t!="baseline"),"BCM drift")
    a,b=list(tables["baseline"]),list(tables["merged"])
    edits={x:y for x,y in zip(a,b) if x!=y}
    require(len(edits)==9 and edits["SN14"]=="SN12" and edits["SN15"]=="SN11","ICB edits")
    print("PASS 37 AOP entries, 25 pointers per image, 7 static display records unchanged.")
    return dict(resources=resources,changes=edits,display=list(DISPLAY),
                hashes={t:pin for t,(p,pin) in variants.items()})

def policy():
    def values(p):
        return {v.name():v.value() for v in Registry.Registry(str(p)).open(POLICY).values() if v.value_type()==4}
    a,b,c=map(values,[SOURCE,*DONORS])
    diff={k:[a.get(k),b.get(k)] for k in sorted(a.keys()|b.keys()) if a.get(k)!=b.get(k)}
    require(b==c and diff==dict(DisableBWMonBusDCVS=[0,1],DisableCCI=[0,1],DisableCpuVdd=[0,1],
                               EnableBCL=[1,0],EnableLTVR=[1,0]),"policy")
    print("PASS 5 qcpep parameter differences, retained for comparison only.")
    return diff

if __name__=="__main__":
    current,_,donor=inputs()
    firmware(current,donor)
    check_e4(donor)
    check_dsdt()
    evidence=bcm()
    evidence["qcpep_Dec8_vs_archived"]=policy()
    evidence["deploy"]=False
    (HERE/"icb-check.json").write_text(json.dumps(evidence,indent=2)+"\n",encoding="utf8")
