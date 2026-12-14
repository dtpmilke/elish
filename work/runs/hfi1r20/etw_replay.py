"""Bound the r19 late DMA events against same-boot QCDX ring receipts."""
import argparse
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'hfi1r16'))
from compare import compare
from capture import decode
import pefile
from trigger import SYSTEM_IMAGE, verify_emitter


def verify_windows_source():
    binding = verify_emitter()
    pe = pefile.PE(str(SYSTEM_IMAGE), fast_load=True)
    signatures = {
        0x57df8: 'b1000111000008000100000000000040',
        0x11608: 'e31701a943018052e41b0029e4830091e70b00b9',
        0x11668: '280200d001e13791680200f0004100917aceff97',
        0x2054c: '29c4ff97',
        0x3ec30: '662e0094',
        0x4a510: '2e000094',
        0x4a710: '48008052e83300b9e2270729',
        0x4a76c: 'f53300b9e93b00b9',
        0x4a7e0: '0800009001810591c80000f0087d40f900013fd6',
        0x4a1dc: '600640a9020080529920ff97',
        0x3301c: 'e35c0094',
    }
    for rva, signature in signatures.items():
        if pe.get_data(rva, len(signature) // 2).hex() != signature:
            raise ValueError(f'Unexpected Windows instruction or descriptor at {rva:#x}')
    return dict(image_sha256=binding['image_sha256'], emitter_177_rva=0x11678,
                producer_177_rva=0x2054c, software_notify_rva=0x4a1e4,
                signatures={hex(k): v for k, v in signatures.items()})


def late_dma(kd_folder, etw_file):
    etw = json.loads(etw_file.read_bytes())
    if etw['events_lost'] != 0:
        raise ValueError('ETW loss prevents attribution from event order')
    result = compare(kd_folder, etw)
    before = decode((kd_folder / 'ring.bin').read_bytes())
    after = decode((kd_folder / result['post_source']).read_bytes())
    windows_tid = etw['engine_timeout']['execution_tid']
    pending = [dict(fence=p['completion_id'], seq=p['sequence'], matches=p['matches'],
                    events=[e for e in p['windows'] if e['time_minus_tdr_ms'] > 0])
               for p in result['packet_evidence']]
    late = [p for p in pending if p['events']]
    new = {}
    for stage in ('raw', 'completed', 'preempt', 'notify'):
        new[stage] = [r for r in after['records'][stage]
                      if r['ticket'] > before['coverage'][stage]['head']]
    coverage = after['coverage']['notify']
    return dict(event540=result['event540'],
                hardware_completed_at_stop=result['hardware_completed_u32'],
                latest_returned_dma=result['latest_retained_returned_dma_report'],
                notification_window_complete=not (coverage['holes'] or coverage['wrapped']),
                notify_before=before['coverage']['notify'],
                notify_after=coverage,
                new_records=new, late_events=late,
                tdr_thread=windows_tid,
                interleaved_windows_recovery=etw.get('interleaved_recovery_events', []),
                exact_late_call_stack=None)


def verify_r19(report):
    a, b = report['late_events']
    assert report['event540']['completed'] == report['hardware_completed_at_stop'] == 16
    assert report['latest_returned_dma']['reported_completed_u32'] == 16
    assert report['notification_window_complete']
    assert (a['fence'], a['seq'], b['fence'], b['seq']) == (17, 31, 18, 34)
    assert not a['matches'] and not b['matches']
    for item, kind in ((a, 1), (b, 2)):
        event, = item['events']
        assert event['interrupt_type'] == kind and event['execution_tid'] == report['tdr_thread']
    assert [r['fence'] for r in report['new_records']['completed']] == list(range(19, 37))
    assert [(r['type'], r['fence']) for r in report['new_records']['notify']] == [
        *((1, fence) for fence in range(19, 37)), (2, 2)]


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    source = HERE.parent / 'hfi1r19'
    report = late_dma(source / 'kd-03', source / 'live-03/etw.json')
    verify_r19(report)
    report['windows_source'] = verify_windows_source()
    args.out.write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
