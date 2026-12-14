"""Recheck the archived r8 HFI timeout using its six verified blobs, without KD."""
import hashlib
import json
from pathlib import Path
import struct

RUN = Path(__file__).resolve().parent

def words(data, offset, count):
    return struct.unpack_from(f'<{count}I', data, offset)

def main():
    capture = RUN / 'capture'
    manifest = json.loads((RUN/'verified.json').read_text(encoding='utf-8-sig'))
    source = json.loads((capture/'result.json').read_bytes())
    assert source['blobs'] == manifest and source['accepted_steps'] == list(range(1, 10))
    blobs = {}
    for row in manifest:
        data = (capture / Path(row['path']).name).read_bytes()
        assert len(data) == row['bytes'] and hashlib.sha256(data).hexdigest() == row['sha256']
        blobs[row['name']] = data
    assert len(blobs) == 6
    queue = []
    for n in range(3):
        descriptor = words(blobs['hfi-q118'], n*48, 12)
        size, rd, wr = descriptor[3], descriptor[10], descriptor[11]
        assert size == 1024 and max(rd,wr) < size
        queue.append(dict(size=size, read=rd, write=wr, pending=(wr-rd)%size))
    qdata = blobs['hfi-qdata']
    rd = queue[0]['read']
    assert rd >= 8 and rd+4 <= 1024
    header, ack_policy, perf, bw = words(qdata, rd*4, 4)
    seq = header >> 20
    assert words(blobs['waiter'], 0x24, 1)[0] == seq
    log = list(struct.iter_unpack('<4I', blobs['gmu-log']))
    assert len(log) == 1024
    rx = [(i,h) for i,(typ,t,a,h) in enumerate(log) if (typ,a)==(0x21,2)]
    tx = [(i,h) for i,(typ,t,a,h) in enumerate(log) if (typ,a)==(0x21,3)]
    examples = []
    for delta in (2,1,0):
        q0pos = rd - delta*4
        msg = words(qdata, q0pos*4, 4)
        ack_slots = [(i,words(qdata,4096+i*4,4)) for i in range(0,1024,4)
                     if words(qdata,4096+i*4,2)[1]==msg[0]
                     and words(qdata,4096+i*4,1)[0]&0xfffff==0x1031e]
        examples.append(dict(sequence=hex(msg[0]>>20), q0_index=q0pos,
            message=[hex(w) for w in msg],rx_slots=[i for i,h in rx if h==msg[0]],
            q1_ack_slots=[i for i,_ in ack_slots],
            gmu_tx_candidates=[i for i,h in tx if any(h==ack[0] for _,ack in ack_slots)]))
    q1 = queue[1]
    retained = [words(qdata, 4096+4*((q1['read']+i)%q1['size']), 4)
                for i in range(0, q1['size'], 4)]
    assert all((a>>16)&0xf == 1 and a&0xff == echo&0xff and err==0 for a,echo,err,_ in retained)
    assert [echo>>20 for _,echo,_,_ in retained] == list(range(2, 0x102))
    edges=[i for i,r in enumerate(log) if (log[(i+1)%len(log)][1]-r[1])%2**32 >= 2**31]
    timeout_count,other_count = words(blobs['H'],0x196c,2)
    print(json.dumps(dict(verified_blobs=len(blobs), queues=queue, header=hex(header),
        seq=seq, ack_policy=ack_policy, perf=perf, bandwidth=bw, examples=examples,
        target_header_occurrences_in_log=sum(r.count(header) for r in log),
        gmu_records=len(log), rx_records=len(rx),timestamp_backward_edges=edges,
        q120obj_words_at_0xc=[hex(x) for x in words(blobs['hfi-q120obj'],0xc,3)],
        h_196c=timeout_count,h_1970=other_count),indent=2))

if __name__=='__main__':
    main()
