"""Offline analysis of R9 and FWT4B archives only."""
import hashlib
import json
import re
import struct
from pathlib import Path
import capstone
import pefile

runs = Path(__file__).resolve().parents[2]/"runs"
live = runs/"hfi1r9/live"
capture = live/"capture"
tag = 0x52390000

def require(ok, reason):
    if not ok:
        raise ValueError(reason)

def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))

def load_r9():
    manifest = read_json(capture/"result.json")
    require(manifest["status"]=="COMPLETE" and len(manifest["blobs"])==6,"manifest")
    blobs = {}
    for item in manifest["blobs"]:
        name = item["name"]
        data = (capture/("hfi1r9-"+name+".bin")).read_bytes()
        require(len(data)==item["bytes"] and hashlib.sha256(data).hexdigest()==item["sha256"],name)
        blobs[name]=data
    return blobs

def publications(owner):
    log=(live/"kd-through-capture.log").read_text(errors="replace").splitlines()
    out=[]
    for n,line in enumerate(log,1):
        if not line.startswith("[HFI-PUB:"+owner+"] "):
            continue
        f={k:int(v,16) for k,v in re.findall(r"(\w+)=([0-9a-f]+)",line)}
        require(f["old"]==f["rd"] and f["cap"]==1024 and f["len"]==4 and
                f["pad"]==0 and f["hdr"]&0xfffff==0x41e and f["pc"]&65535==0xebc8,n)
        out.append(f)
    require(len(out)==19 and len({f["pc"] for f in out})==1,"publication count")
    base=out[-1]["pc"]-0x2bebc8
    context=[s.split("R9CTX ")[1].split() for s in log if "kd> R9CTX " in s]
    returned=[s.split("R9RET ")[1].split() for s in log if "kd> R9RET " in s]
    require(len(context)==len(returned)==1,"unique stop")
    pc,lr,thread,event=context[0]
    require(int(pc,16)==base+0x10920 and int(lr,16)==base+0x2bec5c and event=="497"
            and returned[0]==[lr,lr,thread,"102"],"timeout return")
    return out

def publisher():
    raw=(live/"hfi1r9/qcdxkm8250.signed.sys").read_bytes()
    require(hashlib.sha256(raw).hexdigest()=="b8c2e307f09e26a35fca7690f8d31b6a4d575e8dd78000c1c3f264a5ecc7dced","R9 hash")
    p=pefile.PE(data=raw,fast_load=True)
    cs=capstone.Cs(capstone.CS_ARCH_ARM64,capstone.CS_MODE_LITTLE_ENDIAN)
    code={a:op+" "+args for a,_,op,args in cs.disasm_lite(p.get_data(0x2beb98,0xc4),0x2beb98)}
    require([code[i] for i in range(0x2beba8,0x2bebcc,4)]==[
        "str w8, [x21, #0x2c]","dmb sy","ldr x21, [sp, #0x18]","mov w10, #1",
        "mov w1, #0","add x0, x20, #0x48","ldr x8, [x21, #0x18]",
        "add x9, x8, #0x1e, lsl #12","str w10, [x9, #0x650]"],"publisher")
    require(code[0x2beb98]=="dmb sy" and code[0x2bec28]=="cmp w23, #0x102"
            and code[0x2bec58]=="bl #0x10920","wait")

