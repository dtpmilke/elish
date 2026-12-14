"""Transport for the fixed r6 commands, using the pinned adapter and v3 sender queue."""
from dataclasses import asdict, dataclass
import math
from pathlib import Path
import re
import sys
import time
from uuid import uuid4

from logger import make_logger
from trace_transport import CONTEXT_COMMAND

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "hfi-kd-adapter"))
from host_adapter import kd_output_lines, model, require, strict_json


@dataclass(frozen=True)
class Reply:
    raw: str
    cursor: str
    output: str
    probe: dict


def history(raw):
    commands = []
    for line in raw.splitlines():
        if line.lstrip().startswith(">>>"):
            require(line.startswith(">>> "), "malformed KD transcript")
            commands.append(line[4:])
        require(not re.search(r"(?i)^(?:\d+: kd>\s*)?(?:Connected to Windows|Shutdown occurred|"
                              r"Target machine rebooted|(?:ModLoad:|ModUnload:|Unload module)\s+.*qcdxkm8250)", line),
                "module/session changed")
    return commands


def break_id(probe):
    stop = probe["Status"]["Raw"].get("BreakSinceUtc")
    require(probe["Status"]["EffectiveState"] == "break" and not probe["Pending"]
            and isinstance(stop, str) and stop, "expected confirmed stop")
    return stop


