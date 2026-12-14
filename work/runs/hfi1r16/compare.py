"""Compare one held r16 boundary to the corresponding full same-boot ETL report."""
import argparse
import json
from pathlib import Path
import struct

from capture import decode
from trigger import boundary


def find_one(rows, **fields):
    return [r for r in rows if all(r.get(k) == v for k,v in fields.items())]


def irq_path(ring, call, callback, node):
    """Join by same CPU, IRQ result buffer, callback stack and monotonic counter."""
    stages = ring['records']
    cpu, at = call['cpu'], call['counter']
    points = {'notify':call}

    def preceding(stage, limit, **fields):
        rows = find_one(stages[stage], cpu=cpu, **fields)
        prior = [r for r in rows if r['counter'] < limit]
        if prior:
            latest = max(r['counter'] for r in prior)
            matches = [r for r in prior if r['counter']==latest]
            if len(matches)==1:
                return matches[0]
        return None

    build = preceding('build', at, payload=call['payload'],adapter=ring['adapter'])
    if build and build['node'] == node:
        points['build'] = build
        args = dict(engine=ring['engine'],out=build['out'])
        dispatch = preceding('dispatch',build['counter'],adapter=ring['adapter'],node=node,**args)
        if dispatch:
            points['dispatch'] = dispatch
            hw_stage = 'completed' if call['type']==1 else 'preempt'
            value = preceding(hw_stage,build['counter'],**args)
            if (value and dispatch['counter'] < value['counter'] and value['fence']==call['fence'] and
                    (call['type']==1 or value['last_completed']==call['last_completed'])):
                points[hw_stage] = value
                raw = preceding('raw',value['counter'],**args)
                irq_bits = 1<<20 if call['type']==1 else (1<<13)|(1<<8)
                if raw and dispatch['counter'] < raw['counter'] and raw['raw'] & raw['mask'] & irq_bits:
                    points['raw'] = raw
    # A later return to a reused stack address belongs to another invocation.
    keys = dict(cpu=cpu,adapter=ring['adapter'],payload=call['payload'])
    next_calls = [r['counter'] for r in find_one(stages['notify'],**keys) if r['counter']>at]
    end = min(next_calls,default=float('inf'))
    returns = [r for r in find_one(stages['returned'],target=callback,os_handle=ring['os_handle'],**keys)
               if at < r['counter'] < end]
    if len(returns)==1:
        points['returned'] = returns[0]
    complete = len(points)==6 and not any(ring['coverage'][s]['holes'] for s in points)
    return dict(all_stages_observed=complete, stages=points)


