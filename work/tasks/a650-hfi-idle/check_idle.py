"""Read-only comparison of archived HFI requests with a matched prefix."""
from pathlib import Path
import hashlib
import struct
import sys

tasks=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(tasks/"a650-hfi-irq"))
from check_irq import load_r9, read_json, live, publications, analyze, require, runs

def parse(words, limit):
    offsets=[]
    pos=0
    while pos<limit:
        header=words[pos]
        size=(header>>8)&255
        require(size>0 and header>>20==len(offsets),"command order")
        offsets.append(pos)
        pos+=(size+3)&~3
    require(pos==limit,"alignment")
    return offsets

def compare(a,b):
    q=struct.unpack_from("<2048I",a)
    offsets=parse(q,1004)
    require(len(offsets)==39 and offsets[-1]==1000,"prefix length")
    require(a[:4016]==b[:4016] and a[4096:4704]==b[4096:4704],"prefix mismatch")
    for seq,offset in enumerate(offsets[:-1]):
        ack,echo,status=struct.unpack_from("<3I",a,4096+16*seq)
        require(ack&0xfffff==(0x10300|(q[offset]&255)) and echo==q[offset] and status==0,seq)
    require(q[996:1004]==(0x0250041e,1,255,1,0x0260041e,1,255,2),"BW1->2")
    require(struct.unpack_from("<3I",b,4704)==(0xe1031e,0x260041e,0),"FWT2A reply")
    require(struct.unpack_from("<3I",b,4720)==(0xf1031e,0x270041e,0),"FWT2A next reply")
    sleep=[i for i,k in enumerate(offsets) if q[k]&0xfffff==0x321]
    require(sleep==[8,14,23],"slumber list")
    require(all(q[offsets[i+1]]&0xfffff==0xa003 for i in sleep),"restart packet")
    return [q[k] for k in offsets]

def cycles(rows,headers,begin,end):
    seq=[(i,r[3]) for i,r in enumerate(rows) if r[::2]==(33,2)]
    require([v for i,v in seq]==headers[begin:end],"RX sequence")
    pos={v>>20:i for i,v in seq}
    starts=[i for i,r in enumerate(rows) if r[::2]==(33,1) and r[3]==0xabababa0]
    for s in (8,14,23):
        require(sum(pos[s]<i<pos[s+1] for i in starts)==1,"restart")
    require(not any(i>pos[24] for i in starts),"unexpected restart")
    return pos

def main():
    r=load_r9()
    head=read_json(live/"head-bracket.json")
    pub=publications(head["before"]["anchor"]["owner"])
    analyze(r,head,pub)
    def fwt(suffix):
        return (runs/("fwt2a-fwt2-"+suffix+".bin")).read_bytes()
    a,b=r["hfi-qdata"],fwt("hfi-qdata")
    headers=compare(a,b)
    print("identical Q0 seq 00..26 (4016 bytes)",hashlib.sha256(a[:4016]).hexdigest())
    print("identical Q1 seq 00..25 (608 bytes)",hashlib.sha256(a[4096:4704]).hexdigest())
    print("Q0 first differing DWORD",next(i for i in range(1024) if a[i*4:i*4+4]!=b[i*4:i*4+4]))
    hh=struct.unpack_from("<36I",fwt("hfi-q118"))
    require(hh[10:12]==(1008,0) and hh[22:24]==(160,160),"FWT2A cursors")
    t=list(struct.iter_unpack("<4I",r["gmu-log"]))
    t=t[30:]+t[:29]
    u=list(struct.iter_unpack("<4I",fwt("gmu-log")[:16384]))
    require(all(any(x) for x in u[:659]) and not any(any(x) for x in u[659:]),"FWT2A occupied slots")
    u=u[:659]
    require(all(0<(y[1]-x[1])%2**32<2**31 for x,y in zip(u,u[1:])),"FWT2A order")
    x=cycles(t,headers,2,38)
    y=cycles(u,headers+[0x270041e],0,40)
    print("both: PREPARE_SLUMBER 08,0e,17 each with restart marker before next RX; none after RX 18")
    print("R9 RX25 slot",(x[37]+30)%1024,"FWT2A RX25/26/27 slots",y[37],y[38],y[39])
    require(t[x[37]+11][2:]==(3,0xd1031e) and u[y[37]+8][2:]==(3,0xd1031e),"ACK25")
    require(u[y[38]+8][2:]==(3,0xe1031e) and u[y[39]+8][2:]==(3,0xf1031e),"ACK26/27")
    require(t[-1][::2]==u[y[38]-1][::2]==(35,10),"state marker")
    require(pub[-2]["hdr"]==headers[37] and pub[-1]["hdr"]==headers[38],"publication")
    for label,delta in [
        ("R9 host pub25 -> pub26",pub[-1]["ao"]-pub[-2]["ao"]),
        ("R9 GMU RX25 -> host pub26",pub[-1]["ao"]-t[x[37]][1]),
        ("R9 last visible 23/A -> host pub26",pub[-1]["ao"]-t[-1][1]),
        ("FWT2A GMU RX25 -> RX26",u[y[38]][1]-u[y[37]][1]),
        ("FWT2A last 23/A -> GMU RX26",u[y[38]][1]-u[y[38]-1][1]),
        ("FWT2A GMU RX26 -> ACK26",u[y[38]+8][1]-u[y[38]][1])]:
        print(label,delta,"ticks",f"{delta/19200000:.9f} s")
    for off in (4,4008,4700,4708):
        changed=bytearray(b)
        changed[off]^=1
        try:
            compare(a,changed)
        except ValueError:
            continue
        raise ValueError("missed modified data")
    print("PASS: four altered in-memory controls rejected")

if __name__=="__main__":
    main()