def analyze(blobs,head,pubs):
    h=struct.unpack_from("<36I",blobs["hfi-q118"])
    q=struct.unpack_from("<2048I",blobs["hfi-qdata"])
    t=list(struct.iter_unpack("<4I",blobs["gmu-log"]))
    require(len(t)==1024 and head["same_sampled_head"] and head["next_slot"]==30,"head")
    for key in ("before","after"):
        require(head[key]["next_slot"]==30 and head[key]["raw_register"]&65535==30,key)
    # Slot 29 was already reserved. Its timestamp and payload fit the old cycle.
    rows=t[30:]+t[:29]
    require(all(x[1]<y[1] for x,y in zip(rows,rows[1:])) and t[29][1]<t[30][1],"AO order")
    require(t[28][::2]==(35,10) and t[29][2:]==(tag+9,220) and
            t[30][2:]==(tag+2,220*65537) and t[28][3]==220,"boundary")
    entry=[i for i,x in enumerate(rows) if x[::2]==(33,tag+10)]
    require(len(entry)==36 and sum(x[::2]==(33,2) for x in rows)==36,"IRQ and RX counts")
    records={}
    next_rd=220
    for n,i in enumerate(entry):
        stop=entry[n+1] if n+1<len(entry) else len(rows)
        part=rows[i:stop]
        require([x[::2] for x in part[:9]]==[(33,tag+k) for k in (10,1,7,9,2,3,5,4)]+[(33,2)],i)
        ao,info,rd,wr,indices,length,header,stored,received=[x[3] for x in part[:9]]
        require(info==1 and rd==next_rd and wr==stored and indices==(wr<<16|rd),i)
        require(header==received==q[rd] and header>>20==n+2 and length==header>>8&255
                and wr==rd+((length+3)&~3),i)
        repeats=[j for j,x in enumerate(part) if x[::2]==(33,tag+8)]
        require(len(repeats)==1,i)
        j=repeats[0]
        require([(x[2],x[3]) for x in part[j:j+3]]==
                [(tag+8,wr),(tag+9,wr),(tag+2,wr*65537)],i)
        acks=[k for k in range(1024,2048,4) if q[k+1]==header]
        require(len(acks)==1 and q[acks[0]]&0xfffff==(0x10300|(header&255))
                and q[acks[0]+2]==0,i)
        records[header]=(ao,rd,wr,part[8][1])
        next_rd=wr
    require(next_rd==1000 and h[10:12]==(1000,1004) and h[22:24]==(152,152),"cursors")
    delays=[]
    for f in pubs[:-1]:
        ao,rd,wr,rx_time=records[f["hdr"]]
        require((rd,wr)==(f["rd"],f["wr"]) and f["ao"]<ao<rx_time,f)
        delays.append(ao-f["ao"])
    last=pubs[-1]
    require((last["hdr"],last["rd"],last["wr"])==(0x0260041e,1000,1004) and
            q[1000:1004]==(last["hdr"],1,255,2) and last["hdr"] not in q[1024:],"last vote")
    require(struct.unpack_from("<4I",blobs["waiter"],32)==(1,38,0,0),"waiter")
    require(pubs[-2]["hdr"]==0x0250041e and t[28][1]<last["ao"]<head["before"]["ao64_start"],"order")
    gaps=[b["ao"]-a["ao"] for a,b in zip(pubs,pubs[1:]) if b["hdr"]-a["hdr"]==1<<20]
    require(min(gaps)>0,"publication order")
    return (min(delays),max(delays),max(gaps[:-1]),gaps[-1],last["ao"]-t[28][1])

def fwt4b():
    prefix="fwt4b-post-20261118-"
    t=list(struct.iter_unpack("<4I",(runs/(prefix+"gmu-log.bin")).read_bytes()))
    markers=[i for i,x in enumerate(t) if x[::2]==(33,0x48464934)]
    rx=[x[3] for x in t if x[::2]==(33,2)]
    require(len(markers)==len(rx)==59 and len(t)==1024,"FWT4B counts")
    require(all(t[i][3]==1 and t[(i+1)%1024][::2]==(33,2) for i in markers),"marker/RX")
    q=struct.unpack_from("<1024I",(runs/(prefix+"hfi-qdata.bin")).read_bytes())
    h=struct.unpack_from("<12I",(runs/(prefix+"hfi-q118.bin")).read_bytes())
    pending=q[h[10]:h[11]:4]
    require(pending==(0x1360041e,0x1370041e,0x1380041e) and not set(pending).intersection(rx),"FWT4B pending")
    return len(markers)

if __name__=="__main__":
    publisher()
    head=read_json(live/"head-bracket.json")
    data=load_r9()
    pubs=publications(head["before"]["anchor"]["owner"])
    times=analyze(data,head,pubs)
    print("R9 six hashes verified. 36 IRQ -> indices -> header -> read update -> RX -> empty recheck. 36 Q1 echoes with status zero.")
    print("R9 19 publications, 18 paired. seq 26 pending in Q0 and waiter. No retained RX or ACK for seq 26.")
    print("AO ticks: publication to IRQ min/max, prior max consecutive gap, 25->26 gap, slot 28 to publication 26:",times)
    print("R9 reserved slot 29 excluded. Slot 28 word 4, slot 29 WR and slot 30 index pair agree on old index 220.")
    print("FWT4B marker/RX pairs",fwt4b(),"pending 136..138 absent from RX")
    for name,offset,value in [("gmu-log",29*16+4,0xb1221f22),("gmu-log",12*16+12,0x0260041e),
                              ("hfi-qdata",(1024+149)*4,0x0260041e),("waiter",36,0x25)]:
        edited=bytearray(data[name])
        struct.pack_into("<I",edited,offset,value)
        try:
            analyze({**data,name:edited},head,pubs)
        except ValueError:
            continue
        raise ValueError("unexpected acceptance: "+name)
    print("R9 publisher and timeout return verified. Four inconsistent in-memory fixtures rejected.")
    print("PASS")
