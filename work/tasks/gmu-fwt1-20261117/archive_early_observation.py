"""Archive completed capture and decode saved host memory, without device access."""
from pathlib import Path
import argparse
import hashlib
import json
import re
import shutil
import struct
from decode_hfi_snapshot import decode as queues
from decode_hfi_journal import decode as journal

h = Path(__file__).resolve().parent
p = argparse.ArgumentParser()
p.add_argument('tag')
a = p.parse_args()
assert re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9-]{0,39}', a.tag)
dest = h.parents[1]/'runs'
src = Path('C:/kd')
files = list((src/'log').glob(a.tag+'-*.bin'))
assert files, 'No capture files'
epoch=src/'log'/(a.tag+'-capture-epoch.json')
if epoch.exists():files.append(epoch)
files += sorted(p for p in (src/'log').glob(a.tag+'-*.json') if p!=epoch)
files += sorted((src/'log').glob(a.tag+'-*.interval.txt'))
files += [src/'prep-report.json', src/'out.log']
hashes = {}
for f in files:
    name = f.name if f.name.startswith(a.tag+'-') else a.tag+('-prep.json' if f.name == 'prep-report.json' else '-kd.log')
    target = dest/name
    if target.exists():
        assert target.read_bytes() == f.read_bytes(), 'Archive conflict: '+str(target)
    else:
        shutil.copyfile(f, target)
    hashes[name] = hashlib.sha256(target.read_bytes()).hexdigest()
is_smmu=(dest/(a.tag+'-faultinfo.bin')).exists() or (dest/(a.tag+'-ring-flt-l0.bin')).exists()
result = {'tag':a.tag, 'sha256':hashes,'event':'SMMU' if is_smmu else 'HANG'}
fault=dest/(a.tag+'-faultinfo.bin')
if fault.exists():
    f=fault.read_bytes();assert len(f)==0x50
    result['fault']={n:hex(struct.unpack_from('<'+fmt,f,off)[0]) for n,off,fmt in
                     [('FSR',0,'I'),('FAR_reported',8,'Q'),('FSYNR0',0x14,'I'),('FSYNR1',0x18,'I'),
                      ('SCTLR',0x20,'I'),('TTBR0',0x28,'Q'),('TTBR1',0x30,'Q')]}
walk=dest/(a.tag+'-walk')/'manifest.json'
if walk.exists():
    result['walk_manifest']=json.loads(walk.read_text(encoding='utf-8-sig'))
    result['walk_manifest_sha256']=hashlib.sha256(walk.read_bytes()).hexdigest()
queue_parts=['H','hfi-q118','hfi-q120obj','hfi-qdata']
present=[n for n in queue_parts if (dest/(a.tag+'-'+n+'.bin')).exists()]
if any(n.startswith('hfi-') for n in present):
    result['hfi_capture_parts']={'present':present,'missing':[n for n in queue_parts if n not in present]}
if len(present)==len(queue_parts):
    try: result['queues'] = queues(dest, a.tag)
    except (AssertionError,ValueError,IndexError,struct.error) as e:
        result['queue_decode_error']=type(e).__name__+': '+str(e)
gmu_log=dest/(a.tag+'-gmu-log.bin')
if gmu_log.exists():
    try: result['journal'] = journal(gmu_log)
    except (AssertionError,ValueError,IndexError,struct.error) as e:
        result['journal_decode_error']=type(e).__name__+': '+str(e)
if (dest/(a.tag+'-H.bin')).exists():
    b=(dest/(a.tag+'-H.bin')).read_bytes()
    u=lambda off:struct.unpack_from('<I',b,off)[0]
    q=lambda off:hex(struct.unpack_from('<Q',b,off)[0])
    result['H']={'timeout_counter':u(0x196c),'start_counter':u(0x1970),
                 'requested_root_13e0':q(0x13e0),'context_13e8':q(0x13e8),
                 'readback_gpuva_1370':q(0x1370),'readback_cpuva_1378':q(0x1378),
                 'ring_gpuva_12d0':q(0x12d0),'ring_cpuva_12d8':q(0x12d8),
                 'register_table_1b38_raw':b[0x1b38:0x1b58].hex()}
    rb=dest/(a.tag+'-mmu-readback.bin')
    if rb.exists():
        values=struct.unpack('<3Q',rb.read_bytes())
        result['mmu_readback']={'raw_qwords':[hex(x) for x in values],
            'ttbr0_readback':hex(values[0]),'ttbr1_startup':hex(values[1]),
            'ttbcr_startup32':hex(values[2]&0xffffffff),'upper_dword_unwritten_by_design':hex(values[2]>>32),
            'interpretation':'uninitialized_ADAD' if all(x==0xadadadadadadadad for x in values) else 'TTBR0_requires_ring_fence_epoch_proof; TTBR1_TTBCR_startup; high_ADAD_is_intentional'}
    if not is_smmu:result['event']='HANG' if (dest/(a.tag+'-gpuring.bin')).exists() else 'host_H_capture'
log = (dest/(a.tag+'-kd.log')).read_text(encoding='utf-8-sig', errors='replace')
matches = list(re.finditer(r'(?m)^\s*(?:(?:\d+:\s*)?kd>\s*)*\[HFI-EARLY-STOP\]\s*$',log))
result['early_marker_count'] = len(matches)
result['early_stop_output'] = log[matches[0].end():].split('[HFI-CAPTURE]')[0][-2800:] if matches else None
out = h/(a.tag+'-summary.json')
out.write_text(json.dumps(result,indent=2),encoding='utf-8')
print('ARCHIVE_OK',out)
print(json.dumps(result.get('queues',{'event':result.get('event','no HFI host snapshot'),'H':result.get('H'),'mmu_readback':result.get('mmu_readback')}),indent=2))
