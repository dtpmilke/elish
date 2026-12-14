"""Prepare r9 observation commands from session files. This tool only prints JSON."""
import argparse
import json
from pathlib import Path

from check_candidate import audit
from host_head import HeadPlan
from host_publication import HostPlan

HERE = Path(__file__).resolve().parent


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    for action in ("publication", "cleanup"):
        cmd = commands.add_parser(action)
        cmd.add_argument("runtime", type=Path)
        cmd.add_argument("owner", help="current r9 owner token")
        cmd.add_argument("bl", type=Path, help="acknowledged stopped-session bl reply")
    for action in ("head-commands", "head-result"):
        cmd = commands.add_parser(action)
        cmd.add_argument("anchor", type=Path)
        cmd.add_argument("h_blob", type=Path)
        if action == "head-result":
            cmd.add_argument("before", type=Path)
            cmd.add_argument("after", type=Path)
    args = parser.parse_args()
    audit()
    if args.action in ("publication", "cleanup"):
        pins, listing = read_json(args.runtime), read_json(args.bl)
        if (listing["BootId"] != pins["boot_id"] or listing["State"] != "acknowledged"
                or listing["TargetState"] != "break" or listing["ExitCode"] != 0 or
                listing["Ack"] != f"__KD_ACK_{listing['RequestId']}_END__"):
            parser.error("bl must be acknowledged for this boot at a confirmed break")
        plan = HostPlan(pins["module_base"], args.owner, HERE / "candidate/qcdxkm8250.unsigned.sys")
        action = plan.install if args.action == "publication" else plan.clear
        result = dict(command=action(listing["Output"]), session=pins["session"],
                      address=hex(plan.address), owner=plan.owner)
    else:
        anchor = read_json(args.anchor)
        plan = HeadPlan(anchor, args.h_blob.read_bytes())
        if args.action == "head-commands":
            result = dict(before=plan.command("before"), after=plan.command("after"))
        else:
            def sample(path, phase):
                reply = read_json(path)
                if (reply["BootId"] != anchor["boot_id"] or reply["State"] != "acknowledged"
                        or reply["TargetState"] != "break" or reply["ExitCode"] != 0 or
                        reply["Ack"] != f"__KD_ACK_{reply['RequestId']}_END__"):
                    parser.error("unconfirmed head reply")
                return plan.parse(reply["Output"], phase)
            result = plan.compare(sample(args.before, "before"), sample(args.after, "after"))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