class Wire:
    def __init__(self, adapter, owner):
        self.adapter = adapter
        self.owner = owner
        self.plan = make_logger(adapter.pins.module_base, owner, adapter.pins.driver_path)
        require(adapter._module_incarnation and adapter._owned_bp == adapter._expected_bp(owner)
                and adapter._install_cursor, "missing current owned ID17 installation")
        self.epoch = adapter._module_incarnation
        self.pending = False
        self.running = False
        self.listing = None
        self.probe = adapter._probe()
        break_id(self.probe)
        self.cursor = self.probe["LogPos"]
        raw = adapter._raw_interval(adapter._install_cursor, self.cursor)
        commands = history(raw)
        require(len(commands) == 2 and commands[0].startswith("!hfi_bridge.hfi install ")
                and f" owner={owner} " in commands[0], "foreign request since installation")
        nonce = re.search(r" install req=([0-9a-f]{32}) ", commands[0])
        require(nonce is not None, "missing install nonce")
        confirmed = self._confirmed_file(nonce[1])
        require(confirmed["bridge"]["mutation"] == "installed" and confirmed["bridge"]["owner"] == owner
                and confirmed["post_context"]["identity"]["module_incarnation"] == self.epoch
                and confirmed["sender"]["LogPos"] == adapter._install_cursor
                and commands[1] == ".echo " + confirmed["sender"]["Ack"]
                and kd_output_lines(raw).count(confirmed["sender"]["Ack"]) == 1, "unconfirmed install baseline")

    def _confirmed_file(self, nonce):
        return strict_json((self.adapter.journal / f"{nonce}-confirmed.json").read_text(encoding="utf-8"))

    def _remaining(self, deadline):
        return self.adapter._stage_budget(deadline - self.adapter.now())

    def _pre(self, deadline):
        require(not self.pending and not self.running and not self.adapter.pending, "unreconciled wire")
        probe = self.adapter._probe(timeout=min(4., self._remaining(deadline)))
        require(self.epoch == self.adapter._module_incarnation and
                break_id(probe) == break_id(self.probe), "unexpected stop/epoch before dispatch")
        require(not history(self.adapter._raw_interval(self.cursor, probe["LogPos"])), "foreign request before dispatch")
        return probe

    def _dispatch(self, command, kind, pre, seconds):
        p = self.adapter.pins
        nonce = uuid4().hex
        name = f"wire-{nonce}-pending.json"
        self.adapter._write(name, dict(library=str(Path(p.tools_dir) / "kdv3-lib.ps1"),
            kd_dir=p.kd_dir, boot_id=p.boot_id, wrapper_pid=p.wrapper_pid, kd_pid=p.kd_pid,
            wrapper_start_ticks=p.wrapper_start_ticks, kd_start_ticks=p.kd_start_ticks,
            kernel_base=p.kernel_base, break_since=break_id(pre), cursor=pre["LogPos"],
            kind=kind, command=command, seconds=math.floor(seconds)))
        self.pending = True
        result = self.adapter.sender._run(["-File", str(HERE / "wire_queue.ps1"),
                                          "-Config", str(self.adapter.journal / name)], seconds)
        self.adapter._write(f"wire-{nonce}-sender.json", result)
        return nonce, result

    def allow_read(self, kdtext):
        return kdtext in ("bl", CONTEXT_COMMAND)

    def command(self, kdtext, timeout):
        deadline = self.adapter.now() + timeout
        pre = self._pre(deadline)
        if kdtext not in ("pt", "t") and not self.allow_read(kdtext):
            require(self.listing is not None, "current checked bl required before breakpoint mutation")
            if kdtext.startswith("bp18 "):
                require(kdtext == self.plan.install(self.listing), "unexpected ID18 install")
            else:
                require(kdtext == "bc 18" and kdtext == self.plan.clear(self.listing), "unexpected KD command")
        nonce, sender = self._dispatch(kdtext, "ordinary", pre, self._remaining(deadline))
        step = kdtext in ("pt", "t")
        post = self.adapter._probe(timeout=min(4., self._remaining(deadline)), allow_running=step)
        if step:
            # The independent wrapper can report running at ACK time: it waits
            # for a quiet bare prompt before publishing a fresh stopped epoch.
            require(sender.get("TargetState") in ("running", "break"), "unknown step state at ACK")
            while post["Status"]["EffectiveState"] != "break" or break_id(post) == break_id(pre):
                require(deadline - self.adapter.now() >= 1.05, "step lacks a fresh confirmed stop")
                time.sleep(.05)
                post = self.adapter._probe(timeout=min(4., self._remaining(deadline)), allow_running=True)
        else:
            require(break_id(post) == break_id(pre), "unexpected stop after command")
        interval = self.adapter._raw_interval(pre["LogPos"], post["LogPos"])
        if step and sender["TargetState"] == "running":
            # Retain the original sender envelope. Only the later idle probe
            # certifies stopped state; validate every other v3 receipt field.
            req = sender.get("RequestId", "")
            require(sender.get("ExitCode") == 0 and sender.get("Consumed") is True
                    and sender.get("State") == "acknowledged" and not sender.get("Errors")
                    and sender.get("BootId") == self.adapter.pins.boot_id
                    and re.fullmatch(r"[0-9a-f]{32}", req)
                    and sender.get("Ack") == f"__KD_ACK_{req}_END__", "invalid step ACK")
            self.adapter._raw_interval(pre["LogPos"], sender["LogPos"])
            ack_raw = self.adapter._raw_interval(sender["LogPos"], sender["LogPosEnd"])
            self.adapter._raw_interval(sender["LogPosEnd"], post["LogPos"])
            require(kd_output_lines(ack_raw).count(sender["Ack"]) == 1, "missing raw step ACK")
        else:
            self.adapter._confirmed(sender, pre, post)
        require(history(interval) == [kdtext, ".echo " + sender["Ack"]],
                "foreign or missing transcript around command")
        raw = interval
        require(not re.search(r"(?im)^\s*(?:syntax error|could not|unable to|memory access error|error\b)", 
                              "\n".join(kd_output_lines(raw))), "KD reported command error")
        self.adapter._write(f"wire-{nonce}-confirmed.json", dict(raw=raw, cursor=post["LogPos"],
                            break_since=break_id(post), epoch=self.epoch))
        output = "\n".join(line for line in kd_output_lines(raw)
                           if line and not line.startswith(">>> ") and line != sender["Ack"])
        require(self.adapter.now() <= deadline, "command verification exceeded deadline")
        self.listing = output if kdtext == "bl" else None
        self.cursor, self.probe, self.pending = post["LogPos"], post, False
        return Reply(raw, self.cursor, output, post)

    def native(self, timeout):
        deadline = self.adapter.now() + timeout
        pre = self._pre(deadline)
        nonce = uuid4().hex
        request = model.Request(nonce, "inspect", self.owner, self.adapter._context_from(pre),
                                self.adapter._expected_bp(self.owner), self.adapter.clock_source,
                                min(7., self._remaining(deadline)))
        self.pending = True
        receipt = self.adapter.exchange(request)
        envelope = self._confirmed_file(nonce)
        post = self.adapter._probe(timeout=min(4., self._remaining(deadline)))
        require(break_id(post) == break_id(pre), "stop changed during native inspect")
        cmds = history(self.adapter._raw_interval(pre["LogPos"], post["LogPos"]))
        require(len(cmds) == 2 and cmds[0].startswith(f"!hfi_bridge.hfi inspect req={nonce} owner={self.owner} ")
                and cmds[1] == ".echo " + envelope["sender"]["Ack"], "foreign command during native inspect")
        facts = envelope["bridge"]["facts"]
        require(facts["module_incarnation"] == self.epoch and facts["module_epoch_verified"] is True,
                "native module incarnation changed")
        hit = facts["hit_owner"] if facts["hit_confirmed"] else ""
        consumed = self.owner if receipt.snapshot.consumed == (request.breakpoint,) else ""
        require(self.adapter.now() <= deadline, "native verification exceeded deadline")
        self.cursor, self.probe, self.pending = post["LogPos"], post, False
        return asdict(receipt.snapshot), hit, consumed

    def go(self, timeout):
        deadline = self.adapter.now() + timeout
        pre = self._pre(deadline)
        nonce, sender = self._dispatch("g", "continue", pre, self._remaining(deadline))
        require(sender["ExitCode"] == 3 and sender["State"] == "dispatched_not_completed"
                and sender["Consumed"] is True and sender["BootId"] == self.adapter.pins.boot_id
                and not sender["Errors"] and re.fullmatch(r"[0-9a-f]{32}", sender["RequestId"])
                and sender["LogPos"] == pre["LogPos"], "continue dispatch not confirmed")
        raw = self.adapter._raw_interval(sender["LogPos"], sender["LogPosEnd"])
        require(history(raw) == ["g"], "continue transcript mismatch")
        self.adapter._write(f"wire-{nonce}-dispatched.json", dict(start=sender["LogPos"], raw=raw))
        require(self.adapter.now() <= deadline, "continue verification exceeded deadline")
        self.running, self.pending, self.listing = True, False, None
        self.cursor = sender["LogPos"]
        return self.cursor

    def adopt_stop(self, probe, start_cursor):
        require(not self.pending and self.running and self.cursor == start_cursor, "unexpected stop handoff")
        fresh = self.adapter._probe()
        require(break_id(fresh) == break_id(probe) != break_id(self.probe)
                and fresh["LogPos"] == probe["LogPos"] and self.adapter._module_incarnation == self.epoch,
                "stop changed during handoff")
        raw = self.adapter._raw_interval(start_cursor, fresh["LogPos"])
        commands = history(raw)
        require(commands and commands[0] == "g" and all(
            re.fullmatch(r"\[break-in (?:requested|attempt \d+/\d+ method=[\w-]+|result: (?:ok|already_break) attempts=\d+)\]", cmd)
            or re.fullmatch(r"\.echo __KD_BRK_[0-9a-f]+__", cmd) for cmd in commands[1:]),
            "foreign commands in continued interval")
        self.adapter._write(f"wire-{uuid4().hex}-stop.json", dict(raw=raw, start=start_cursor,
                            cursor=fresh["LogPos"], break_since=break_id(fresh), epoch=self.epoch))
        self.cursor, self.probe, self.running = fresh["LogPos"], fresh, False
        return raw