def compare(folder, etw):
    cut = boundary((folder/'event540.bin').read_bytes())
    e = etw['engine_timeout']
    binding = (int(e['adapter'],16),e['node'],e['engine'],e['windows_last_completed'],e['windows_last_submitted'])
    if tuple(cut[k] for k in ('adapter','node','engine','completed','submitted')) != binding:
        raise ValueError('Held boundary differs from first engine-0 ETW event')
    snapshot = decode((folder/'ring.bin').read_bytes())
    os_adapter, = struct.unpack('<Q',(folder/'ring-port.bin').read_bytes())
    callback, = struct.unpack('<Q',(folder/'ring-callback.bin').read_bytes())
    hw, _, preempt = struct.unpack('<III',(folder/'ring-fences.bin').read_bytes())
    if not callback or not snapshot['adapter'] or os_adapter != cut['adapter'] or cut['node']!=0:
        raise ValueError('Adapter or node mismatch')
    windows32 = cut['completed'] & 0xffffffff
    result = dict(event540=cut,hardware_completed_u32=hw,hardware_preempt_u32=preempt,
                  same_low32_as_windows=(windows32==hw),windows_fence_wider_than_32_bits=cut['completed']!=windows32,
                  capture_timing='hardware read on debugger stop before event write; GPU may continue',
                  before_coverage=snapshot['coverage'],packet_evidence=[])
    # A PREEMPTED callback reports two fence values. Only LastCompletedFenceId
    # is comparable with the completed cell in the GPU writeback page.
    last = None
    returned = find_one(snapshot['records']['returned'],adapter=snapshot['adapter'],
                        target=callback,os_handle=snapshot['os_handle'])
    for ret in reversed(returned):
        prior = find_one(snapshot['records']['notify'],cpu=ret['cpu'],adapter=ret['adapter'],
                         os_handle=ret['os_handle'],payload=ret['payload'],target=callback)
        call = max((r for r in prior if r['counter']<ret['counter']),key=lambda r:r['counter'],default=None)
        if not call:
            break
        if call.get('node')!=cut['node'] or call['type'] not in (1,2):
            continue
        path = irq_path(snapshot,call,callback,cut['node'])
        if path['stages'].get('returned')==ret:
            reported = call['fence'] if call['type']==1 else call['last_completed']
            last = dict(type=call['type'],reported_completed_u32=reported,
                        preemption_fence_u32=call['fence'] if call['type']==2 else None,
                        matches_hardware=(reported==hw),matches_windows_low32=(reported==windows32),
                        notify_ticket=call['ticket'],return_ticket=ret['ticket'])
        break
    result['latest_retained_returned_dma_report']=last
    post = None
    post_file=next((folder/name for name in ('ring-post.bin','ring-window.bin') if (folder/name).is_file()),None)
    if post_file:
        result['post_source']=post_file.name
        post = decode(post_file.read_bytes())
        if (any(snapshot[k]!=post[k] for k in ('adapter','engine','os_handle')) or
                any(post['coverage'][s]['head'] < c['head'] for s,c in snapshot['coverage'].items())):
            raise ValueError('Post snapshot binding or ticket sequence changed')
        for stage in snapshot['records']:
            old = {r['ticket']:r for r in snapshot['records'][stage]}
            if any(r['ticket'] in old and old[r['ticket']]!=r for r in post['records'][stage]):
                raise ValueError('Overlapping ring records differ')
        result['post_coverage']=post['coverage']
    for packet in etw['dma_packets']:
        item = dict(completion_id=packet['completion_id'],context=packet['context'],
                    sequence=packet['queue_submit_sequence'],windows=packet['windows_dma_interrupt_info'],matches=[])
        for event in item['windows']:
            if event['interrupt_type'] not in (1,2) or event['time_minus_tdr_ms']==0:
                continue
            # Windows can log 177 later even if the miniport already called it
            # before the timeout. Check both sides of the stop for late telemetry.
            for window,ring in [('before',snapshot),('after',post)]:
                if ring is None or packet['completion_id']>0xffffffff:
                    continue
                if window=='after' and event['time_minus_tdr_ms']<0:
                    continue
                calls = find_one(ring['records']['notify'],adapter=snapshot['adapter'],os_handle=snapshot['os_handle'],
                                 target=callback,node=cut['node'],type=event['interrupt_type'],fence=packet['completion_id'])
                for call in calls:
                    if window=='after' and call['ticket'] <= snapshot['coverage']['notify']['head']:
                        continue
                    path=irq_path(ring,call,callback,cut['node'])
                    return_window=window if 'returned' in path['stages'] else None
                    if window=='before' and post and return_window is None and call in post['records']['notify']:
                        later=irq_path(post,call,callback,cut['node'])
                        ret=later['stages'].get('returned')
                        if ret and ret['ticket']>snapshot['coverage']['returned']['head']:
                            path['stages']['returned']=ret
                            path['all_stages_observed']=(len(path['stages'])==6 and
                                not post['coverage']['returned']['holes'] and
                                not any(snapshot['coverage'][s]['holes'] for s in path['stages']))
                            return_window='after'
                    item['matches'].append(dict(window=window,return_window=return_window,**path))
        result['packet_evidence'].append(item)
    return result


if __name__ == '__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('snapshot',type=Path)
    ap.add_argument('etw_report',type=Path)
    ap.add_argument('--out',type=Path,required=True)
    args=ap.parse_args()
    result=compare(args.snapshot,json.loads(args.etw_report.read_bytes()))
    args.out.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
