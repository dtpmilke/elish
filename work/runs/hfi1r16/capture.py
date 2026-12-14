"""Read the r16 diagnostic ring. Generate commands for an already held, pinned TDR stop."""
import argparse
import json
from pathlib import Path
import re
import struct

CODE = 0x35B000
RING = 0x35C000
MAGIC = b"R16IRQ02"
HEADER = 4096
ROW = 128
LOCK = 1 << 63
# Entries are allocated independently in each stream so unrelated IRQs cannot
# evict the last DMA notification. Head values count reservations, including drops.
STAGES = {
    "dispatch": (4096, ("adapter","engine","out","node","handler","os_handle")),
    "raw": (4096, ("engine","out","raw","mask")),
    "completed": (256, ("engine","out","page","fence")),
    "preempt": (256, ("engine","out","page","last_completed","fence")),
    "build": (1024, ("adapter","out","payload","node","flags")),
    "notify": (1024, ("adapter","os_handle","target","payload","type","fence","field_c","field_10")),
    "returned": (1024, ("adapter","os_handle","target","payload")),
}
RING_SIZE = HEADER + sum(capacity * ROW for capacity, fields in STAGES.values())


def decode(data):
    if len(data) != RING_SIZE or data[:8] != MAGIC:
        raise ValueError("Incomplete or foreign ring")
    version, stride, size, streams = struct.unpack_from("<4I", data, 8)
    if (version,stride,size,streams) != (2,ROW,RING_SIZE,len(STAGES)):
        raise ValueError("Wrong r16 record layout")
    adapter, engine, os_handle = struct.unpack_from("<3Q",data,0x40)
    result = dict(adapter=adapter,engine=engine,os_handle=os_handle,records={},coverage={})
    base = HEADER
    for index,(name,(capacity,fields)) in enumerate(STAGES.items()):
        head, = struct.unpack_from("<Q",data,0x100+8*index)
        if head & LOCK:
            raise ValueError("Invalid ticket counter")
        low = max(1,head-capacity+1)
        rows = []
        for ticket in range(low,head+1):
            offset = base + (ticket % capacity)*ROW
            commit, counter, cpu, frequency = struct.unpack_from("<4Q",data,offset)
            if commit != ticket:
                continue
            values = struct.unpack_from("<" + "Q"*len(fields), data, offset+32)
            row = dict(zip(fields,values),ticket=ticket,counter=counter,cpu=cpu,frequency=frequency)
            if name=="notify":
                if row["type"] == 1:
                    row["node"]=row["field_c"]
                elif row["type"] == 2:
                    row.update(node=row["field_10"], last_completed=row["field_c"])
            rows.append(row)
        result["records"][name]=rows
        result["coverage"][name]=dict(head=head,first_retained_ticket=low,capacity=capacity,
                                     holes=min(head,capacity)-len(rows),wrapped=head>capacity)
        base += ROW*capacity
    return result


def stop_commands(binary_path):
    path = str(Path(binary_path).resolve())
    if not re.fullmatch(r"[A-Za-z]:[\\/][\w.\\/-]+",path,re.ASCII):
        raise ValueError("Use a plain absolute path for the KD binary")
    def sidecar(name):
        source=Path(path)
        return str(source.with_name(source.stem+"-"+name+".bin"))
    mod="qcdxkm8250"
    # t10..t17 are private to this already-stopped command group.
    ring=f"({mod}+0x{RING:x})"
    sample = (
        f'r @$t10=poi({ring}+0x40); r @$t11=poi({ring}+0x48); '
        '.if ((@$t10 != 0) & (@$t11 != 0) & ($vvalid(@$t10,0x670) != 0) & ($vvalid(@$t11,0x1260) != 0)) { '
        'r @$t12=poi(@$t10+8); r @$t13=poi(@$t11+0x298); '
        '.if ((poi(@$t10+0x638)==@$t11) & (poi(@$t10+0x668)==qcdxkm8250+0x17f80) & '
        '(poi(@$t11+0x1258)==qcdxkm8250+0x1d1c0) & (poi(@$t11+0x1230)==qcdxkm8250+0x1d060) & '
        '($vvalid(@$t12,0x48) != 0) & (@$t13 != 0) & ($vvalid(@$t13,0x14) != 0)) { '
        'r @$t14=poi(@$t12+0x40); .if ((@$t14 != 0) & ($vvalid(@$t14,0xfc8) != 0)) { .if ('
        '(dwo(@$t14+0x10)==0x74727044) & (dwo(@$t14+0x14)==2)) { '
        'r @$t15=poi(@$t14+0xfc0); r @$t16=poi(@$t10+0x80); '
        '.printf "R16STAT A=%p H=%p D=%p E=%p OS_TDR_ADAPTER=%p PAGE=%p CURRENT=%x PREEMPT=%x CALLBACK=%p EXPECTED_CALLBACK=%p\\n", '
        '@$t10,@$t11,@$t12,@$t14,@$t15,@$t13,dwo(@$t13+8),dwo(@$t13+0x10),@$t16,dxgkrnl!DxgNotifyInterruptCB; '
        f'.if ((@$t16==dxgkrnl!DxgNotifyInterruptCB) & (poi({ring}+0x50)==@$t12)) {{ '
        f'.writemem {sidecar("fences")} @$t13+8 L0xc; '
        f'.writemem {sidecar("port")} @$t14+0xfc0 L0x8; '
        f'.writemem {sidecar("callback")} @$t10+0x80 L0x8 '
        '} .else { .echo R16STAT_INVALID_CALLBACK_OR_HANDLE } ' 
        '} .else { .echo R16STAT_INVALID_PORT_DEVICE } } .else { .echo R16STAT_INVALID_PORT_POINTER } '
        '} .else { .echo R16STAT_INVALID_ENGINE_BINDING } '
        '} .else { .echo R16STAT_NO_ADAPTER_BINDING }'
    )
    return [f'.if (poi({ring})==0x{int.from_bytes(MAGIC,"little"):x}) {{ {sample} }} .else {{ .echo R16STAT_WRONG_IMAGE }}',
            f'.writemem {path} {mod}+0x{RING:x} L0x{RING_SIZE:x}']


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ring",type=Path)
    parser.add_argument("--out",type=Path,required=True)
    args=parser.parse_args()
    args.out.write_text(json.dumps(decode(args.ring.read_bytes()),indent=2),encoding="utf-8")
