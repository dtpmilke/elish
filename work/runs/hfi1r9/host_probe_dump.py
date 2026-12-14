"""Run only against a fabricated ARM64 minidump. The final gc is omitted on dumps."""
import hashlib
import json
import os
import struct
import subprocess
import tempfile
from pathlib import Path

from host_publication import ROOT, HostPlan

def run():
    p=HostPlan(0xfffff803db3c0000,'21'*16)
    fixture=ROOT/'work/tasks/gmu-fwt1-20261117/hfi-breakpoint-local/engine-evidence/synthetic-arm64.dmp'
    engine=Path(json.loads((ROOT/'work/runs/hfi1r8/runtime.json').read_text())['engine_path']).with_name('cdb.exe')
    d=bytearray(fixture.read_bytes())
    streams={kind:off for kind,_,off in struct.iter_unpack('<III', d[32:92])}
    ctx=struct.unpack_from('<I',d,streams[3]+48)[0]
    base=p.address & ~4095
    mem=streams[5]+4
    ptr=struct.unpack_from('<I',d,mem+12)[0]
    struct.pack_into('<Q',d,mem,base)
    struct.pack_into('<Q',d,ctx+264,p.address)
    struct.pack_into('<Q',d,streams[6]+24,p.address)
    def reg(i,v):
        struct.pack_into('<Q',d,ctx+8+8*i,v)
    reg(20,base);reg(21,base+0x300);reg(22,4);reg(26,0)
    archive=ROOT/'work/runs/hfi1r8'
    manifest={e['name']: e for e in json.loads((archive/'verified.json').read_text())}
    def captured(name):
        row=manifest[name]
        blob=(archive/'capture'/Path(row['path']).name).read_bytes()
        assert len(blob)==row['bytes'] and hashlib.sha256(blob).hexdigest()==row['sha256']
        return blob
    desc=captured('hfi-q118')[:0x30]
    rd,wr=struct.unpack_from('<II',desc,0x28)
    packet=captured('hfi-qdata')[rd*4:wr*4]
    assert (rd,wr)==(364,368)
    assert struct.unpack('<4I', packet)==(0x1020041e,1,0xff,4)
    reg(11,wr);reg(9,base+0x300);reg(10,1)
    def store(fmt,offset,v):
        struct.pack_into(fmt,d,ptr+offset,v)
    store('<Q',0x118,base+0x200);store('<Q',0x120,base+0x280)
    store('<Q',0x298,base+0x600);store('<Q',0x318,base+0x300-0x1e000)
    d[ptr+0x200:ptr+0x200+len(desc)]=desc
    start=ptr+0x600+4*rd
    d[start:start+len(packet)]=packet
    store('<I',0x520,0x12345678)
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)
        dump=path/'host-synthetic.dmp';dump.write_bytes(d)
        command=p.body.removesuffix('; gc')
        script=path/'command.kd';script.write_text(command+f'\ndd 0x{base+0x600+rd*4:x} L4\nq\n')
        env=dict(os.environ,_NT_SYMBOL_PATH=tmp,_NT_ALT_SYMBOL_PATH=tmp,_NT_EXECUTABLE_IMAGE_PATH=tmp)
        proc=subprocess.run([str(engine),'-sins','-noshell','-y',tmp,'-i',tmp,'-z',str(dump),'-cf',str(script)],
                            capture_output=True,cwd=tmp,env=env,timeout=25,check=True)
        raw=proc.stdout.decode(errors='replace')
        records=p.decode(raw,'synthetic')
        if ('1020041e 00000001 000000ff 00000004' not in raw
                or len(records)!=1 or (records[0]['ticks'],records[0]['rd'],records[0]['wr'])!=(0x12345678,rd,wr)):
            raise ValueError(raw[raw.find('0:000> .catch'):][:1600])
        print(json.dumps({'scope':'Synthetic ARM64 registers, addresses and AO time; r8 archived Q0 descriptor and four packet words',
                          'record':records[0], 'r8_packet':[hex(v) for v in struct.unpack('<4I',packet)]},indent=2))
if __name__ == '__main__':
    run()
