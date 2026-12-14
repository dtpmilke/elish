"""Local validation by default; every debugger action requires --execute."""
import argparse
from dataclasses import asdict
import json
from pathlib import Path
import sys
from uuid import uuid4

from host_adapter import Pins, RealKdAdapter, RealBreakpointLifecycle, REAL_MODE, model, strict_json


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("validate", "bootstrap", "inspect", "install", "cleanup", "control"), nargs="?", default="validate")
    parser.add_argument("--manifest", type=Path, required=True, help="JSON with every Pins field; no endpoint defaults")
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--journal-dir", type=Path, help="new exclusive directory for this invocation")
    parser.add_argument("--ownership-record", type=Path, help="persistent lifecycle intent; install must create it exclusively")
    args = parser.parse_args(argv)
    try:
        pins = Pins(**strict_json(args.manifest.read_text(encoding="utf-8")))
        pins.validate()
        if args.action == "validate":
            # Checks local artifact pins and PE bytes, never probes runtime.
            validator = RealKdAdapter.__new__(RealKdAdapter)
            validator.pins = pins
            validator._validate_files()
            print(json.dumps({"mode": REAL_MODE, "status": "LOCAL_MANIFEST_VALIDATED", "runtime_verified": False,
                              "hardware_verified": False, "image_size": validator.image_size}))
            return 0
        if not args.execute:
            parser.error("debugger action requires explicit --execute")
        if args.journal_dir is None or not args.journal_dir.is_absolute():
            parser.error("debugger action requires absolute --journal-dir (new exclusive directory)")
        adapter = RealKdAdapter(pins, args.journal_dir, execute=True)
        if args.action == "bootstrap":
            result = {"status": "EXTENSION_LOADED", "context": asdict(adapter.bootstrap())}
        elif args.action == "inspect":
            context = adapter.context()
            owner = uuid4().hex
            bp = model.Breakpoint(17, "hardware", "execute", 4, pins.module_base + model.TIMEOUT_RVA,
                                  True, owner, 1, 0xaa64, 0x14, 4, f".echo [HFI-TIMEOUT-STOP:{owner}]; r pc")
            request = model.Request(uuid4().hex, "inspect", owner, context, bp, adapter.clock_source, 7.0)
            result = {"status": "INSPECTED", "receipt": asdict(adapter.exchange(request))}
        else:
            if args.ownership_record is None or not args.ownership_record.is_absolute():
                parser.error("lifecycle action requires absolute --ownership-record")
            started = (adapter.clock_source, adapter.now())
            if args.action in ("install", "control"):
                shared_deadline = started[1]+90.0
                adapter.configure_deadline(shared_deadline, shared_deadline-30.0)
            if args.action == "cleanup":
                record = strict_json(args.ownership_record.read_text(encoding="utf-8"))
                adapter.resume_deadline(record["deadline"], record["clock_source"])
                adapter.begin_cleanup()
            controller = RealBreakpointLifecycle(store=model.FileStore(args.ownership_record), transport=adapter,
                         clock=model.EpochClock(lambda: adapter.clock_source, adapter.now), identity=adapter.identity,
                         context=adapter.context, evidence=model.ENGINE_SIZE4_EVIDENCE, deadline_seconds=90.0)
            if args.action == "cleanup":
                try:
                    result = asdict(controller.cleanup())
                finally:
                    adapter.end_cleanup()
            elif args.action == "install":
                result = asdict(controller.install())
            else:
                from deadline import run_control
                result = asdict(run_control(controller, adapter, started=started))
        print(json.dumps({"mode": REAL_MODE, **result}, indent=2))
        return 2 if result.get("status") == "HOLD" else 0
    except Exception as exc:
        print(json.dumps({"mode": REAL_MODE, "status": "HOLD", "reason": str(exc)}))
        return 2


if __name__ == "__main__":
    sys.exit(main())
