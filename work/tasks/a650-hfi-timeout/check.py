"""Read archived QCDX queues and error rings. No device I/O."""
from pathlib import Path
import hashlib
import re
import struct
import sys

tasks = Path(__file__).resolve().parents[1]
runs = tasks.parent / "runs"
sys.path.insert(0, str(tasks/"a650-pep-id"))
from inspect_pep import cs, load

def require(ok, label):
    if not ok:
        raise ValueError(label)

def timer():
    pe, buf, digest = load("QCDX")
    require(digest=="30D72E11DC727BF30CD55786F6908720338BCEA988383E924CEE0F9B446F26B6",digest)
    pe.parse_data_directories(directories=[1])
    imports = {i.address-pe.OPTIONAL_HEADER.ImageBase:i.name
               for lib in pe.DIRECTORY_ENTRY_IMPORT for i in lib.imports}
    ticks, = struct.unpack_from("<q",buf,0x2bed08)
    require(imports[0x14a370]==b"KeWaitForSingleObject" and ticks==-10000000,"wait")
    print("QCDX",digest,imports[0x14a370].decode(),ticks,"x100ns")
    for pc, expected in {
        0x2bdc70:"mov w8, #0x41e",0x2bdc98:"bl #0x2be938",
        0x2bdcb0:"ldr w1, [sp, #0x34]",0x2bdcc8:"mov w0, #0xc88",
        0x2bea74:"orr w8, w9, w10, lsl #20",0x2bea84:"lsr w8, w8, #0x14",
        0x2bea88:"stp w9, w8, [x19, #0x20]",0x2bebf8:"cbz x19, #0x2bece8",
        0x2bebfc:"ldr x8, #0x2bed08",0x2bec00:"str x8, [sp, #0x20]",
        0x2bec04:"adrp x8, #0x14a000",0x2bec08:"ldr x8, [x8, #0x370]",
        0x2bec0c:"add x4, sp, #0x20",0x2bec20:"blr x8",
        0x2bec28:"cmp w23, #0x102",0x2bec2c:"b.ne #0x2bece8",
        0x2bec38:"str w9, [x21, #0x196c]",0x2bec3c:"ldr w1, [x19, #0x24]",
        0x2bec54:"mov w0, #0x497",0x1ba90:"tbz w10, #0, #0x1bad4",
        0x1baa8:"mov w0, #0xbd3",
    }.items():
        _,_,op,args=next(cs.disasm_lite(buf[pc:pc+4],pc))
        require(op+" "+args==expected,hex(pc))
    print("ARM64 wait, 497, vote C88 and BD3 branches verified")

def boundary(headers, data):
    h=struct.unpack_from("<36I",headers)
    require(h[3]==h[15]==1024 and h[13]-h[1]==4096,"queue geometry")
    r,w,a,b=h[10],h[11],h[22],h[23]
    require(all(0<=v<1024 and v%4==0 for v in (r,w,a,b)),"indices")
    require(a==b and r!=w,"expected empty Q1 and nonempty Q0")
    q=struct.unpack_from("<2048I",data)
    prev=q[(r-4)%1024]
    j=1024+(a-4)%1024
    ack,echo,status=q[j:j+3]
    require(ack&0xfffff==0x10300|(prev&255) and echo==prev and status==0,"previous echo")
    pending=[]
    for n in range((w-r)%1024//4):
        off=(r+4*n)%1024
        cmd,one,perf,bw=q[off:off+4]
        seq=cmd>>20
        require(cmd&0xfffff==0x41e and one==1 and seq==((prev>>20)+n+1)%4096,"vote")
        require(cmd not in q[1024:],"pending header present in Q1")
        pending.append((seq,perf,bw))
    return r,w,a,prev,ack,pending

def pairs(ring):
    records=sorted(struct.iter_unpack("<10I",ring),key=lambda e:e[2])
    return [x[4] for x,y in zip(records,records[1:]) if x[-1]==0x497 and y[-1]==0xc88
            and y[2]==x[2]+1 and x[4]==y[4] and (x[3]-0x2bec5c)%65536==0
            and (y[3]-0x2bdcd0)%65536==0 and x[3]-0x2bec5c==y[3]-0x2bdcd0]

stops = {"as1":"as1-kd-full.log", "e1dg":"e1dg-kd.log", "fwt2a-fwt2":"fwt2a-kd-full.log",
         **{n+"-20261118":n+"-20261118-kd.log" for n in ("fwt3c","fwt4a","ret1")}}

def stop_seq(name):
    log=(runs/stops[name]).read_bytes().decode(errors="replace").replace("\r\n","\n")
    # Some saved transcripts start with the preceding run. Use only the final stop.
    before,mark,tail=log.rpartition("qcdxkm8250+0x2bec38:\n")
    # RESULT-FWT2.md records the host's fwt2a- prefix added after capture.
    prefix="fwt2" if name=="fwt2a-fwt2" else name
    require(mark and prefix+"-hfi-q118.bin" in tail,name+" capture")
    match=re.search(r"\[HFI-REQUEST-FLAG-SEQ-REPLY\]\n\S+ +00000001 ([0-9a-f]{8}) 00000000 00000000",tail)
    require(match,name+" waiter")
    return int(match[1],16)

def main():
    timer()
    seen={}
    matches=groups=waiters=total=0
    for f in sorted(runs.glob("*-hfi-q118.bin")):
        name=f.name[:-len("-hfi-q118.bin")]
        rings=list(runs.glob(name+"-ring-*-l0.bin"))
        require(len(rings)==1,name)
        headers=f.read_bytes()[:144]
        data=(runs/(name+"-hfi-qdata.bin")).read_bytes()[:12288]
        ring=rings[0].read_bytes()
        require((len(headers),len(data),len(ring))==(144,12288,10240),name)
        digest=hashlib.sha256(headers+data+ring).hexdigest()
        if digest in seen:
            print(name,"duplicate of",seen[digest],digest)
            continue
        seen[digest]=name
        r,w,a,prev,ack,pending=boundary(headers,data)
        total+=len(pending)
        logged=pairs(ring)
        overlap=[seq for seq,_,_ in pending if seq in logged]
        if overlap:
            require(logged[-len(overlap):]==overlap==[x[0] for x in pending[:len(overlap)]],name)
            matches+=len(overlap)
            groups+=1
        waiting="-"
        if name in stops:
            seq=stop_seq(name)
            require(seq==pending[-1][0] and seq not in logged,name+" pending timeout")
            waiting=hex(seq)
            waiters+=1
        print(name,f"Q0={r:x}->{w:x} Q1={a:x} prev={prev:08x} ACK={ack:08x} echo=exact status=0",
              "pending(seq:perf/bw)",*(f"{s:x}:{p:x}/{b:x}" for s,p,b in pending),
              "matched",*(f"{s:x}" for s in overlap),"stopped",waiting)
    print("distinct",len(seen),"pending",total,"with matched pairs",groups,"votes",matches,"pre-log stops",waiters)
    rows=(runs/"e1cw-brk-ring.txt").read_text().splitlines()
    paired=[]
    for x,y in zip(rows,rows[1:]):
        m=re.search(r"callerRVA=2bec5c ID=497 args=([0-9a-f]+) ",x)
        if m and f"callerRVA=2bdcd0 ID=c88 args={m[1]} " in y:
            paired.append(int(m[1],16))
    require(paired==[0x39,0x3a,0x3b],"E1cw")
    print("E1cw 497/C88 pairs",*map(hex,paired),"no matching Q0/Q1 snapshot in this set")
    print("PASS")

if __name__=="__main__":
    main()
