"""Run the complete offline r9 check. All debugger execution uses a local dump."""
import json
from pathlib import Path
import subprocess
import sys
import unittest

from check_candidate import audit
from correlate import replay_r8, synthetic_checks
from host_publication import HostPlan

HERE = Path(__file__).resolve().parent


def main():
    review = audit()
    r8 = HERE.parent / "hfi1r8"
    archived = json.loads(subprocess.check_output([sys.executable, r8 / "analyze_queue.py"], text=True))
    replay = replay_r8(r8)
    runtime = json.loads((r8 / "runtime.json").read_text())
    plan = HostPlan(runtime["module_base"], "f1" * 16, HERE / "candidate/qcdxkm8250.unsigned.sys")
    inventory = (r8 / "final-bl.json").read_text(encoding="utf-8-sig")
    listing = json.loads(inventory)["Output"]
    plan.install(listing)
    host_dump = json.loads(subprocess.check_output([sys.executable, HERE / "host_probe_dump.py"], text=True))
    suites = unittest.TestSuite()
    for pattern in ("test_*.py", "host_test.py"):
        suites.addTests(unittest.defaultTestLoader.discover(str(HERE), pattern=pattern))
    tests = unittest.TextTestRunner(verbosity=1).run(suites)
    if not tests.wasSuccessful():
        raise SystemExit(1)
    report = dict(image=review, tests=tests.testsRun,
                          archived_r8=dict(verified_blobs=archived["verified_blobs"],
                                           queue=archived["queues"][0], target_header=archived["header"],
                                           retained_rx=archived["rx_records"],
                                           matched_headers=archived["target_header_occurrences_in_log"],
                                           correlation=replay["result"]["association"]),
                          synthetic_host_dump=host_dump, synthetic_correlation=synthetic_checks())
    output = json.dumps(report, indent=2)
    (HERE / "local-verification.json").write_text(output + "\n", encoding="utf-8")
    print(output)


if __name__ == "__main__":
    main()
