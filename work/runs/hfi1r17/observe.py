"""Acquire the CP snapshot inside the first r16-style TDR stop, then resume."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import time

from cp_queue import capture_commands, read_capture
from prepare import R16

sys.path.insert(0, str(R16))
from follow import KD, boot, first_files, state, watch


def observe(folder, kd, on_capture=None, hold_after_capture=False):
    prep = json.loads((kd/'prep-report.json').read_text(encoding='utf-8-sig'))
    identity = boot(state(kd))
    if (prep['Outcome'] != 'go_sent' or prep['BootId'] != identity[0] or
            prep['PresetSha1'].lower() != hashlib.sha1((folder/'preset.kd').read_bytes()).hexdigest()):
        raise RuntimeError('First stop does not belong to this run')
    until = time.monotonic() + 600
    while time.monotonic() < until:
        current = state(kd)
        if boot(current) != identity or current['State'] == 'target_fatal':
            raise RuntimeError('Boot changed or stopped before acquisition')
        if current['State'] == 'break' and (folder/'event540.bin').exists():
            break
        time.sleep(.2)
    else:
        raise TimeoutError('First TDR was not observed')
    first_files(folder)
    debugger = KD(kd, folder, False)
    if debugger.pin != identity:
        raise RuntimeError('Different boot')
    command, = capture_commands(folder)
    if command != (folder/'cp.kd').read_text().strip() or debugger.state()['State'] != 'break':
        raise RuntimeError('Capture command or stop changed')
    code, receipt = debugger.call('kd-send', ['-Command', command, '-NoNormalize', '-AllowDanger'],
                                  'cp-copy', 20)
    if (code or receipt['BootId'] != identity[0] or receipt['State'] != 'acknowledged' or
            receipt['TargetState'] != 'break' or 'R17_CP_CAPTURE_END' not in receipt['Output']):
        raise RuntimeError('CP snapshot incomplete: '+str(receipt)[-600:])
    summary = read_capture(folder)
    (folder/'cp-summary.json').write_text(json.dumps(summary, indent=2), encoding='utf-8')
    if on_capture:
        on_capture(folder, kd, identity, summary)
    if not hold_after_capture:
        watch(folder, kd, 120, 8)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--live', required=True, action='store_true')
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    observe(args.out.resolve(), Path('C:/kd'))
