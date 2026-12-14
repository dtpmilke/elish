"""Exercise the generated first-publication probe in offline ARM64 CDB."""
import importlib.util
import os
import re
import struct
import subprocess
import tempfile
from pathlib import Path

from verify_capture import ENGINE, MODULE, PAGE, R18, fixture

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('r19_prepare', HERE/'prepare.py')
generator = importlib.util.module_from_spec(spec)
spec.loader.exec_module(generator)
DESC = ENGINE + 0x1a00
FIRST_ROW = re.compile(r'^R17_PUBLISHED H=\w+ DESC=\w+ CORE=\w+ WPTR=(\w+) DESC_C=(\w+)$', re.M)


def check(folder, action, case, first):
    dump = folder/'progress.dmp'
    fixture(dump,(R18/'event540.bin').read_bytes())
    data = bytearray(dump.read_bytes())
    n, directory = struct.unpack_from('<II',data,8)
    streams = {kind:(length,loc) for kind,length,loc in
               struct.iter_unpack('<III',data[directory:directory+12*n])}
    length,loc = streams[5]
    mem = {va:pos for va,_,pos in struct.iter_unpack('<QII',data[loc+4:loc+length])}
    header = bytearray((R18/'cp-header-before.bin').read_bytes())
    progress = bytearray((R18/'cp-progress-before.bin').read_bytes())
    wptr = 1005
    irq_engine = ENGINE
    if case in ('early','old_early'):
        # The observed first WPTR and descriptor counter are real. r19 did not
        # record its page bytes or IRQ owner, so these values are simulated.
        wptr,counter = first
        struct.pack_into('<I',header,12,counter)
        progress[:] = bytes(len(progress))
        irq_engine = 0
    if case=='foreign':
        irq_engine = ENGINE+0x1000
    struct.pack_into('<Q',data,mem[MODULE]+0x35c048,irq_engine)
    for addr,off,blob in [(ENGINE,0x1a00,header),(PAGE,0,progress)]:
        pos=mem[addr]+off
        data[pos:pos+len(blob)]=blob
    for off,value in [(0x298,0 if case=='no_page' else PAGE),
                      (0x12c8,DESC+int(case=='bad_desc')),
                      (0x19e8,PAGE+0x18+int(case=='bad_shadow'))]:
        struct.pack_into('<Q',data,mem[ENGINE]+off,value)
    struct.pack_into('<I',data,mem[MODULE]+0x1a95c,0xb9201d4b)
    exc = streams[6][1]
    ctx, = struct.unpack_from('<I',data,exc+164)
    for reg,val in [(0,ENGINE),(9,DESC if case!='no_desc' else 0),(11,wptr)]:
        struct.pack_into('<Q',data,ctx+8+8*reg,val)
    for pos in (ctx+264,exc+24):
        struct.pack_into('<Q',data,pos,MODULE+0x1a960)
    dump.write_bytes(data)
    commands=folder/'check.kd'
    assert action.count('; gc }')==1
    commands.write_text(action.replace('; gc }',' }').rstrip()+'\nq\n',encoding='ascii')
    cdb=Path(os.environ.get('R16_CDB',str(Path(os.environ['ProgramFiles'])/
             'WindowsApps/Microsoft.WinDbg_1.2610.1001.0_x64__8wekyb3d8bbwe/amd64/cdb.exe')))
    result=subprocess.run([cdb,'-sins','-y',HERE.parents[2]/'data/kd/sym','-z',dump,'-cf',commands],
                          capture_output=True,check=True,timeout=45)
    log=result.stdout.decode(errors='replace')
    assert not re.search(r'Syntax error|Memory access error|Bad register',log,re.I),log[-1500:]
    rows=re.findall(r'(?m)^R(?:17_PUBLISHED|19_PROGRESS|19_SKIP)[^\r\n]*',log)
    if case=='no_desc':
        assert len(rows)==1,rows
    else:
        assert len(rows)==2 and rows[0].startswith('R17_PUBLISHED'),rows
    expected={
        'early':f'WPTR={first[0]:x} DESC_C={first[1]:x} START=0 DONE=0 RPTR=0 IRQ_H=0000000000000000',
        'old_early':'R19_SKIP_PROGRESS_ENGINE',
        'bound':f'WPTR=3ed DESC_C=11 START=10 DONE=f RPTR=374 IRQ_H={ENGINE:016x}',
        'foreign':'R19_SKIP_PROGRESS_FOREIGN_IRQ_ENGINE',
        'bad_desc':'R19_SKIP_PROGRESS_DESC','no_desc':'R19_SKIP_PROGRESS_HEADER',
        'no_page':'R19_SKIP_PROGRESS_PAGE','bad_shadow':'R19_SKIP_PROGRESS_SHADOW'}[case]
    assert rows[-1].endswith(expected),rows
    return rows[-1]


if __name__=='__main__':
    match=FIRST_ROW.search((HERE/'kd-01/run-kd.log').read_text(errors='replace'))
    first=tuple(int(x,16) for x in match.groups())
    assert first==(0x25,0)
    old=(HERE/'kd-02/on-wptr.kd').read_text(encoding='ascii')
    with tempfile.TemporaryDirectory(dir=HERE) as tmp:
        preset=Path(tmp)/'next'
        generator.prepare(preset)
        action_path=preset/'on-wptr.kd'
        arm=f'bu22 qcdxkm8250+0x1a960 "$$><{action_path.as_posix()}"'
        assert (preset/'preset.kd').read_text(encoding='ascii').splitlines().count(arm)==1
        action=action_path.read_text(encoding='ascii')
        for case in ('old_early','early','bound','foreign','bad_desc','no_desc','no_page','bad_shadow'):
            print(case,check(Path(tmp),old if case=='old_early' else action,case,first))
