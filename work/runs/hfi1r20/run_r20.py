"""Supervise a separately authorized r20 run after the normal KD boot setup."""
import argparse
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent


def verify_os_probes(listing, folder):
    for number, name in ((25, 'on-177.kd'), (28, 'on-sched-notify.kd')):
        action = re.escape('$$><' + (folder / name).as_posix())
        prefix = rf'^[ \t]*(?:(?:[0-9a-f]+:[ \t]*)?kd>[ \t]*)?{number}[ \t]+'
        rows = re.findall(prefix + r'[^\r\n]*', listing, re.M | re.I)
        if len(rows) != 1 or not re.fullmatch(prefix + rf'e\s+.+\s+"{action}"\s*', rows[0], re.I):
            raise RuntimeError(f'OS breakpoint {number} was not confirmed at event 540')


def observe(folder, kd):
    sys.path.insert(0, str(HERE.parent / 'hfi1r19'))
    from run_r19 import archive_window, capture, run

    if not (folder / 'on-sched-notify.kd').is_file() or (folder / 'run-kd.log').exists():
        raise RuntimeError('A fresh r20 preset directory is required')
    observer = run.r17_observer

    def capture_and_verify(folder, kd, identity, summary):
        debugger = observer.KD(kd, folder, False)
        if debugger.pin != identity or debugger.state()['State'] != 'break':
            raise RuntimeError('First 540 stop changed before checking OS breakpoints')
        verify_os_probes(debugger.read('bl', 'r20-os-breakpoints', 30), folder)
        capture(folder, kd, identity, summary)

    identity = observer.boot(observer.state(kd))
    report = (kd / 'prep-report.json').read_bytes()
    if json.loads(report.decode('utf-8-sig'))['BootId'] != identity[0]:
        raise RuntimeError('Preset belongs to another boot')
    (folder / 'prep.json').write_bytes(report)
    observer.observe(folder, kd, capture_and_verify)
    archive_window(folder, kd, identity)
    if not (folder / 'ring-post.bin').is_file():
        raise RuntimeError('Fallback capture only. Verify remaining preset IDs at a confirmed stop.')


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--live', action='store_true', required=True)
    cli.add_argument('--out', type=Path, required=True)
    cli.add_argument('--kd-dir', type=Path, default=Path('C:/kd'))
    args = cli.parse_args()
    observe(args.out.resolve(), args.kd_dir.resolve())
