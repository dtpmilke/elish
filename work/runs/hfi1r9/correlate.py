"""Offline correlation across the host publication and the GMU Q0 observer.

Window evidence is independent of tag contents: oldest retained physical slot,
count and provenance; common run/queue epoch with no index/sequence reuse.
Optional AO comparison additionally needs the same uninterrupted counter epoch
and an independently bounded separation shorter than half a 32-bit period.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from firmware_journal import decode


def require(value, msg):
    if not value:
        raise ValueError(msg)


def u32(value):
    return type(value) is int and 0 <= value < 2**32


def ao_relation(tick, anchor, bound):
    """Both host hook positions sample the counter after publishing wr."""
    if not (u32(tick) and u32(anchor) and type(bound) is int and 0 < bound < 2**31):
        return "unknown"
    delta = (tick - anchor) & 0xffffffff
    if 0 < delta <= bound:
        return "after_publication"
    return "unknown"


def correlate(host, journal, *, window=None):
    rows = journal['records']
    require(len(rows) == 1024 and all(row['slot'] == i for i,row in enumerate(rows)), 'complete physical ring required')
    header = host['header']
    require(u32(header) and host['sequence'] == header >> 20, 'invalid host header or sequence')
    size = host['size']
    idx = host['packet_index']
    words = (header >> 8) & 255
    require(type(size) is int and 0 < words < size <= 65536 and type(idx) is int and
            0 <= idx < size and 0 <= host['wr'] < size, 'invalid host ring metadata')
    require(host['kind'] in ('host_publication','host_snapshot'), 'unknown host evidence')
    published = host['kind'] == 'host_publication'
    if published:
        require(host.get('position') == 'after_wr_before_doorbell' and host.get('doorbell_issued') is None,
                'unexpected host publication hook semantics')
        require(host.get('length_dwords') == words and type(host.get('rd')) is int and 0 <= host['rd'] < size,
                'inconsistent host queue metadata')
    if published:
        require(host['wr'] == (idx+words) % size, 'invalid target publication boundary')
    result = dict(profile=journal['profile'], host_evidence=host['kind'], doorbell_issued=host.get('doorbell_issued'),
                  window_evidence=window,
                  available_measurements=journal['available_measurements'],
                  exact_header_slots=[r['slot'] for r in rows if r['kind'] in ('rx','header') and r['header']==header],
                  irq_slots=[r['slot'] for r in rows if r['kind']=='irq'],
                  irq_caused_by_target_doorbell='undetermined', hardware_irq_trigger_time='unobserved',
                  irq_prologue_samples=[],
                  association='unresolved_order_or_identity', attempts=[], empty_polls=[], irq_markers_logged_after_publication=[])
    if not window or not window.get('order_source') or not window.get('identity_source'):
        return result
    require(window['epoch'] == host.get('epoch') and host.get('epoch') and
            window.get('journal_sha256') == journal['sha256'], 'different epoch or different ring artifact')
    first, count = window['oldest_slot'], window['count']
    require(type(first) is int and 0 <= first < len(rows) and type(count) is int and 0 < count <= len(rows),
            'invalid ordered window')
    ordered = [rows[(first+i)%len(rows)] for i in range(count)]
    require(all(any(row[k] for k in ('type','ticks','a','b')) for row in ordered), 'empty slot within committed interval')
    if not published or not window.get('no_reuse_source') or journal['profile']!='r9':
        return result

    def compare_ao(tick):
        if not window.get('ao_source') or host.get('clock_domain') != 'gmu_ao32':
            return 'unknown'
        return ao_relation(tick, host.get('ticks'), window.get('ao_max_separation_ticks'))

    def time_of(row):
        return compare_ao(row['ticks'])

    irq = None
    pending_prologue = None
    poll = None
    polls = []
    for index, row in enumerate(ordered):
        k = row['kind']
        if row['type'] == 0x21 and row['a'] == 1 and row['b'] == 0xabababa0:
            result['association'] = 'hfi_restart_in_window'
            return result
        if k == 'irq_entry_ao':
            if pending_prologue is not None:
                pending_prologue['pairing']='ambiguous_duplicate_prologue'
            sample = dict(slot=row['slot'], prologue_ao=row['prologue_ao'], logger_tick=row['ticks'],
                          pairing='awaiting_info' if pending_prologue is None else 'ambiguous_duplicate_prologue',
                          info_slot=None, temporal_relation='unknown')
            result['irq_prologue_samples'].append(sample)
            pending_prologue = sample
            irq = poll = None
        elif k == 'irq':
            sample_slot = None
            if pending_prologue is not None and pending_prologue['pairing']=='awaiting_info':
                pending_prologue.update(pairing='following_r9_info', info_slot=row['slot'], info=row['info'])
                # AO was sampled in the callback prologue, before either logger call.
                e=pending_prologue
                if ((e['logger_tick']-e['prologue_ao']) & 0xffffffff) < 2**31 and (
                        (row['ticks']-e['logger_tick']) & 0xffffffff) < 2**31:
                    e['temporal_relation']=compare_ao(e['prologue_ao'])
                    sample_slot=e['slot']
                else:
                    e['pairing']='inconsistent_firmware_clock_order'
            pending_prologue = None
            irq = dict(row,prologue_slot=sample_slot)
            poll = None
            if row['info'] & 1 and time_of(row)=='after_publication':
                result['irq_markers_logged_after_publication'].append(row['slot'])
        if (pending_prologue is not None and k != 'irq_entry_ao' and row['type']==0x21
                and row['a'] >> 16 == 0x5239):
            pending_prologue['pairing']='intervening_r9_marker'
            pending_prologue=None
        if row['type'] == 0x21 and row['a'] in (0x52390007,0x52390008):
            poll = None
        elif k == 'indices':
            regs = None
            if index >= 2:
                r2,r3 = ordered[index-2:index]
                if (r2['type']==r3['type']==0x21 and r2['a'] in (0x52390007,0x52390008)
                        and r3['a']==0x52390009):
                    regs=dict(call='first' if r2['a']==0x52390007 else 'repeat',
                              r2=r2['b'],r3=r3['b'],r2_slot=r2['slot'],r3_slot=r3['slot'])
            poll = dict(irq=irq, indices=row, registers=regs, fields=[])
            polls.append(poll)
        elif k in ('length','header','read_store','discard') and poll is not None:
            poll['fields'].append(row)
    if pending_prologue is not None and pending_prologue['pairing']=='awaiting_info':
        pending_prologue['pairing']='window_ended_before_info'
    matches = []
    slot_only = []
    for attempt in polls:
        observed, fields, irq = attempt['indices'], attempt['fields'], attempt['irq']
        kinds = [r['kind'] for r in fields]
        rd, wr = observed['rd'], observed['wr']
        registers = attempt['registers']
        verified_regs = bool(registers and registers['r2']==rd and registers['r3']==wr and rd<size and wr<size)
        # All three Q0 index markers are emitted after the firmware LDRD.
        # Their timestamps alone cannot order that register read relative to
        # publication. An earlier IRQ marker can bound the read only when
        # independent evidence binds the IRQ and drain in execution order.
        when = 'unknown'
        if irq and irq['info'] & 1 and window.get('irq_precedes_drain_source'):
            when = time_of(irq)
        irq_slot = irq['slot'] if irq is not None and irq['info'] & 1 else None
        prologue_slot = irq.get('prologue_slot') if irq_slot is not None else None
        if rd == wr == idx:
            result['empty_polls'].append(dict(slot=observed['slot'], preceding_irq_slot=irq_slot,prologue_slot=prologue_slot,
                temporal_relation=when, fields_followed=bool(fields),registers=registers,
                target_pending_corroborated=bool(verified_regs and not fields and when=='after_publication' and
                                                 window.get('target_pending_through_window_source'))))
        exact = [r for r in fields if r['kind']=='header' and r['header']==header]
        output = dict(indices_slot=observed['slot'],rd=rd,wr=wr,preceding_irq_slot=irq_slot,prologue_slot=prologue_slot,load_time_relation=when,indices_marker_time_relation=time_of(observed),
                      registers=registers, fields=[dict(slot=r['slot'],kind=r['kind'],value=r['b']) for r in fields])
        result['attempts'].append(output)
        if not verified_regs:
            output['interpretation']='indices_without_matching_full_registers'
            if exact:
                matches.append(output)
            continue
        if rd != idx:
            continue
        if not exact:
            if wr == host['wr'] and when == 'after_publication':
                if (kinds == ['length','discard'] and fields[0]['length_dwords'] == 0 and
                        fields[1]['new_read'] == wr and window.get('post_store_source')):
                    output['interpretation']='published_slot_zero_length_and_discard_to_write'
                else:
                    output['interpretation']='published_indices_observed_header_unconfirmed'
                slot_only.append(output)
            elif 'discard' in kinds:
                output['interpretation']='discard_observed_without_full_target_header'
            continue
        matches.append(output)
        # A committed writer cursor can be further ahead if another packet was published.
        if (wr-rd)%size < words:
            output['interpretation']='header_with_inconsistent_available_length'
        elif (kinds == ['length','header','read_store'] and fields[0]['length_dwords'] == words
              and fields[-1]['new_read'] == (rd+words)%size and window.get('post_store_source')):
            output['interpretation']='full_header_and_post_store'
        elif kinds == ['length','header'] and fields[0]['length_dwords'] == words:
            output['interpretation']='full_header_without_observed_read_store'
        else:
            output['interpretation']='ambiguous_marker_sequence'
    # A second copy of the target header, including a cropped first invocation,
    # prevents assigning a unique poll. RX is a separate marker of receipt.
    header_slots = [r['slot'] for r in ordered if r['kind']=='header' and r['header']==header]
    if len(matches)==1 and len(header_slots)==1:
        result['association']=matches[0]['interpretation']
    elif matches or header_slots:
        result['association']='ambiguous_target_header'
    elif len(slot_only)==1:
        result['association']=slot_only[0]['interpretation']
    elif len(slot_only)>1:
        result['association']='multiple_polls_of_published_slot'
    elif any(p['target_pending_corroborated'] for p in result['empty_polls']):
        result['association']='target_still_pending_after_publication_while_gmu_sampled_empty'
    else:
        result['association']='no_attributable_target_packet_in_window'
    return result


def replay_r8(run=None):
    run = Path(run) if run else Path(__file__).resolve().parents[1]/'hfi1r8'
    capture = run/'capture'
    manifest = json.loads((run/'verified.json').read_text(encoding='utf-8-sig'))
    archived = json.loads((capture/'result.json').read_text(encoding='utf-8-sig'))
    require(archived['accepted_steps']==list(range(1,10)) and archived['blobs']==manifest,
            'r8 capture acceptance mismatch')
    blobs = {}
    for item in manifest:
        data = (capture/Path(item['path'].replace(chr(92),'/')).name).read_bytes()
        require(len(data)==item['bytes'] and hashlib.sha256(data).hexdigest()==item['sha256'], 'r8 artifact mismatch')
        blobs[item['name']]=data
    require(len(blobs)==6 and hashlib.sha256(blobs['gmu-log']).hexdigest()==
            '0661947af2de4aeee2e9954c15802286bad835c6f0e3456a38d8710bdb3e9277','missing r8 bundle')
    descriptor=struct.unpack_from('<12I',blobs['hfi-q118'])
    size, rd, wr=descriptor[3], descriptor[10], descriptor[11]
    packet=struct.unpack_from('<4I',blobs['hfi-qdata'],4*rd)
    seq,=struct.unpack_from('<I',blobs['waiter'],0x24)
    require((rd,wr,seq,packet)==(364,368,258,(0x1020041e,1,255,4)), 'unexpected r8 packet')
    journal=decode(blobs['gmu-log'],profile='stock')
    result=correlate(dict(kind='host_snapshot',packet_index=rd,size=size,wr=wr,header=packet[0],sequence=seq),journal)
    return dict(evidence_class='archived_r8', target_header=hex(packet[0]), queue_read=rd, queue_write=wr,
                waiter_sequence=seq, journal_sha256=journal['sha256'], result=result)


def synthetic_checks():
    """A declared fixture crosses both slot 1023 and the low32 timer wrap."""
    from firmware_journal import RECORD
    header=0x1020041e
    host=dict(kind='host_publication',epoch='fixture',rd=364,wr=368,packet_index=364,
              header=header,sequence=258,size=1024,length_dwords=4,clock_domain='gmu_ao32',
              ticks=0xfffffff9,position='after_wr_before_doorbell',doorbell_issued=None)
    tags=[(10,0xfffffffa),(1,1),(7,364),(9,368),(2,(368<<16)|364),(3,4),(5,header),(4,368)]
    data=bytearray(0x4000)
    for i,(tag,value) in enumerate(tags):
        RECORD.pack_into(data,16*((1021+i)%1024),0x21,(0xfffffffa+i)&0xffffffff,0x52390000|tag,value)
    journal=decode(bytes(data),profile='r9')
    window=dict(oldest_slot=1021,count=len(tags),epoch='fixture',journal_sha256=journal['sha256'],
                order_source='fixture',identity_source='fixture',no_reuse_source='fixture',
                post_store_source='fixture',ao_source='fixture',irq_precedes_drain_source='fixture',ao_max_separation_ticks=1024)
    result=correlate(host,journal,window=window)
    require(result['association']=='full_header_and_post_store','synthetic fixture failed')
    return dict(evidence_class='synthetic',result=result)


def from_files(host_path,journal_path,profile,header,window_path=None):
    host_events=json.loads(host_path.read_text(encoding='utf-8-sig'))
    require(isinstance(host_events,list),'expected decoded HostPlan publication array')
    window=json.loads(window_path.read_text(encoding='utf-8-sig')) if window_path else None
    matches=[h for h in host_events if h['header']==header and (not window or h['epoch']==window['epoch'])]
    journal=decode(journal_path.read_bytes(),profile=profile)
    if len(matches)!=1:
        return dict(evidence_class='supplied_files',association='unresolved_host_identity',
                    host_matches=len(matches),journal_sha256=journal['sha256'])
    return dict(evidence_class='supplied_files',host=matches[0],journal_sha256=journal['sha256'],
                result=correlate(matches[0],journal,window=window))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    choice=parser.add_mutually_exclusive_group()
    choice.add_argument('--r8',type=Path,help='path to archived r8 directory (default: stock r8)')
    choice.add_argument('--synthetic',action='store_true',help='modeled tagged events only')
    choice.add_argument('--host-events',type=Path,help='decoded host publication JSON array')
    parser.add_argument('--journal',type=Path,help='binary GMU journal')
    parser.add_argument('--profile',choices=('stock','fwt4b','r9'))
    parser.add_argument('--header',type=lambda s:int(s,0),help='exact target packet header')
    parser.add_argument('--window',type=Path,help='JSON with independent order and epoch evidence')
    args=parser.parse_args()
    if args.host_events:
        if not args.journal or not args.profile or args.header is None:
            parser.error('--host-events needs --journal, --profile and --header')
        result=from_files(args.host_events,args.journal,args.profile,args.header,args.window)
    elif any(x is not None for x in (args.journal,args.profile,args.header,args.window)):
        parser.error('journal/profile/header/window require --host-events')
    else:
        result=synthetic_checks() if args.synthetic else replay_r8(args.r8)
    print(json.dumps(result,indent=2))


if __name__=='__main__':
    main()
