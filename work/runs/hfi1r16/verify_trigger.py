"""Run the r16 trigger action on offline ARM64 dumps populated from each r15 ETL."""
import json
import os
from pathlib import Path
import struct
import subprocess
import tempfile

import pefile
from trigger import HERE, CALL_RVA, DESCRIPTOR, RSDS, SYSTEM_IMAGE, boundary, generate
from capture import HEADER, MAGIC, RING, RING_SIZE, ROW, STAGES, stop_commands
from compare import compare


def fixture(path, payload, post=False):
    pe = pefile.PE(str(SYSTEM_IMAGE))
    system_base, stack = 0x10000000, 0x30000000
    out = bytearray(32+5*12)
    directory = []

    def store(data):
        out.extend(bytes(-len(out) % 8))
        offset = len(out)
        out.extend(data)
        return offset

    def stream(kind, data):
        directory.append((kind, len(data), store(data)))

    stream(7,struct.pack('<HHHBBIIIIIHH',12,0,0,1,1,10,0,26100,2,0,0,0)+bytes(24))
    ctx = bytearray(912)
    struct.pack_into('<I',ctx,0,0x00400007)
    post_pc=json.loads((HERE/'candidate/manifest.json').read_bytes())['post_preempt_rva']
    pc = 0x40000000+post_pc if post else system_base+CALL_RVA
    for reg, value in ((1,system_base+DESCRIPTOR),(3,8),(4,stack+0x20),(19,0x50012a30),(20,0x60000000)):
        struct.pack_into('<Q',ctx,8+reg*8,value)
    struct.pack_into('<QQ',ctx,256,stack,pc)
    loc = struct.pack('<II',len(ctx),store(ctx))
    stream(3,struct.pack('<IIIIIQQII',1,0x1234,0,0x20,0,0x200000,stack,0,0)+loc)
    qbase, dxbase = 0x40000000,0x50000000
    a,h,d,e,page = (0x60000000+i*0x10000 for i in range(5))
    qmod = bytearray(RING+RING_SIZE)
    def example_ring(packets):
        data = bytearray(RING_SIZE)
        data[:8] = MAGIC
        struct.pack_into('<4I',data,8,2,ROW,RING_SIZE,len(STAGES))
        struct.pack_into('<3Q',data,0x40,a,h,d)
        info = boundary(payload)
        for packet,(kind,fence) in enumerate(packets):
            out, ptr = 0x81000000,0x82000000
            bits = 1<<20 if kind==1 else 1<<13
            values = {'dispatch':(a,h,out,0,qbase+0x17f80,d),
                      'raw':(h,out,bits,bits),
                      'build':(a,out,ptr,0,4 if kind==2 else 1),
                      'notify':(a,d,dxbase+0x12a30,ptr,kind,fence,info['completed'] if kind==2 else 0,0),
                      'returned':(a,d,dxbase+0x12a30,ptr)}
            values['completed' if kind==1 else 'preempt'] = ((h,out,page,fence) if kind==1
                                                             else (h,out,page,info['completed'],fence))
            offset = HEADER
            for i,(stage,(capacity,_)) in enumerate(STAGES.items()):
                if stage in values:
                    head_off = 0x100+8*i
                    ticket = struct.unpack_from('<Q',data,head_off)[0]+1
                    struct.pack_into('<Q',data,head_off,ticket)
                    row = (ticket,100*packet+i+1,7,19200000,*values[stage])
                    struct.pack_into('<'+'Q'*len(row),data,offset+(ticket%capacity)*ROW,*row)
                offset += capacity*ROW
        return data
    completed=boundary(payload)['completed']
    packets=[(1,completed)]
    tail=example_ring(packets+[(1,completed+1),(2,completed+2)])
    qmod[RING:RING+RING_SIZE] = tail if post else example_ring(packets)
    dx = pefile.PE(str(HERE.parents[1]/'tasks/gpu-ring-probe-20261111/dxgk/bin/dxgkrnl.sys'))
    stack_data=bytearray(payload+bytes(4096-len(payload)))
    if post:
        struct.pack_into('<I',stack_data,0x30,2)
    regions = [(system_base,pe.get_memory_mapped_image()),(stack,stack_data),
               (qbase,qmod),(dxbase,dx.get_memory_mapped_image())]
    memory = {v:bytearray(0x2000) for v in (a,h,d,e,page)}
    info = boundary(payload)
    for addr,off,val in ((a,8,d),(a,0x638,h),(a,0x668,qbase+0x17f80),(a,0x80,dxbase+0x12a30),
                         (h,0x1258,qbase+0x1d1c0),(h,0x1230,qbase+0x1d060),(h,0x298,page),
                         (d,0x40,e),(e,0xfc0,info['adapter'])):
        struct.pack_into('<Q',memory[addr],off,val)
    struct.pack_into('<II',memory[e],0x10,0x74727044,2)
    struct.pack_into('<I',memory[page],8,info['completed'])
    regions.extend(memory.items())
    stream(5,struct.pack('<I',len(regions))+b''.join(struct.pack('<QII',va,len(d),store(d)) for va,d in regions))
    modules = []
    for name,base,image,size in [('dxgmms2',system_base,pe,pe.OPTIONAL_HEADER.SizeOfImage),
                                 ('dxgkrnl',dxbase,dx,dx.OPTIONAL_HEADER.SizeOfImage),
                                 ('qcdxkm8250',qbase,None,len(qmod))]:
        label = (name+'.sys').encode('utf-16le')
        name_loc = store(struct.pack('<I',len(label))+label+bytes(2))
        cv = b''
        if image:
            dbg = image.DIRECTORY_ENTRY_DEBUG[0].struct
            cv = image.get_data(dbg.AddressOfRawData,dbg.SizeOfData)
        modules.append(struct.pack('<QIIII',base,size,image.OPTIONAL_HEADER.CheckSum if image else 0,
                                   image.FILE_HEADER.TimeDateStamp if image else 0,name_loc)+bytes(52)
                       + struct.pack('<II',len(cv),store(cv))+bytes(24))
    stream(4,struct.pack('<I',len(modules))+b''.join(modules))
    exc = struct.pack('<IIQQII',0x80000003,0,0,pc,0,0)+bytes(120)
    stream(6,struct.pack('<II',0x1234,0)+exc+loc)
    struct.pack_into('<IIIIIIQ',out,0,0x504d444d,0xa793,len(directory),32,0,0,0)
    for i,entry in enumerate(directory):
        struct.pack_into('<III',out,32+i*12,*entry)
    path.write_bytes(out)
    return tail


