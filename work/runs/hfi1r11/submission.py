"""Offline, optional KD plan for the signed r10 miniport's virtual DMA submission path.

Generate commands only after the operator has verified the loaded module, the probe
words and free breakpoint IDs. The two FENCE_NOTIFY sites observe a miniport call
to Windows. This is neither a read of GPU fence memory nor proof of scanout.
"""
import argparse
from hashlib import sha256
from pathlib import Path

import pefile


IMAGE = Path(__file__).resolve().parents[1] / "hfi1r10/candidate/qcdxkm8250.signed.sys"
DIGEST = "60d7ee50c77f04f62442b1812b16066ba5c941b613772fd17f89f8b84c8159d1"

# ARM64 LE. +13c1c materializes the SubmitCommandVirtual DDI in stack slot
# +320 (DRIVER_INITIALIZATION_DATA at sp+50, slot +2d0). +29fcd4 saves the
# adapter and retains the submission args in x23. +2a016c loads the fence into
# w1 for the dispatch at +2a018c. All exits copy w19 to w0 at +2a0258.
EXPECTED = {
    0x13C1C: "6914009029c13291e88f01f9e99301f9",
    0x29FCB0: "fd7bbaa9",
    0x29FCD4: "f40300aaff0f00f9f41700f9f70301aa",
    0x2A004C: "e83740b9a8040837",
    0x2A0130: "e92a40b9e9230a29",
    0x2A016C: "e12a40b9e70319aa001740f9e6031a2a050080d2e40316aae303152ae203132a80023fd6f303002a",
    0x2A0258: "e003132aff830191",
    # type=1, DmaCompleted.{SubmissionFenceId, NodeOrdinal}, zeroed engine.
    # Both indirect calls use interface+0x80, passing DeviceHandle (+8).
    0x54F4: "38008052",
    0x56B0: "e80300911f7d00a91f7d01a9",
    0x5788: "28030036616a40b9e00314aaf80300b9621240b9e2070129b4430094",
    0x5768: "934240f948cb42f9ef0313aa00013fd6800640f9e103009160023fd6",
    0x15F30: "2b008052",
    0x15F48: "e80300911f7d00a91f7d01a9",
    0x15FCC: "a8030036480940b9eb0300b9e8070129",
    0x16018: "934240f9a809009008c942f9ef0313aa00013fd6800640f9e103009160023fd6",
}


def submit_spec(name, rva, arg, adapter, extra_fmt="", extra_args=""):
    # DXGKARG_SUBMITCOMMANDVIRTUAL layout from the ARM64 WDK d3dkmddi.h.
    fmt = ("adapter=%p arg=%p ctx=%p va=%p bytes=%x fence=%x src=%x "
           "flags=%x engine=%x node=%x" + extra_fmt)
    args = (f"{adapter},{arg},poi({arg}),poi({arg}+8),dwo({arg}+0x10),"
            f"dwo({arg}+0x28),dwo({arg}+0x2c),dwo({arg}+0x34),"
            f"dwo({arg}+0x38),dwo({arg}+0x3c)" + extra_args)
    return name, rva, fmt, args


SPECS = [
    submit_spec("SUBMIT", 0x29FCB0, "@x1", "@x0"),
    submit_spec("DISPATCH", 0x2A018C, "@x23", "poi(@sp+0x28)", " sent=%x dest=%p", ",@w1,@x20"),
    submit_spec("SUBMIT_RET", 0x2A0258, "@x23", "poi(@sp+0x28)", " status=%x", ",@w19"),
]
for name, rva in (("FENCE_NOTIFY_A", 0x5780), ("FENCE_NOTIFY_B", 0x16034)):
    SPECS.append((name, rva, "adapter=%p device=%p type=%x fence=%x node=%x engine=%x dest=%p",
                  "@x20,@x0,dwo(@x1),dwo(@x1+8),dwo(@x1+0xc),dwo(@x1+0x10),@x19"))

FILTERS = {name: "dwo(@x1) == 1" for name, *_ in SPECS if name.startswith("FENCE_NOTIFY")}
for name, arg in (("SUBMIT", "@x1"), ("DISPATCH", "@x23"), ("SUBMIT_RET", "@x23")):
    # Present, RedirectedPresent, Flip, FlipWithNoWait. Other submissions can
    # render content for this frame; ETW supplies that context when available.
    FILTERS[name] = f"dwo({arg}+0x34) & 0x36"


def verify(pe):
    for rva, expected in EXPECTED.items():
        raw = bytes.fromhex(expected)
        if pe.get_data(rva, len(raw)) != raw:
            raise ValueError(f"r10 instruction evidence mismatch at +{rva:x}")
    for _, rva, _, _ in SPECS:
        if not any(start <= rva < start + len(bytes.fromhex(data)) for start, data in EXPECTED.items()):
            raise ValueError(f"unchecked probe +{rva:x}")


def commands(start_id):
    if not 0 <= start_id <= 32 - len(SPECS):
        raise ValueError("five consecutive free breakpoint IDs from 0 to 31 are required")
    for bp_id, (name, rva, fmt, args) in enumerate(SPECS, start_id):
        # Emit read failures explicitly; no command here runs a debugger.
        marker = f"R11-{name}"
        arg = "@x23" if name in ("DISPATCH", "SUBMIT_RET") else "@x1"
        size = "0x14" if name.startswith("FENCE_NOTIFY") else "0x40"
        body = (f'.if ($vvalid({arg},{size})) {{ .if ({FILTERS[name]}) {{ '
                f'.printf "{marker} {fmt} thread=%p", {args},@$thread; .echo }} }} '
                f'.else {{ .echo {marker}-UNREADABLE }}; gc')
        yield f'bp{bp_id} qcdxkm8250+0x{rva:x} "' + body.replace('"', r'\"') + '"'


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--commands", action="store_true", help="print optional KD commands to stdout")
    ap.add_argument("--start-id", type=int, default=0)
    opts = ap.parse_args()
    data = IMAGE.read_bytes()
    if sha256(data).hexdigest() != DIGEST:
        raise ValueError("unexpected signed r10 image")
    verify(pefile.PE(data=data, fast_load=True))
    if opts.commands:
        print("\n".join(commands(opts.start_id)))
    else:
        print(f"{len(SPECS)} probe locations verified in sha256 {DIGEST}")
