"""Verify HFI1r5 evidence offline. No debugger or live paths are opened."""
import argparse
import hashlib
import json
import re
import struct
from pathlib import Path

from logger import make_logger

DEFAULT_RUN = Path(__file__).resolve().parents[3] / "runs" / "hfi1r5"
L0_SHA256 = "85aacba37ad1a0e8d418b01dc10dad6216997c4637857810842b0a8362c22126"
TIMEOUT_RVA = 0x2BEC5C
TIMEOUT_ID = 0x497


def require(test, message):
    if not test:
        raise ValueError(message)


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def output_lines(raw):
    return [re.sub(r"^(?:[0-9a-f]+: kd>\s*)+", "", line).strip()
            for line in raw.decode("utf-8").splitlines()]


def replay(run):
    control = run / "control"
    owner = read_json(run / "ownership.json")
    runtime = read_json(run / "runtime.json")
    outcome = read_json(run / "control-result.json")
    identity = owner["identity"]
    base = runtime["module_base"]
    require(base == identity["module_base"], "module base mismatch")
    log = (run / "kd-before-return.log").read_bytes()
    entry = read_json(run / "entry-go.json")
    log_gen, begin, log_file = entry["LogPos"].split(":")
    begin = int(begin)

    def position(cursor):
        generation, pos, creation = cursor.split(":")
        require(generation == log_gen and creation == log_file, "KD log identity changed")
        pos = int(pos)
        require(begin <= pos <= len(log), "cursor outside r5 log interval")
        return pos

    def receipt_lines(sender):
        require(sender["Consumed"] is True and sender["State"] == "acknowledged"
                and sender["TargetState"] == "break" and sender["BootId"] == runtime["boot_id"]
                and sender["ExitCode"] == 0 and not sender["Errors"], "incomplete receipt")
        start, end = map(position, (sender["LogPos"], sender["LogPosEnd"]))
        lines = output_lines(log[start:end])
        require(sender["Ack"] == f"__KD_ACK_{sender['RequestId']}_END__"
                and lines.count(sender["Ack"]) == 1, "missing raw standalone ACK")
        return start, end, lines

    operations = []
    for path in control.glob("*-confirmed.json"):
        envelope = read_json(path)
        if "bridge" not in envelope:
            continue
        bridge = envelope["bridge"]
        start, end, lines = receipt_lines(envelope["sender"])
        responses = [json.loads(line.removeprefix("HFI_BRIDGE_JSON:"))
                     for line in lines if line.startswith("HFI_BRIDGE_JSON:")]
        require(responses == [bridge] and bridge["ok"] and bridge["hr"] == 0
                and path.name == bridge["request_nonce"] + "-confirmed.json", "bridge mismatches raw interval")
        facts = bridge["facts"]
        require(facts["module_base"] == base and facts["module_epoch_verified"] is True
                and facts["module_incarnation"] == identity["module_incarnation"], "bridge module changed")
        operations.append((start, end, bridge, envelope))
    operations.sort(key=lambda op: op[0])
    require([x[2]["operation"] for x in operations] ==
            ["inspect", "inspect", "install", "inspect", "inspect", "clear"], "unexpected r5 operations")
    _, install_end, install, _ = operations[2]
    clear_start, clear_end, clear, envelope = operations[-1]
    bp = owner["breakpoint"]
    require(bp["id"] == 17 and bp["address"] == base + TIMEOUT_RVA and bp["one_shot"]
            and bp["access"] == "execute" and bp["owner"] == owner["owner"], "wrong owned breakpoint")
    require(install["before"]["pc"] == base + 0x1335F0 and not install["before"]["breakpoints"]
            and install["mutation"] == "installed", "missing clean entry install")
    for _, _, bridge, _ in operations[2:]:
        snapshot = bridge["after"] if bridge is not clear else bridge["before"]
        require(bridge["owner"] == owner["owner"] and snapshot["breakpoints"] == [bp]
                and bridge["facts"]["hit_confirmed"] is False, "owned ID17 lost or hit")
    require(clear["mutation"] == "cleared" and not clear["after"]["breakpoints"] and
            envelope["post_context"]["identity"] == identity and owner["state"] == "cleared",
            "clear not confirmed")
    require(read_json(control / (clear["request_nonce"] + "-sender.json")) == envelope["sender"]
            and outcome["status"] == "TIMEOUT_CLEANED" and outcome["cleanup_status"] == "CLEARED"
            and outcome["deadline_met"] is True, "clear disposition mismatch")

    plan = make_logger(base, owner["owner"])
    require(plan.address == base + 0x10920 and plan.return_address == bp["address"],
            "r6 logger is not at the archived timeout call's target")
    expected_body = (f".if (@w0 == 0x497) {{ .if (@lr == 0x{bp['address']:x}) "
                     f"{{ .echo {plan.marker}; r pc; r lr; r w0 }} .else {{ gc }} }} .else {{ gc }}")
    require(plan.install("") == f'bp18 0x{plan.address:x} "{expected_body}"', "changed r6 filter")

    go = read_json(run / "hfi-go.json")
    go_start = position(go["LogPos"])
    require(install_end <= go_start < clear_start and go["TargetState"] == "running", "invalid resume")
    l0_sender, = read_json(run / "l0-receipt.json")
    l0_start, l0_end, lines = receipt_lines(l0_sender)
    require(clear_end <= l0_start and "Writing 2800 bytes....." in lines, "invalid L0 dump receipt")
    window = output_lines(log[install_end:l0_end])
    commands = [line for line in window if line == ">>> g"]
    require(len(commands) == 1 and window.count(">>> [break-in requested]") == 1
            and "Break instruction exception - code 80000003 (first chance)" in window, "unexpected run/break sequence")
    require(f"[HFI-TIMEOUT-STOP:{owner['owner']}]" not in window, "real timeout-stop output present")

    require(not any(re.fullmatch(r"\[HFI-LOGGER-STOP:[0-9a-f]{32}\]", line) for line in window),
            "unexpected standalone logger marker in r5")
    require(not any(line.startswith(">>> bp18 ") for line in window), "unexpected r5 logger install")

    blob = (run / "hfi1r5-l0.bin").read_bytes()
    require(len(blob) == 0x2800 and hashlib.sha256(blob).hexdigest() == L0_SHA256, "r5 L0 changed")
    rows = []
    for slot, (ticks, sequence, lr, *args, event) in enumerate(struct.iter_unpack("<Q8I", blob)):
        if ticks or sequence or lr:
            rows.append(dict(slot=slot, sequence=sequence, timestamp=ticks,
                             rva=(lr-base) & 0xffffffff, id=event, args=args))
    decoded = read_json(run / "l0-analysis.json")
    require(rows == decoded["records"] and decoded["sha256"] == L0_SHA256, "archive decoding mismatch")
    matches = [row for row in rows if row["rva"] == TIMEOUT_RVA and row["id"] == TIMEOUT_ID]
    require(len(rows) == 32 and matches == decoded["matched"] and len(matches) == 1
            and matches[0]["slot"] == 28 and matches[0]["sequence"] == 608, "r5 timeout record mismatch")
    return dict(archive=dict(records=len(rows), timeout_record=matches[0], cleanup=outcome["cleanup_status"],
                             id17_hit=False, logger_stop_observed=False, l0_sha256=L0_SHA256),
                modeled_logger_filter=dict(candidates_from_l0=len(matches), command=plan.install(""), hardware_verified=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, default=DEFAULT_RUN)
    print(json.dumps(replay(parser.parse_args().run), indent=2))
