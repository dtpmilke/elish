"""Extract the joined r19 evidence without contacting KD or the tablet."""
import json
from pathlib import Path
import re
import struct

from prepare import HERE
from capture import decode
from compare import compare


def replay(root):
    kd = root / 'kd-03'
    live = root / 'live-03'
    etw = json.loads((live / 'etw.json').read_bytes())
    result = compare(kd, etw)
    before = decode((kd / 'ring.bin').read_bytes())
    post = decode((kd / 'ring-post.bin').read_bytes())
    new = {stage: [row for row in post['records'][stage]
                   if row['ticket'] > before['coverage'][stage]['head']]
           for stage in ('raw', 'completed', 'preempt', 'notify')}
    for stage in ('raw', 'notify'):
        coverage = post['coverage'][stage]
        if coverage['holes'] or coverage['wrapped']:
            raise ValueError(f'Incomplete post coverage for {stage}')
    assessment = json.loads((live / 'assessment.json').read_bytes())
    sample, = assessment['samples']
    reset, = assessment['observed_reset_lines']
    log = (kd / 'run-kd.log').read_text().splitlines()
    post_line, = [i for i, line in enumerate(log, 1) if line == 'R16_POST_CAPTURE_END']
    # The archived analyzer stores one-based KD log line numbers.
    if not sample['line'] < reset < post_line or sample['mismatches']:
        raise ValueError('Unbound or out-of-order CP sample')
    if not (re.search(r'^R19_CP_REGS ', log[sample['line']-1]) and
            re.search(r'^R19_RESET ', log[reset-1])):
        raise ValueError('CP and reset markers no longer match their indexes')

    position = json.loads((live / 'ring-position.json').read_bytes())
    batch, = position['candidates']
    start = batch['completion_write_dw']
    words = struct.unpack_from('<5I', (kd / 'cp-ring.bin').read_bytes(), 4*start)
    if (words[0:2] != (0x70460004, 0x80000004) or
            (words[2] | (words[3] << 32)) != batch['completion_destination'] or
            words[4] != batch['completion_value']):
        raise ValueError('Archived CP packet does not match the position report')
    packets = result['packet_evidence']
    late = [item for item in packets if any(e['time_minus_tdr_ms'] > 0 for e in item['windows'])]
    return {
        'event540': result['event540'],
        'pm4_done': {'dword': start, 'words': [f'{word:08x}' for word in words],
                     'address': batch['completion_destination'], 'value': words[4]},
        'first_stop_progress': json.loads((kd / 'cp-summary.json').read_bytes())['before'],
        'pre_reset_cp': sample,
        'reset_log_line': reset,
        'post_capture_log_line': post_line,
        'last_irq_report_at_540': result['latest_retained_returned_dma_report'],
        'last_raw_before_540': before['records']['raw'][-3:],
        'first_new_raw': new['raw'][0],
        'first_new_done_read': new['completed'][0],
        'post_notify': new['notify'],
        'post_preempt': new['preempt'],
        'notify_coverage': [r['coverage']['notify'] for r in (before, post)],
        'late_os_only': late,
    }


if __name__ == '__main__':
    print(json.dumps(replay(HERE.parent / 'hfi1r19'), indent=2))
