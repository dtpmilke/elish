"""Execute the CP capture commands on an offline CDB ARM64 minidump."""
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

from cp_queue import HERE, R16, capture_commands, read_capture

sys.path.insert(0, str(R16))
from verify_trigger import fixture


def attach_queue(dmp, ring):
    data = bytearray(dmp.read_bytes())
    streams, directory = struct.unpack_from('<II', data, 8)
    for i in range(streams):
        slot = directory + 12*i
        kind, size, mem = struct.unpack_from('<III', data, slot)
        if kind == 5:
            break
    else:
        raise ValueError('Missing MemoryListStream')
    count, = struct.unpack_from('<I', data, mem)
    regions = dict((va, offset) for va, length, offset in
                   struct.iter_unpack('<QII', data[mem+4:mem+size]))
    h, f = regions[0x60010000], regions[0x60040000]
    struct.pack_into('<II', data, h+0x78, 0xdeadbeef, 1)
    struct.pack_into('<QQ', data, h+0x290, 0x8000000000, 0x60040000)
    struct.pack_into('<QQQ', data, h+0x12c8, 0x61000000, 0x8000008000, 0x62000000)
    struct.pack_into('<Q', data, h+0x19e8, 0x60040018)
    struct.pack_into('<I', data, f+0x18, 0x25)
    header = struct.pack('<4I', 0x4000, 0x21, 0x39, 17)
    extra = struct.pack('<QIIQII', 0x61000000, len(header), len(data),
                        0x62000000, len(ring), len(data)+len(header))
    data.extend(header+ring)
    memlist = struct.pack('<I', count+2)+data[mem+4:mem+size]+extra
    struct.pack_into('<III', data, slot, kind, len(memlist), len(data))
    data.extend(memlist)
    dmp.write_bytes(data)


def bind_collector(dmp):
    data = bytearray(dmp.read_bytes())
    size, directory = struct.unpack_from('<II', data, 8)
    streams = {kind: (length, loc) for kind,length,loc in
               struct.iter_unpack('<III',data[directory:directory+12*size])}
    length, mem = streams[5]
    ram = {va: offset for va, _, offset in struct.iter_unpack('<QII',data[mem+4:mem+length])}
    x25 = 0x60020000
    q, h, d, stack = (ram[x] for x in (0x40000000, 0x60010000, x25, 0x30000000))
    struct.pack_into('<I',data,q+0x190a4,0x52800037)
    struct.pack_into('<Q',data,q+0x14c288,0x4001fc60)
    struct.pack_into('<Q',data,h+0x13b8,x25)
    struct.pack_into('<Q',data,d,0x4014c270)
    struct.pack_into('<Q',data,d+0x20,0x60010010)
    struct.pack_into('<QIIIIQIIQII',data,stack+0x78,
                     0x8000008000,0x46,0x35,0x4000,0x10d,0x12345000,0x12,0,0x23456000,0x43,0)
    _, exc = streams[6]
    ctx, = struct.unpack_from('<I',data,exc+164)
    struct.pack_into('<Q',data,ctx+8+25*8,x25)
    struct.pack_into('<Q',data,ctx+264,0x400190a4)
    struct.pack_into('<Q',data,exc+24,0x400190a4)
    dmp.write_bytes(data)


def verify():
    debugger = Path(os.environ.get('R16_CDB',
        str(Path(os.environ['ProgramFiles'])/'WindowsApps/Microsoft.WinDbg_1.2610.1001.0_x64__8wekyb3d8bbwe/amd64/cdb.exe')))
    with tempfile.TemporaryDirectory(dir=HERE) as temp:
        dest = Path(temp)
        dmp = dest/'event.dmp'
        payload = (R16/'prepared-01/event540.bin').read_bytes()
        fixture(dmp, payload)
        ring = bytes(range(256))*256
        attach_queue(dmp, ring)
        commands = dest/'queue.kd'
        commands.write_text('\n'.join(['r @$t10=60000000','r @$t11=60010000',
            'r @$t13=60040000','r @$t14=60030000',*capture_commands(dest),'q','']),encoding='ascii')
        proc = subprocess.run([debugger,'-z',dmp,'-sins','-y',HERE.parents[2]/'data/kd/sym','-cf',commands],
                              capture_output=True, timeout=45)
        if proc.returncode or not (dest/'cp-header-after.bin').is_file():
            raise RuntimeError(proc.stdout.decode(errors='replace')[-3500:])
        result = read_capture(dest)
        if ((dest/'cp-ring.bin').read_bytes()!=ring or not result['samples_agree']
                or result['before']['rptr_shadow']!=0x25 or result['before']['software_wptr']!=0x39):
            raise RuntimeError('Captured CP state mismatch')
        bind_collector(dmp)
        from prepare import add_cp_register_trace
        (dest/'preset.kd').write_text('',encoding='ascii')
        (dest/'on-post.kd').write_text('.if (1) { .echo STOP; bc 24 }',encoding='ascii')
        add_cp_register_trace(dest)
        # File-backed dumps cannot continue. Exercise the identical guard/printf.
        trace = (dest/'on-cp-regs.kd').read_text().strip()
        if not trace.endswith('; gc'):
            raise ValueError('Expected a trace-and-continue action')
        commands.write_text(trace[:-4]+'\nq\n', encoding='ascii')
        proc = subprocess.run([debugger,'-z',dmp,'-sins','-y',HERE.parents[2]/'data/kd/sym','-cf',commands],
                              capture_output=True, timeout=45)
        text = proc.stdout.decode(errors='replace')
        rows = [line for line in text.splitlines() if line.startswith('R17_CP_REGS H=')]
        if len(rows)!=1 or 'WPTR=46 RPTR=35 CAP=4000 CTL=10d' not in rows[0] or 'REM2=43' not in rows[0]:
            raise RuntimeError(text[-3000:])
        return dict(binding='real r16 event540; synthetic CP memory', collector=rows[0], **result)


if __name__ == '__main__':
    print(json.dumps(verify(), indent=2))
