"""Join a single held GPU queue snapshot to the matching ETW run."""
import argparse
import json
from pathlib import Path
import re
import struct

from cp_queue import read_capture
from packet import analyze


def correlate(folder, report):
    cut = struct.unpack('<IIQQQ', (folder/'event540.bin').read_bytes())
    event = report['first_engine0_timeout']['fields']
    if cut != tuple(event[k] for k in ('NodeOrdinal', 'EngineOrdinal', 'pDxgAdapter',
                                      'LastHwCompletedFenceId', 'LastHwSubmittedFenceId')):
        raise ValueError('The ETW timeout differs from the held KD event')
    cp = read_capture(folder)
    ring = (folder/'cp-ring.bin').read_bytes()
    before = cp['before']
    trace = (folder/'run-kd.log').read_text(errors='replace').split('R16_FIRST_ENGINE0', 1)
    if len(trace) != 2:
        raise ValueError('Missing KD timeout marker')
    engine, = struct.unpack_from('<Q', (folder/'ring.bin').read_bytes(), 0x48)
    publications = []
    for match in re.finditer(r'R17_PUBLISHED H=([0-9a-f]+) DESC=([0-9a-f]+) CORE=([0-9a-f]+) WPTR=([0-9a-f]+) DESC_C=([0-9a-f]+)', trace[0], re.I):
        h, desc, core, wptr, previous_token = (int(value,16) for value in match.groups())
        if h == engine and desc == cp['header_cpu']:
            publications.append(dict(core=core,wptr=wptr,previous_token=previous_token))
    wptr = publications[-1]['wptr'] if publications else None
    results = []
    for row in report['candidates']:
        fields = row['dma_start']['fields']
        fence = fields['uliSubmissionId']
        packet = analyze(ring, fence=fence, memstore_gpu=cp['memstore_gpu'], ring_gpu=cp['ring_gpu'],
                         rptr=before['rptr_shadow'], wptr=wptr)
        for batch in packet['candidates']:
            # A matching endpoint alone can recur after a ring reset. Preserve
            # the two adjacent kicks to check this exact half-open interval.
            start, end = batch['start_dw'], batch['end_dw_exclusive'] % before['capacity']
            batch['publication_pairs'] = [i for i in range(1,len(publications))
                                          if (publications[i-1]['wptr'],publications[i]['wptr']) == (start,end)]
        packet['submit_sequence'] = fields['ulQueueSubmitSequence']
        results.append(packet)
    return dict(queue=cp, publications=publications, packets=results)


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('kd_dir',type=Path)
    cli.add_argument('etw_report',type=Path)
    cli.add_argument('--out',type=Path,required=True)
    args = cli.parse_args()
    result = correlate(args.kd_dir, json.loads(args.etw_report.read_bytes()))
    args.out.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
