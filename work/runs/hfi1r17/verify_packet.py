"""Replay an archived hardware batch and deliberately damaged copies."""
from pathlib import Path
import json
import struct
from packet import analyze


def verify():
    runs = Path(__file__).resolve().parent.parent
    prefix = "hang1-20261118-"
    ring = (runs / (prefix + "gpuring.bin")).read_bytes()
    engine = (runs / (prefix + "H.bin")).read_bytes()
    options = dict(fence=17, memstore_gpu=struct.unpack_from("<Q", engine, 0x290)[0],
                   ring_gpu=struct.unpack_from("<Q", engine, 0x12d0)[0])
    original = analyze(ring, **options)
    assert original["status"] == "unique"
    batch, = original["candidates"]
    assert (batch["start_dw"], batch["completion_write_dw"], batch["end_dw_exclusive"]) == (925, 983, 1005)
    assert batch["completion_command_gpu_va"] == options["ring_gpu"] + 4*983
    assert [ib["offset_dw"] for ib in batch["indirect_buffers"]] == [961]

    # Index boundary cases use controlled pointers on the unchanged real ring.
    inside = analyze(ring, **options, rptr=962, wptr=1005)["candidates"][0]
    assert inside["rptr_at_command"] == dict(offset_dw=961, opcode=0x3f, word_within_packet=1)
    assert inside["wptr_at_batch_end"] and inside["completion_word_in_rptr_to_wptr_arc"]
    assert "completion_word_in_rptr_to_wptr_arc" not in analyze(ring, **options, rptr=962, wptr=962)["candidates"][0]
    assert analyze(ring, **options, rptr=16383, wptr=1005)["candidates"][0]["completion_word_in_rptr_to_wptr_arc"]
    for index in (983, 985, 987):
        damaged = bytearray(ring)
        damaged[4*index] ^= 1
        res = analyze(damaged, **options)
        assert res["status"] == "unresolved" and res["rejected"]
    end = batch["end_dw_exclusive"]
    start = batch["start_dw"]
    duplicate = bytearray(ring)
    duplicate[-4*(end-start):] = ring[4*start:4*end]
    duplicates = analyze(duplicate, **options)
    assert duplicates["status"] == "unresolved" and len(duplicates["candidates"]) == 2
    assert analyze(ring, **{**options, "memstore_gpu": options["memstore_gpu"]+0x1000})["status"] == "unresolved"
    return dict(archive=prefix+"gpuring.bin", batch=batch, damaged_and_boundary_cases="passed")


if __name__ == "__main__":
    print(json.dumps(verify(), indent=2))
