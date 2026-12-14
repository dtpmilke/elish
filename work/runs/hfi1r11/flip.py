"""Offline KD command generator for the r10 QCDX MPO3 display path.

FLIP_PLANE carries the OS PresentId for every plane. FLIP_CONTEXT is an
enabled, single-context subset. FLIP_ROUTE is emitted for a single mapped
target inside this MPO3 request. Match requests by adapter, thread, frame,
and arg before considering (target, layer, PresentId). A successful DDI
return indicates acceptance. The MPO2 notification (interrupt type 10)
requires an item, callback call and return in one ISR frame, a runtime
callback address equal to dxgkrnl!DxgNotifyInterruptCB, and matching adapter,
target, layer and PresentId. Repeated IDs, lost samples, ambiguous topology,
and IRQ kinds 3/7 cannot independently identify a new displayed frame.
"""
import argparse
from pathlib import Path
import re
import sys

R10 = Path(__file__).resolve().parents[1] / "hfi1r10"
sys.path.insert(0, str(R10))
from plan import Point, image


# ARM64 r10: consuming loads and stores used for the DDI and interrupt ABI.
EXPECTED = {
    # Driver initialization table starts at sp+0x50: MPO3 occupies +0x348.
    0x13ca0: "c8ffff9008810b91e9d701f9e8cf01f9",
    0xb304: "f70300aaf60301aa",
    0xb358: "e003132aff832a91",
    0xb3f0: "73350034c80a40f90a7f40d3537d099be4830c91cc0240b9eba30c9114796af8880240b9686a24b8890640f9e8830291",
    0xb450: "891240b92a01007240300054811e40b93f040071612e0054881240f9090140f9092e00b4350540f9750100b5",
    0xb4a4: "a26a40b9",
    0xbc74: "e0d25df9e2031aaae1830091de610094",
    0x24430: "e90240b908ab47f9165969f8762d00b4c89252b9",
    0x240e8: "a89252b91700805228090034",
    0x2417c: "ab4e49f9",
    0x24194: "e87e40d3092d149b086380d22a0540b9597d089bc88a47f9",
    0x146b0: "4a018052ffa700b9ea9b00b9680240b9e8a300b9e8a307910d000014",
    0x146fc: "690640b9e85b00f9eae340b9e9ab00b9",
    0x14748: "080380d2297d089beba30791e8e307912a692bb8eac307913f6928b8c82140f928692af8c8194079",
    0x14b14: "934240f9b50900d0a8ca42f9ef0313aa00013fd6800640f9e163029160023fd6e83b40f9",
}

# Name, RVA, format, MASM arguments, optional filter ({base} binds to image).
SPECS = [
    ("FLIP_PLANE", 0xb41c,
     "adapter=%p arg=%p source=%x layer=%x present=%p index=%x flags=%x frame=%p",
     "@x23,@x22,@w12,dwo(@x20),@x9,@w24,dwo(@x20+0x10),@sp", ""),
    ("FLIP_CONTEXT", 0xb4a4,
     "adapter=%p arg=%p layer=%x present=%p context=%p allocation=%p frame=%p",
     "@x23,@x22,dwo(@x20),poi(@x20+8),poi(@x9),@x21,@sp", ""),
    ("FLIP_ROUTE", 0x24440,
     "display=%p source=%x target=%x frame=%p",
     "@x24,@w9,dwo(poi(@x22+0x1298)+4),(@x23-0x20)",
     "(@lr == {base}+0xbc84) & (dwo(@x22+0x1290) == 1)"),
    ("FLIP_RETURN", 0xb358, "adapter=%p arg=%p status=%x frame=%p",
     "@x23,@x22,@w19,@sp", ""),
    ("FLIP_NOTIFY_ITEM", 0x1476c,
     "adapter=%p target=%x index=%x layer=%x present=%p frame=%p",
     "@x20,dwo(@x19),@w21,dwo(@x14+8),@x8,@sp", ""),
    ("FLIP_NOTIFY_CALL", 0x14b30,
     "adapter=%p device=%p callback=%p kind=%x target=%x count=%x frame=%p",
     "@x20,@x0,@x19,dwo(@x1),dwo(@x1+8),dwo(@x1+0x10),@sp", "dwo(@x1) == 0xa"),
    ("FLIP_NOTIFY_RETURN", 0x14b34, "adapter=%p kind=%x frame=%p",
     "@x20,dwo(@sp+0x98),@sp", "dwo(@sp+0x98) == 0xa"),
]


def verify(pe=None):
    if pe is None:
        pe = image()
    for rva, encoded in EXPECTED.items():
        expected = bytes.fromhex(encoded)
        if pe.get_data(rva, len(expected)) != expected:
            raise ValueError(f"unexpected r10 instruction bytes at {rva:#x}")
    for _, rva, *_ in SPECS:
        if not any(start <= rva < start + len(bytes.fromhex(data))
                   for start, data in EXPECTED.items()):
            raise ValueError(f"probe outside verified instructions at {rva:#x}")
    return pe


def make_points(base, owner, first_id=22):
    pe = verify()
    if (not 0xffff800000000000 <= base <= 2**64 - pe.OPTIONAL_HEADER.SizeOfImage
            or base & 0xfff or not re.fullmatch("[0-9a-f]{32}", owner)
            or not 0 <= first_id <= 32 - len(SPECS)):
        raise ValueError("invalid kernel image base, owner or breakpoint IDs")
    points = []
    for index, (label, rva, fmt, args, cond) in enumerate(SPECS):
        body = (f'.printf "R11-{label} {fmt} thread=%p owner={owner}", '
                f'{args},@$thread; .echo')
        if cond:
            body = f'.if ({cond.format(base=hex(base))}) {{ {body} }}'
        body = f'.catch {{ {body} }}; gc'
        points.append(Point(first_id + index, base + rva, body))
    return points


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--base", type=lambda x: int(x, 0))
    ap.add_argument("--owner")
    ap.add_argument("--first-id", type=int, default=22)
    args = ap.parse_args()
    if args.base is None and args.owner is None:
        verify()
        print(f"Verified {len(SPECS)} flip probe sites in signed r10.")
    elif args.base is not None and args.owner:
        for point in make_points(args.base, args.owner, args.first_id):
            print(point.install())
    else:
        ap.error("--base and --owner must be supplied together")
