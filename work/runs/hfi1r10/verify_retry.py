"""Offline ARM64 instruction replay on both archived r9 display failure frames."""
import argparse
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import re
import struct

import capstone
import pefile


HERE = Path(__file__).resolve().parent
R9 = HERE.parent / "hfi1r9"
ARCHIVE = R9 / "live"
R9_IMAGE = R9 / "candidate/qcdxkm8250.signed.sys"
R10_IMAGE = HERE / "candidate/qcdxkm8250.signed.sys"
ENTRY, REPEAT, ADVANCE = 0xF40A4, 0xF3FD8, 0xF43AC
MASK = 0xFFFFFFFF


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def receipt(name, state):
    record = json.loads((ARCHIVE / name).read_text(encoding="utf-8-sig"))
    require(record["Consumed"] and record["ExitCode"] == 0 and not record["Errors"] and
            record["BootId"] == 1 and record["TargetState"] == state and
            record["Ack"] == f"__KD_ACK_{record['RequestId']}_END__", name)
    return record["Output"]


def addr(text):
    return int(text.replace("`", ""), 16)


@dataclass
class Frame:
    name: str
    thread: str
    sp: int
    locals: bytes
    offset: int = 0x10  # first captured byte is at SP+0x10

    def counter(self):
        return struct.unpack_from("<I", self.locals, 0x18 - self.offset)[0]


def captured(name, stack_file, locals_file, regs_file, mode, path, state):
    stack = receipt(stack_file, state)
    regs = receipt(regs_file, state)
    thread = re.search(r"\bTHREAD ([a-f0-9]+) ", stack)[1]
    frame = re.search(r"(?m)^([a-f0-9`]+)\s+[^\n]+ : qcdxkm8250\+0xf4154\s*$", stack)
    require(frame is not None and all(item in stack for item in path), f"{name}: call path")
    sp = addr(frame[1])
    values = {k: addr(v) for k, v in re.findall(r"\b(sp|x20|x23|x24|x26)=([0-9a-f`]+)", regs)}
    require(values == dict(sp=sp, x20=0x10101, x23=1, x24=mode, x26=1), f"{name}: frame registers")
    output = receipt(locals_file, state)
    data = bytearray()
    for start, first, second in re.findall(r"(\w{8}`\w{8})  (\w{8}`\w{8}) (\w{8}`\w{8})", output):
        require(addr(start) == sp + 0x10 + len(data), f"{name}: noncontiguous locals")
        data.extend(struct.pack("<QQ", addr(first), addr(second)))
    require(len(data) == 0x90 and struct.unpack_from("<I", data, 0x10)[0] == 3 and
            struct.unpack_from("<I", data, 0x4C)[0] == 0x10 and
            struct.unpack_from("<Q", data, 0x80)[0] == 0x10101, f"{name}: two-port frame")
    return Frame(name, thread, sp, bytes(data))


def frames():
    return [
        captured("display worker", "release-stack-bd005b78.json", "worker-release-locals-ecdca82f.json",
                 "worker-regs-f4154-569cd325.json", 0,
                 ("qcdxkm8250+0x1058f8", "qcdxkm8250+0xdb85c", "qcdxkm8250+0x23a90"), "break"),
        captured("TDR reset worker", "coresync/thread-ffff9402f1b74080-16-146f22.json",
                 "coresync/dq-fffff2099f4e8a50-L12-bf3b3f.json", "coresync/frame-r-6-04eb58.json",
                 0x48, ("qcdxkm8250+0x105818", "qcdxkm8250+0xdac30", "DdiResetFromTimeout",
                        "TdrResetFromTimeoutWorkItem"), "target_fatal"),
    ]


def disassemble(pe, rva, size):
    arm = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_ARM)
    code = {i.address: (i.mnemonic, i.op_str) for i in arm.disasm(pe.get_data(rva, size), rva)}
    require(len(code)*4 == size, f"incomplete decoding at {rva:#x}")
    return code


