"""Replay only the hardware r9 archive with the captured producer-head bracket."""
import collections
import hashlib
import json
from pathlib import Path
import struct

from host_publication import HostPlan
from firmware_journal import decode
from correlate import correlate
from prepare_signed import SIGNED

LIVE = Path(__file__).resolve().parent/'live'
CAP = LIVE/'capture'


def load(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def words(data, ofs, count):
    return struct.unpack_from(f'<{count}I',data,ofs)


def main():
    result=load(CAP/'result.json')
    assert result['status']=='COMPLETE' and result['accepted_steps']==list(range(1,10))
    blobs={}
    for entry in result['blobs']:
        data=Path(entry['path']).read_bytes()
        assert len(data)==entry['bytes'] and hashlib.sha256(data).hexdigest()==entry['sha256']
        blobs[entry['name']]=data
    assert len(blobs)==6
    pins=load(LIVE/'identity.json')
    texts=(LIVE/'kd-through-capture.log').read_text(errors='replace')
    host=HostPlan(pins['base'],pins['owner'],SIGNED).decode(texts,pins['session'])
    head=load(LIVE/'head-bracket.json')
    desc=words(blobs['hfi-q118'],0,12)
    rd,wr=desc[-2:]
    msg=words(blobs['hfi-qdata'],rd*4,4)
    seq=words(blobs['waiter'],0x24,1)[0]
    assert seq==msg[0]>>20
    pending, = [h for h in host if h['header']==msg[0]]
    assert (rd,wr)==(pending['packet_index'],pending['wr'])
    fw=decode(blobs['gmu-log'],profile='r9')
    rows=fw['records']
    assert head['same_sampled_head'] and head['next_slot']==30
    # Last complete directly attributable exchange. Slot 29 has an older timestamp.
    assert rows[29]['ticks']<rows[28]['ticks']
    good, = [h for h in host if h['header']==0x0250041e]
    first,last=6,28
    assert all(rows[i]['ticks']<=rows[i+1]['ticks'] for i in range(first,last))
    assert good['ticks']<rows[first]['b']<=rows[last]['ticks']<pending['ticks']<=head['ao64_samples'][0]<2**32
    window=dict(oldest_slot=first,count=last-first+1,journal_sha256=fw['sha256'],epoch=pins['session'],
                order_source='physical 6..28 before next-slot 30; slot 29 excluded due to stale timestamp',
                identity_source='same break, signed loaded image, KD session, host owner and H',
                no_reuse_source='unique exact publication for each vote in bounded interval',
                ao_source='common AO low32; host samples and head bracket in first AO64 period',
                ao_max_separation_ticks=head['ao64_samples'][0]-good['ticks'],
                post_store_source='signed r9 emits tag 04 after stock STR at 6674',
                irq_precedes_drain_source='same callback, INFO bit 0, Q0 and saved first-call LR')
    success=correlate(good,fw,window=window)
    assert success['association']=='full_header_and_post_store'
    acknowledgements=[(index,words(blobs['hfi-qdata'],4096+4*index,4)) for index in range(0,1024,4)]
    report=dict(files_verified=result['blobs'],first_timeout_count=words(blobs['H'],0x196c,1)[0],
                stop_thread=load(LIVE/'timeout-thread.json'),published_votes=len(host),
                requested_sequence=0x102,requested_host_publications=[h for h in host if h['sequence']==0x102],
                requested_gmu_headers=[r for r in rows if r['kind'] in ('rx','header') and r['sequence']==0x102],
                timeout=dict(seq=seq,packet=[hex(i) for i in msg],host= pending, host_snapshot_rd=rd,
                             host_snapshot_wr=wr,gmu_matching_header_slots=[r['slot'] for r in rows if
                             r['kind'] in ('rx','header') and r['b']==msg[0]],
                             q1_ack_slots=[i for i,w in acknowledgements if w[1]==msg[0] and w[0]&0xfffff==0x1031e]),
                head_bracket=head['ao64_samples'],next_slot=head['next_slot'],slot28=rows[28],slot29=rows[29],
                last_success=success,last_success_host=good,
                last_success_ack=[(i,w) for i,w in acknowledgements if w[1]==good['header'] and w[0]&0xfffff==0x1031e],
                retained_types=collections.Counter(r['kind'] for r in rows))
    (LIVE/'host-publications.json').write_text(json.dumps(host,indent=2))
    (LIVE/'hardware-analysis.json').write_text(json.dumps(report,indent=2))
    print('timeout',hex(seq),rd,wr,'last success',success['association'], 'verified',len(blobs))


if __name__=='__main__':
    main()
