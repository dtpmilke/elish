"""Offline definitions for the DSI interrupt and event-delivery side of r10.

The launch observer arms these only for the bounded first-start interval. All
arguments are saved CPU values or normal RAM. No probe reads MMIO afresh.
WAIT_OBJECT in launch.py records the independently selected waiter KEVENT.
"""

SPECS = [
    ("ISR", 0x14100, "adapter=%p msg=%x", "@x0,@w1"),
    ("MDSS", 0xA8930, "display=%x raw=%x", "@w20,@w9"),
    ("POLLREQ", 0xF4B8C, "display=%x ctx=%p first=%p second=%p",
     "@w0,@x20,poi(@x20+0x18),poi(@x20+0x20)"),
    ("IRQREAD", 0x101574, "port=%x raw=%x enables=%x reg=%p",
     "@w0,@w11,@w12,(@x10+0x110)"),
    ("IRQACK", 0x1015B4, "port=%x classes=%x", "@w0,@w1"),
    ("QUEUE", 0x29034, "pending=%p mask=%x display=%p", "@x8,dwo(@x8),@x20"),
    ("DEQUEUE", 0x33E64, "pending=%p mask=%x", "@x1,@w22"),
    ("DPCDONE", 0x33EA8, "mask=%x callback=%p", "@w0,@x19"),
    ("SELECT", 0x101160, "handle=%p class=%x obj=%p", "@x25,@w19,@x0"),
    ("SET", 0xDA12C, "obj=%p callee=%p caller=%p", "@x0,@x8,poi(@sp+8)"),
    ("SETRET", 0xDA130, "obj=%p previous=%x caller=%p", "@x19,@w0,poi(@sp+8)"),
]

# Keep unrelated classes out of the print stream. ISR/MDSS/IRQREAD retain
# non-DSI1 samples, since DSI1 at the parent can lead to a DSI0 child read.
# Use within a gate opened on the shared trigger, never from driver load onward.
FILTERS = {
    "QUEUE": "@x8 != 0",
    "DPCDONE": "@w0 == 0x8000",
    "SELECT": "@w19 == 1",
}

EXPECTED = {
    0x14100: "fd7bbaa9", 0xA8930: "2b010a0a", 0xF4B8C: "800e40f9",
    0x101574: "69010012", 0x1015B4: "5f970094", 0x29034: "884603f9",
    0x33E64: "bf3b03d5", 0x33EA8: "60023fd6", 0x101160: "cc63ff97",
    0xDA12C: "00013fd6", 0xDA130: "740000b4",
}
# Instructions sourcing the reported values, including the KeSetEvent IAT load.
SOURCE_BYTES = {
    0xA892C: "091140b9", 0x101518: "4b1141b9", 0x101570: "4b1141b9",
    0x1015B0: "21010c0a", 0x33E58: "36fc5f882afc0988c9ffff35",
    0xDA114: "88030090089941f9f40300aa0200805201008052e00313aa",
}

def verify(pe):
    """Check exact instruction bytes and the signed image's imported setter."""
    for rva, expected in {**SOURCE_BYTES, **EXPECTED}.items():
        reference = bytes.fromhex(expected)
        if pe.get_data(rva, len(reference)) != reference:
            raise ValueError(f"DSI delivery instruction mismatch at {rva:#x}")
    if not hasattr(pe, "DIRECTORY_ENTRY_IMPORT"):
        import pefile
        pe.parse_data_directories(directories=[pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_IMPORT"]])
    setter = pe.OPTIONAL_HEADER.ImageBase + 0x14A330
    if not any(d.dll.lower() == b"ntoskrnl.exe" and
               any(i.address == setter and i.name == b"KeSetEvent" for i in d.imports)
               for d in pe.DIRECTORY_ENTRY_IMPORT):
        raise ValueError("KeSetEvent IAT slot mismatch")
