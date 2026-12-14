"""Find a QCDX DMA batch in a captured command ring from the same stop."""
import argparse
import json
from pathlib import Path
import struct
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "tasks/gmu-fwt1-20261117/buffer-review/HANG8"))
from ring_selector import N, header_ok, q


def decode_batch(words, start, fence, memstore_gpu, ring_gpu):
    # The KMD emits a COND_EXEC around a NOP that covers this batch's entire
    # body. The known physical wrap uses a separate padding NOP at ring end.
    header = words[start + 7]
    if not header_ok(header) or (header >> 16) & 127 != 0x10:
        raise ValueError("invalid body NOP")
    end = start + 8 + (header & 0x7fff)
    if end > N:
        raise ValueError("batch extends past physical end")
    offset = start + 8
    commands = []
    while offset < end:
        header = words[offset]
        count = header & 0x7fff
        if not header_ok(header) or offset + 1 + count > end:
            raise ValueError("invalid packet header or packet outside declared body")
        opcode = (header >> 16) & 127
        payload = words[offset + 1:offset + 1 + count]
        commands.append((offset, opcode, payload))
        offset += 1 + count
    if not commands or commands[-1][1:] != (0x6b, (0, 0, 0, 0)):
        raise ValueError("terminal CONTEXT_SWITCH_YIELD missing")
    if commands[0][1] != 0x3d or q(commands[0][2]) != memstore_gpu:
        raise ValueError("missing leading MEM_WRITE to memstore")
    done = []
    indirect = []
    for at, opcode, payload in commands:
        if opcode == 0x46 and len(payload) == 4 and payload[0] == 0x80000004:
            if q(payload[1:]) != memstore_gpu + 8 or payload[3] != fence:
                raise ValueError("completion destination or value differs")
            done.append(at)
        if opcode == 0x3f and len(payload) == 3:
            indirect.append(dict(offset_dw=at, gpu_va=q(payload), length_dw=payload[2]))
    if len(done) != 1:
        raise ValueError("expected a single CACHE_FLUSH_TS with IRQ")
    fields = dict(start_dw=start, end_dw_exclusive=end, length_dw=end-start,
                  start_write_dw=commands[0][0], completion_write_dw=done[0],
                  completion_destination=memstore_gpu+8, completion_value=fence,
                  yield_dw=commands[-1][0], indirect_buffers=indirect)
    if ring_gpu is not None:
        fields["completion_command_gpu_va"] = ring_gpu + 4*done[0]
    return fields, commands


def analyze(ring, *, fence, memstore_gpu, rptr=None, wptr=None, ring_gpu=None):
    if len(ring) != N*4:
        raise ValueError("expected the bound 64 KiB QCDX command ring")
    if not 0 <= fence <= 0xffffffff:
        raise ValueError("fence must fit GPU writeback width")
    if not 0 < memstore_gpu <= (1 << 64)-0x60 or memstore_gpu % 4:
        raise ValueError("invalid same-stop GPU memstore address")
    if ring_gpu is not None and (not 0 < ring_gpu <= (1 << 64)-N*4 or ring_gpu % 4):
        raise ValueError("invalid ring base")
    for pos in (rptr, wptr):
        if pos is not None and not 0 <= pos < N:
            raise ValueError("out-of-range ring index")
    words = struct.unpack("<16384I", ring)
    hits = []
    rejected = []
    cond = memstore_gpu + 0x28
    for s, h in enumerate(words):
        if h != 0x70c48006 or s+12 > N:
            continue
        if words[s+8:s+12] != (0x703d8003, memstore_gpu & 0xffffffff, memstore_gpu >> 32, fence):
            continue
        try:
            if q(words[s+1:s+3]) != cond or q(words[s+3:s+5]) != cond or words[s+5:s+7] != (0xffff, 1):
                raise ValueError("COND_EXEC predicate differs")
            batch, commands = decode_batch(words, s, fence, memstore_gpu, ring_gpu)
        except ValueError as err:
            rejected.append(dict(offset_dw=s, reason=str(err)))
            continue
        if rptr is not None:
            relative = (rptr-s) % N
            batch["rptr_inside_batch"] = relative < batch["length_dw"]
            batch["rptr_at_batch_end"] = relative == batch["length_dw"]
            batch["rptr_at_command"] = next((
                dict(offset_dw=at, opcode=op, word_within_packet=rptr-at)
                for at, op, payload in commands if at <= rptr < at+1+len(payload)), None)
        if wptr is not None:
            batch["wptr_at_batch_end"] = wptr == batch["end_dw_exclusive"] % N
        if rptr is not None and wptr is not None and rptr != wptr:
            batch["completion_word_in_rptr_to_wptr_arc"] = (batch["completion_write_dw"]-rptr) % N < (wptr-rptr) % N
        hits.append(batch)
    status = "unique" if len(hits)==1 and not rejected else "unresolved"
    return dict(status=status, fence=fence, memstore_gpu=memstore_gpu, rptr=rptr, wptr=wptr,
                candidates=hits, rejected=rejected)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ring", type=Path)
    for key in ("fence", "memstore-gpu", "ring-gpu", "rptr", "wptr"):
        parser.add_argument("--"+key, required=key in ("fence", "memstore-gpu"), type=lambda s: int(s, 0))
    args = vars(parser.parse_args())
    data = args.pop("ring").read_bytes()
    print(json.dumps(analyze(data, **args), indent=2))
