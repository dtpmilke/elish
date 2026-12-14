"""Acquire the top and every explicit depth-one IB inside the same engine-0 stop."""
import argparse
import json
from pathlib import Path
import re
import sys
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'hfi1r18'))
from child_markers import collect, run
from position import load_capture


def capture(folder, kd, identity, summary):
    if (folder/'ib').exists() or (folder/'children').exists():
        raise ValueError('Use a fresh run folder')
    run.capture(folder, kd, identity, summary)
    collect(folder, source=folder/'ib')
    bound = load_capture(folder)
    if bound['identity']['boot_id'] != identity[0] or bound['missing_children']:
        raise ValueError('Incomplete capture or changed boot')


def archive_window(folder, kd, identity, timeout=120):
    _, ring, _ = run.first_files(folder)
    deadline = time.monotonic() + timeout
    while True:
        state = run.r17_observer.state(kd)
        if run.r17_observer.boot(state) != identity:
            raise ValueError('Boot changed before log archive')
        log = (kd/'out.log').read_text(errors='replace')
        starts = list(re.finditer(r'(?m)^\s*(?:[\da-fA-F]+: kd>\s*|kd>\s*)?R19_WINDOW_START\s*$',log))
        if not starts:
            raise ValueError('Missing boot window in KD log')
        window = log[starts[-1].end():]
        parts = re.split(r'(?m)^\s*(?:[\da-fA-F]+: kd>\s*)?R16_FIRST_ENGINE0\s*$',window)
        if len(parts)!=2:
            raise ValueError('Cannot isolate first TDR')
        resets = re.findall(r'(?m)^\s*(?:[\da-fA-F]+: kd>\s*)?R19_RESET A=([\da-fA-F`]+) NODE=0\s*$',parts[1])
        if run.r17_observer.boot(run.r17_observer.state(kd)) != identity:
            raise ValueError('Boot changed while reading KD log')
        if (any(int(a.replace('`',''),16)==ring['adapter'] for a in resets)
                or state['State']=='target_fatal' or time.monotonic()>=deadline):
            (folder/'run-kd.log').write_text(window,encoding='utf-8')
            return
        time.sleep(1)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--live', action='store_true', required=True)
    args = parser.parse_args()
    folder = args.out.resolve()
    kd = Path('C:/kd')
    identity = run.r17_observer.boot(run.r17_observer.state(kd))
    report = (kd/'prep-report.json').read_bytes()
    if json.loads(report)['BootId']!=identity[0]:
        raise ValueError('Preset belongs to another boot')
    (folder/'prep.json').write_bytes(report)
    run.r17_observer.observe(folder, kd, capture)
    archive_window(folder, kd, identity)
