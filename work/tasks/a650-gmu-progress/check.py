"""Correlate local GMU records with HFI queue snapshots. Never infer a full ring's head."""
from pathlib import Path
import hashlib
import sys
import struct

tasks=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(tasks/"a650-hfi-timeout"))
from check import boundary, pairs, require, runs

def rx(row):
    return row[0]==0x21 and row[2]==2

def ack(row):
    return row[0]==0x21 and row[2]==3 and (row[3]&0xfffff)==0x1031e

def tail(rows):
    return (len(rows)==4 and ack(rows[0]) and rows[1][::2]==(0x23,0x10d)
            and rows[2][::2]==(0x26,0x3000) and rows[3][::2]==(0x23,10))

def forward(rows):
    return all(0<(y[1]-x[1])%2**32<2**31 for x,y in zip(rows,rows[1:]))

def control(name,t,q,seq,bw):
    """Two consecutive bandwidth requests with retained matching replies."""
    positions=[]
    for s,level in ((seq,bw),(seq+1,bw+1)):
        cmd=s<<20|0x41e
        tx=[i for i in range(0,1024,4) if q[i:i+4]==(cmd,1,255,level)]
        replies=[i for i in range(1024,2048,4) if q[i]&0xfffff==0x1031e and q[i+1:i+3]==(cmd,0)]
        reads=[i for i,x in enumerate(t) if rx(x) and x[3]==cmd]
        require(len(reads)==len(tx)==len(replies)==1,name+" control")
        j=reads[0]
        require(tail(t[j+8:j+12]) and t[j+8][3]==q[replies[0]] and t[j+10][3]==level,name+" control ACK")
        positions.append((tx[0],replies[0]-1024,j))
    first,second=positions
    require(tuple(b-a for a,b in zip(first,second))==(4,4,12) and
            forward(t[first[2]:second[2]+12]),name+" control chronology")
    print("CONTROL",name,f"BW {bw}->{bw+1} seq {seq:x}->{seq+1:x} (Q0,Q1,RX) decimal",positions)

def gaps(name,t,q,logged):
    # Only physical neighbours within a file, bounded on both sides by actual RX.
    received=[i for i,x in enumerate(t) if rx(x)]
    results=[]
    for i,j in zip(received,received[1:]):
        first,last=t[i][3],t[j][3]
        distance=((last>>20)-(first>>20))%4096
        if not 2<=distance<=16 or not forward(t[i:j+1]):
            continue
        missing=[((first>>20)+n)%4096 for n in range(1,distance)]
        if not any(logged[k:k+len(missing)]==missing for k in range(len(logged))):
            continue
        require(all(row[3]>>20 not in missing for row in t if rx(row)),name+" RX collision")
        msg=[s<<20|0x41e for s in missing]
        headers=[first,*msg,last]
        slots=[k for k in range(0,1024,4)
               if all(q[(k+4*n)%1024]==h for n,h in enumerate(headers))]
        require(len(slots)==1 and all(h not in q[1024:] for h in msg),name+" Q0/Q1")
        base=slots[0]
        require(all(q[(base+4*n+1)%1024]==1 for n in range(1,distance)),name+" vote")
        require(tail(t[j-9:j-5]) and t[j-5][::2]==(33,1) and t[j-5][3]==0xabababa0
                and last&0xfffff==0xa003,name+" restart")
        votes=[(q[(base+4*n+2)%1024],q[(base+4*n+3)%1024]) for n in range(distance)]
        print("GAP",name,f"GMU slots {i}..{j}, RX {first:08x} -> {last:08x}, restart slot {j-5}",
              f"Q0 @{base:x} previous perf/bw {votes[0][0]:x}/{votes[0][1]:x}",
              *(f"{s:x}:{p:x}/{b:x}" for s,(p,b) in zip(missing,votes[1:])))
        results.extend(missing)
    return results

def main():
    files=sorted(runs.glob("*-hfi-q118.bin"))+[
        runs/"hfi1r8/capture/hfi1-hfi-q118.bin",runs/"hfi1r9/live/capture/hfi1r9-hfi-q118.bin"]
    seen=set()
    controls=0
    skipped=0
    for f in files:
        name=f.name[:-len("-hfi-q118.bin")]
        def get(s):
            return f.with_name(name+"-"+s+".bin").read_bytes()
        h=f.read_bytes()[:144]
        data=get("hfi-qdata")[:12288]
        journal=get("gmu-log")[:16384]
        digest=hashlib.sha256(h+data+journal).hexdigest()
        if digest in seen:
            print(name,"duplicate")
            continue
        seen.add(digest)
        r,w,_,prev,reply,pending=boundary(h,data)
        if name in ("hfi1","hfi1r9"):
            require(struct.unpack_from("<4I",get("waiter"),32)==(1,pending[0][0],0,0),name)
        q=struct.unpack_from("<2048I",data)
        t=list(struct.iter_unpack("<4I",journal))
        require(len(t)==1024,name)
        if name=="fwt3c-20261118":
            control(name,t,q,0x23,1)
        if name=="as6":
            control(name,t,q,0xd2,2)
        nz=sum(any(x) for x in t)
        if nz<1024:
            require(all(any(x) for x in t[:nz]) and forward(t[:nz]),name+" prefix")
        starts=[i for i,x in enumerate(t) if rx(x) and x[3]==prev]
        require(len(starts)==1,name+" prev")
        require(not any(rx(row) and row[3] in {s<<20|0x41e for s,_,_ in pending} for row in t),name+" pending RX")
        i=starts[0]
        end=i+1
        while end<nz and not rx(t[end]) and forward(t[end-1:end+1]):
            end+=1
        hits=[j for j in range(i+1,end) if t[j][0]==33 and t[j][2:]==(3,reply)]
        count=0
        for k in range(nz-4):
            chunk=t[k:k+5]
            if tail(chunk[:4]) and rx(chunk[4]) and forward(chunk):
                count+=1
        controls+=count
        print(name,"prefix" if nz<1024 else "full",f"RX[{i}]={prev:08x} prev={q[(r-2)%1024]:x}/{q[(r-1)%1024]:x} first_pending={q[r]:08x} perf/bw={q[r+2]:x}/{q[r+3]:x}",
              "ACK",hits,"BW-tail",bool(hits and tail(t[hits[0]:hits[0]+4])),
              f"local end[{end-1}]={t[end-1][0]:x}/{t[end-1][2]:x}/{t[end-1][3]:x}",
              "tail->RX controls",count)
        rings=list(f.parent.glob(name+"-ring-*-l0.bin"))
        if len(rings)==1:
            skipped+=len(gaps(name,t,q,pairs(rings[0].read_bytes())))
    print("unique",len(seen),"matched gap requests",skipped,"immediate RX controls",controls)
    require(skipped==15 and controls>0,"coverage")
    print("PASS")

if __name__=="__main__":
    main()