def step(code, frame, initial):
    """Interpret only the decoded instructions actually used by the retry block."""
    memory = bytearray(frame.locals)
    slot = 0x18 - frame.offset
    struct.pack_into("<I", memory, slot, initial)
    regs = {}
    pc = ENTRY
    for _ in range(len(code)):
        op, args = code[pc]
        pc += 4
        if (op, args) == ("ldr", "w0, [sp, #0x18]"):
            regs["w0"] = struct.unpack_from("<I", memory, slot)[0]
        elif (op, args) == ("mov", "w10, w0"):
            regs["w10"] = regs["w0"]
        elif (op, args) == ("sub", "w0, w0, #1"):
            regs["w0"] = (regs["w0"] - 1) & MASK
        elif (op, args) == ("str", "w0, [sp, #0x18]"):
            struct.pack_into("<I", memory, slot, regs["w0"])
        elif op == "cbz":
            reg, dest = args.split(", #")
            if regs[reg] == 0:
                pc = int(dest, 0)
        elif (op, args) == ("ldr", "x8, [sp, #0x98]"):
            regs["x8"] = struct.unpack_from("<Q", memory, 0x98 - frame.offset)[0]
        elif op == "b":
            pc = int(args.removeprefix("#"), 0)
        else:
            raise ValueError(f"unsupported retry instruction {op} {args}")
        if pc in (ADVANCE, REPEAT):
            require(memory[:slot] == frame.locals[:slot] and memory[slot+4:] == frame.locals[slot+4:],
                    "retry modified neighbouring locals")
            return pc, struct.unpack_from("<I", memory, slot)[0]
    raise ValueError("retry block did not exit")


def verify(candidate=R10_IMAGE):
    require(sha256(R9_IMAGE.read_bytes()).hexdigest() ==
            "b8c2e307f09e26a35fca7690f8d31b6a4d575e8dd78000c1c3f264a5ecc7dced", "r9 image identity")
    ref = pefile.PE(str(R9_IMAGE), fast_load=True)
    pe = pefile.PE(str(candidate), fast_load=True)
    old = disassemble(ref, ENTRY, 0x1C)
    fixed = disassemble(pe, ENTRY, 0x1C)
    # The next port bypasses the counter initializer (+f3f74). Check both
    # actual branches and unchanged control flow into/out of this shared block.
    for a, b in ((0xF3E80, ENTRY), (ENTRY+0x1C, 0xF43D8)):
        require(pe.get_data(a, b-a) == ref.get_data(a, b-a), "neighbouring display code changed")
    require(disassemble(pe, 0xF43CC, 4)[0xF43CC] == ("b", "#0xf3f78"), "port advance destination")
    require(disassemble(pe, 0xF3F74, 4)[0xF3F74] == ("str", "w9, [sp, #0x18]"), "initial budget store")
    cases = []
    for frame in frames():
        saved = frame.counter()
        require(saved > 0xF0000000, "expected archived wrapped counter")
        for count in (0, 1, 2, 3, 0x7fffffff, 0x80000000, saved, MASK):
            observed = step(fixed, frame, count)
            expected = (REPEAT, count-1) if count else (ADVANCE, 0)
            require(observed == expected, f"{frame.name}: incorrect transition on {count:#x}")
            previous = step(old, frame, count)
            require(previous == (expected if count else (ADVANCE, MASK)), "incorrect r9 control result")
        # Exhaust a fresh shared budget on port 0, then fail port 1 once.
        # Also cover port 0 succeeding early and carrying unused retries.
        for initial in (0, 1, 2):
            for used in range(initial+1):
                left = initial
                for _ in range(used):
                    dest, left = step(fixed, frame, left)
                    require(dest == REPEAT, "budget consumed too early on port 0")
                for expected_left in reversed(range(initial-used)):
                    require(step(fixed, frame, left) == (REPEAT, expected_left), "wrong inherited budget on port 1")
                    left = expected_left
                require(step(fixed, frame, left) == (ADVANCE, 0), "port 1 underflow")
            for code, expected_carry in ((old, MASK), (fixed, 0)):
                left = initial
                for _ in range(initial):
                    _, left = step(code, frame, left)
                require(step(code, frame, left) == (ADVANCE, expected_carry), "wrong exhausted carry")
                require(step(code, frame, expected_carry) == (
                    (ADVANCE, 0) if expected_carry == 0 else (REPEAT, MASK-1)), "wrong port 1 retry")
        cases.append(dict(path=frame.name, thread=frame.thread, frame_sp=hex(frame.sp),
                          slot=hex(frame.sp+0x18), archived_counter=hex(saved), handle="0x10101",
                          when_preexisting_value_replayed=hex(step(fixed, frame, saved)[1])))
    return dict(scope="Offline instruction replay using archived frame data. Boundary budgets substituted locally.",
                image_sha256=sha256(Path(candidate).read_bytes()).hexdigest(),
                r9_exhaustion_carry=hex(MASK), candidate_exhaustion_carry=0, frames=cases,
                decoded={hex(rva): " ".join(insn) for rva, insn in fixed.items()})


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--image", type=Path, default=R10_IMAGE)
    cli.add_argument("--out", type=Path, default=HERE / "retry-verification.json")
    args = cli.parse_args()
    report = json.dumps(verify(args.image), indent=2)
    args.out.write_text(report + "\n", encoding="utf-8")
    print(report)
