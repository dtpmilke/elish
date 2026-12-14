"""Correlate natural collector output in a single-boot KD log with the archived first TDR."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import struct
import sys

from position import load_capture, locate, read_capture

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'hfi1r16'))
from capture import decode

FIELDS = 'A H D ROOT START DONE RB WPTR RPTR CAP CTL IB1 REM1 IB2 REM2'.split()
HEX = r'(?:0x)?[0-9a-fA-F]{1,16}(?:`[0-9a-fA-F]{8})?'


def marker(line, name, fields):
    pattern = name + ''.join(r'\s+' + key + '=(' + HEX + ')' for key in fields)
    match = re.fullmatch(pattern, line)
    if match:
        return {k: int(v.replace('`', ''), 16) for k, v in zip(fields, match.groups())}
    if line == name or line.startswith(name+' '):
        raise ValueError('Malformed KD marker: '+line)
    return None


def assess(folder, log):
    cap = load_capture(folder)
    identity = cap['identity']
    ring = decode((folder/'ring.bin').read_bytes())
    cp = read_capture(folder)
    prep = json.loads((folder/'prep.json').read_bytes())
    preset = (folder/'preset.kd').read_bytes()
    if (prep['Outcome'] != 'go_sent' or prep['ExitCode']!=0 or
            hashlib.sha1(preset).hexdigest().lower()!=prep['PresetSha1'].lower()):
        raise ValueError('Preset fingerprint or startup outcome did not verify')
    if prep['BootId'] != identity['boot_id']:
        raise ValueError('Preset and physical archive refer to different boots')
    accepted = {row['Command'] for row in prep['Lines'] if row['Result']=='accepted' and row['ExitCode']==0}
    preset_lines = set(preset.decode('ascii').splitlines()) & accepted
    configured = {}
    for addr, name, filename in [(0x18330,'R19_COLLECT','on-18330.kd'),
                                 (0x18524,'R19_COLLECT_FLAG','on-18524.kd'),
                                 (0x185d0,'R19_COLLECT_IRQL','on-185d0.kd'),
                                 (0x299fd0,'R19_RESET','on-299fd0.kd'),
                                 (0x190a4,'R19_CP_HIT','on-cp-regs.kd')]:
        handler = folder/filename
        configured[name] = (any(f' qcdxkm8250+0x{addr:x} ' in l and l.endswith('/'+filename+'"')
                                for l in preset_lines) and handler.is_file()
                            and name in handler.read_text(encoding='ascii'))
    port, = struct.unpack('<Q', (folder/'ring-port.bin').read_bytes())
    if port != identity['adapter']:
        raise ValueError('OS adapter differs from the first TDR')
    lines = [re.sub(r'^\s*(?:[0-9a-fA-F]+: kd>\s*)?', '', raw).strip() for raw in log.splitlines()]
    (tdr,) = [i for i, line in enumerate(lines) if line=='R16_FIRST_ENGINE0']
    stat = re.match(r'^R16STAT A=(\S+) H=(\S+) D=\S+ E=\S+ OS_TDR_ADAPTER=(\S+) ', lines[tdr+1])
    if (not stat or [int(x.replace('`',''),16) for x in stat.groups()]
            != [ring['adapter'], ring['engine'], port]):
        raise ValueError('First-TDR status line and physical capture have different owners')
    resets = []
    samples = []
    diag = {'before_first_tdr':Counter(), 'after_first_tdr':Counter()}
    for i, line in enumerate(lines):
        if not line.startswith('R19_'):
            continue
        counts = diag['before_first_tdr' if i < tdr else 'after_first_tdr']
        for name, key in [('R19_COLLECT','H'),('R19_COLLECT_FLAG','FLAG'),('R19_COLLECT_IRQL','IRQL')]:
            value = marker(line, name, [key])
            if value:
                counts[f'{name} {key}=0x{value[key]:x}'] += 1
        if line=='R19_CP_HIT' or re.fullmatch(r'R19_SKIP_[A-Z0-9_]+',line):
            counts[line] += 1
        reset = marker(line, 'R19_RESET', ['A','NODE'])
        if reset and (reset['A'], reset['NODE']) == (ring['adapter'], 0):
            resets.append(i)
        sample = marker(line, 'R19_CP_REGS', FIELDS)
        if sample:
            samples.append((i,sample))
    results = []
    for i, s in samples:
        if i < tdr:
            period = 'before_first_tdr'
        elif any(tdr < r <= i for r in resets):
            period = 'after_observed_reset'
        else:
            period = 'after_first_tdr_without_intervening_observed_reset'
        bad = []
        if not all(configured.values()):
            bad.append('r19_observers_not_verified')
        for key, expected in [('A',ring['adapter']),('H',ring['engine']),('ROOT',identity['root']),
                              ('START',identity['fence']),('DONE',identity['fence']-1),
                              ('RB',cp['ring_gpu']),('CAP',cp['before']['capacity'])]:
            if s[key] != expected:
                bad.append(key)
        if not s['D']:
            bad.append('D')
        if ((2 << (s['CTL'] & 0x3f)) != s['CAP'] or
                max(s['RPTR'],s['WPTR']) >= s['CAP']):
            bad.append('ring_geometry')
        if any(s[k] >= 1<<32 for k in ('START','DONE','WPTR','RPTR','CAP','CTL','REM1','REM2')):
            bad.append('field_width')
        if i < tdr and any(i < r <= tdr for r in resets):
            bad.append('intervening_reset_before_tdr')
        out = dict(line=i+1, timing=period, fields=s, mismatches=bad)
        if not bad and period != 'after_observed_reset':
            out['position'] = locate(cap, **{k.lower():s[k] for k in ('IB1','REM1','IB2','REM2')})
        results.append(out)
    return dict(identity=identity, first_tdr_line=tdr+1, configured_observers=configured,
                observed_diagnostics=diag, observed_reset_lines=[r+1 for r in resets],
                samples=results, correlated_samples=sum('position' in r for r in results),
                timing_limit='KD marker order only. The CPU stop and register reads are distinct; '
                             'absence of a ResetEngine marker does not exclude other reset paths.')


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    args = parser.parse_args()
    print(json.dumps(assess(args.folder,(args.folder/'run-kd.log').read_text(errors='replace')),indent=2))
