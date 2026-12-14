"""Exercise the generated r19 callback observer using offline ARM64 CDB."""
import hashlib
import json
import os
from pathlib import Path
import re
import struct
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
R16 = HERE.parent / "hfi1r16"
R18 = HERE.parent / "hfi1r18/kd-01"
sys.path.insert(0, str(R16))
from verify_trigger import fixture

MODULE = 0x40000000
ADAPTER = 0x60000000
ENGINE = 0x60010000
COLLECTOR = 0x60020000
PAGE = 0x60040000
MAP = 0x60030100
METHOD = MODULE + 0x1fc60
RETURN = MODULE + 0x190a4


def make_dump(path, cp, root, wrong_owner=False, result=1, method=METHOD):
    fixture(path, (R18 / "event540.bin").read_bytes())
    data = bytearray(path.read_bytes())
    count, directory = struct.unpack_from("<II", data, 8)
    streams = {kind: (size, loc) for kind, size, loc in
               struct.iter_unpack("<III", data[directory:directory+count*12])}
    size, mem = streams[5]
    ram = {va: offset for va, _, offset in
           struct.iter_unpack("<QII", data[mem+4:mem+size])}
    offsets = [(MODULE, 0x14c288, METHOD), (ENGINE, 0x13b8, COLLECTOR),
               (ENGINE, 0x10, MAP), (ENGINE, 0x13e0, root),
               (COLLECTOR, 0, MODULE+0x14c270), (COLLECTOR, 0x20, MAP),
               (COLLECTOR, 0x50, ENGINE+0x280+int(wrong_owner))]
    for base, offset, value in offsets:
        struct.pack_into("<Q", data, ram[base]+offset, value)
    # Prior observer had a second mandatory predicate; satisfy it to isolate its pointer bug.
    struct.pack_into("<I", data, ram[ENGINE]+0x78, 0xdeadbeef)
    struct.pack_into("<I", data, ram[MODULE]+0x190a4, 0x52800037)
    for offset, value in [(0, cp["before"]["started"]), (8, cp["before"]["completed"])]:
        struct.pack_into("<I", data, ram[PAGE]+offset, value)
    stack = ram[0x30000000]+0x78
    struct.pack_into("<QIIIIQIIQII", data, stack, cp["ring_gpu"], 0x3ed, 0x374, 0x4000,
                     0x10d, 0x29007a0000, 0x393, 0, 0x29006e0000, 0x120, 0)
    _, exc = streams[6]
    ctx, = struct.unpack_from("<I", data, exc+164)
    for reg, val in [(0, result), (19, method), (25, COLLECTOR)]:
        struct.pack_into("<Q", data, ctx+8+8*reg, val)
    struct.pack_into("<Q", data, ctx+264, RETURN)
    struct.pack_into("<Q", data, exc+24, RETURN)
    path.write_bytes(data)


def execute(debugger, dump, action, cmd):
    if not action.endswith("; gc"):
        raise ValueError("expected trace action ending in gc")
    cmd.write_text(action[:-4]+"\nq\n", encoding="ascii")
    search = HERE.parents[2] / "data/kd/sym"
    proc = subprocess.run([debugger, "-z", dump, "-sins", "-y", search, "-cf", cmd],
                          capture_output=True, timeout=45)
    log = proc.stdout.decode(errors="replace")
    if proc.returncode or re.search(r"Syntax error|Memory access error|Bad register", log, re.I):
        raise RuntimeError(log[-2500:])
    return [line.strip() for line in log.splitlines() if line.startswith(("R19_", "R17_CP_REGS H="))]


def verify():
    debugger = Path(os.environ.get("R16_CDB", str(Path(os.environ["ProgramFiles"]) /
                    "WindowsApps/Microsoft.WinDbg_1.2610.1001.0_x64__8wekyb3d8bbwe/amd64/cdb.exe")))
    action_file = HERE / "prepared-01/on-cp-regs.kd"
    action = action_file.read_text().strip()
    old = (R18 / "on-cp-regs.kd").read_text().strip()
    cp = json.loads((R18 / "cp-summary.json").read_bytes())
    root = json.loads((R18 / "ib/manifest.json").read_bytes())["pages"][0]["pa"]
    cases = []
    with tempfile.TemporaryDirectory(dir=HERE) as temp:
        dump, cmd = Path(temp)/"offline.dmp", Path(temp)/"action.kd"
        for case, probe, props in [("valid", action, {}), ("r18_guard", old, {}),
                                    ("broken_backlink", action, {"wrong_owner": True}),
                                    ("failed_callback", action, {"result": 0}),
                                    ("foreign_callback", action, {"method": METHOD+4})]:
            make_dump(dump, cp, root, **props)
            lines = execute(debugger, dump, probe, cmd)
            rows = [s for s in lines if s.startswith(("R19_CP_REGS A=", "R17_CP_REGS H="))]
            if case == "valid":
                if len(rows) != 1:
                    raise ValueError(f"valid fixture yielded {lines}")
                parsed = {k:int(v.replace("`",""), 16)
                          for k,v in re.findall(r"([A-Z0-9]+)=([0-9a-fA-F`]+)", rows[0])}
                expected = dict(A=ADAPTER,H=ENGINE,D=COLLECTOR,ROOT=root,START=16,DONE=15,
                                RB=cp["ring_gpu"],WPTR=0x3ed,RPTR=0x374,CAP=0x4000,CTL=0x10d,
                                IB1=0x29007a0000,REM1=0x393,IB2=0x29006e0000,REM2=0x120)
                if parsed != expected:
                    raise ValueError((parsed, expected))
            elif rows:
                raise ValueError(f"{case} accepted an invalid sample: {rows}")
            elif probe == action and not any(s.startswith("R19_SKIP_") for s in lines):
                raise ValueError(f"{case} missing rejection evidence: {lines}")
            cases.append({"case":case,"lines":lines})
    return {"source":"offline CDB ARM64 fixture with real r18 event540, root, fence and buffer identities; CPU pointers, CP registers and timing modeled",
            "action_sha256":hashlib.sha256(action_file.read_bytes()).hexdigest(),"cases":cases}


if __name__ == "__main__":
    print(json.dumps(verify(), indent=2))