def verify():
    apps = Path(os.environ['ProgramFiles'])/'WindowsApps'
    debugger = Path(os.environ.get('R16_CDB', apps/'Microsoft.WinDbg_1.2610.1001.0_x64__8wekyb3d8bbwe/amd64/cdb.exe'))
    symbol_path = str(HERE.parents[2]/'data/kd/sym')
    output = []
    for run, report in [('live-01','queue-disk.json'),('live-02','queue-final.json')]:
        src = json.loads((HERE.parent/'hfi1r15'/run/report).read_bytes())
        e = src['engine_timeout']
        payload = struct.pack('<IIQQQ',e['node'],e['engine'],int(e['adapter'],16),
                              e['hw_last_completed'],e['hw_last_submitted'])
        with tempfile.TemporaryDirectory(dir=HERE) as tmpdir:
            tmp = Path(tmpdir)
            post = fixture(tmp/'event.dmp',payload)
            folder = tmp/'capture'
            ring_file = folder/'ring.bin'
            generate(folder, stop_commands(ring_file))
            commands = tmp/'commands.txt'
            commands.write_text('$$><'+str(folder/'on-event.kd')+'\nq\n',encoding='ascii')
            proc = subprocess.run([str(debugger),'-z',str(tmp/'event.dmp'),'-sins','-y',symbol_path,
                                   '-cf',str(commands)],capture_output=True,timeout=35)
            log = proc.stdout.decode(errors='replace')
            dump = tmp/'capture/event540.bin'
            if (proc.returncode or '\nR16STAT A=' not in log or not dump.is_file()
                    or dump.read_bytes() != payload or not ring_file.is_file()
                    or ring_file.stat().st_size != RING_SIZE or 'R16_CAPTURE_END' not in log):
                raise RuntimeError(log[log.find('0:000>'):].split('quit:')[0][-4500:])
            fixture(tmp/'post.dmp',payload,post=True)
            commands.write_text('r @$t10=0x60000000\nr @$t16=0x50012a30\n$$><'
                                +str(folder/'on-post.kd')+'\nq\n', encoding='ascii')
            subprocess.run([str(debugger),'-z',str(tmp/'post.dmp'),'-sins','-y',symbol_path,
                            '-cf',str(commands)],capture_output=True,timeout=35,check=True)
            assert (folder/'ring-post.bin').read_bytes()==post
            archive = json.loads((HERE/'r15-replay.json').read_bytes())
            etw = next(v for k,v in archive.items() if k.startswith(run+'/'))
            comparison = compare(folder,etw)
            if not all(len(p['matches'])==1 and p['matches'][0]['all_stages_observed']
                       for p in comparison['packet_evidence']):
                raise AssertionError(comparison['packet_evidence'])
            assert comparison['latest_retained_returned_dma_report']['reported_completed_u32']==e['hw_last_completed']
            # A late Windows 177 can follow a miniport call already present in
            # the first snapshot. Do not infer callback time from its 177 alone.
            (folder/'ring.bin').write_bytes(post)
            (folder/'ring-post.bin').unlink()
            late=compare(folder,etw)
            assert all(p['matches'][0]['window']=='before' for p in late['packet_evidence'])
            (folder/'ring-port.bin').write_bytes(bytes(8))
            try:
                compare(folder,etw)
            except ValueError:
                pass
            else:
                raise AssertionError('Accepted a different OS adapter')
            output.append(dict(run=run, tdr=boundary(dump.read_bytes()), bytes_verified=len(payload),
                               ring_pages='synthetic',synthetic_irq_chains=3, rejected_foreign_adapter=True))
    return output


if __name__ == '__main__':
    print(json.dumps(verify(),indent=2))
