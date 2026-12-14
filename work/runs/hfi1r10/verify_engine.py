"""Check the generated r10 commands with local CDB. No attach or continue."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import struct
import subprocess
import tempfile

from plan import DIGEST, HERE, ROOT, make_points

DUMP = ROOT / 'work/tasks/gmu-fwt1-20261117/hfi1-capture/engine-validation/invented-arm64.dmp'
CDB = Path('C:/Program Files/WindowsApps/Microsoft.WinDbg_1.2610.1001.0_x64__8wekyb3d8bbwe/amd64/cdb.exe')
BASE = 0xfffff8016a000000
MEMORY = 0xffff800000010000
OWNER = '1' * 32


def context_copy(out, *, arm):
    """Keep the archived minidump, stack and memory layout. Supply fixture CPU registers."""
    data = bytearray(DUMP.read_bytes())
    count, offset = struct.unpack_from('<II', data, 8)
    streams = dict((kind, (size, rva)) for kind, size, rva in
                   (struct.unpack_from('<III', data, offset + 12*i) for i in range(count)))
    # First MINIDUMP_THREAD.ThreadContext and MINIDUMP_EXCEPTION_STREAM.ThreadContext.
    contexts = {struct.unpack_from('<I', data, streams[3][1] + 4 + 44)[0],
                struct.unpack_from('<I', data, streams[6][1] + streams[6][0] - 4)[0]}
    if len(contexts) != 1 or data[:4] != b'MDMP':
        raise ValueError('unexpected archived fixture layout')
    struct.pack_into('<Q', data, streams[3][1] + 4 + 16, MEMORY)
    ctx, = contexts
    for reg, value in {0: 0x8000, 1: 1, 8: MEMORY, 10: MEMORY, 11: 3, 13: 1,
                       19: 1, 20: 1 if arm else MEMORY, 21: MEMORY, 25: 0x10101}.items():
        struct.pack_into('<Q', data, ctx + 8 + 8*reg, value)
    out.write_bytes(data)


def debug(exe, folder, label, commands, target):
    path = folder / (label+'.cdb')
    path.write_text('\n'.join(commands) + '\n', encoding='ascii')
    env = dict(os.environ, _NT_SYMBOL_PATH=str(folder), _NT_ALT_SYMBOL_PATH='',
               _NT_EXECUTABLE_IMAGE_PATH=str(folder))
    done = subprocess.run([str(exe), '-noshell', '-y', str(folder), '-cf', str(path), *target],
                          cwd=folder, env=env, capture_output=True, timeout=40)
    if done.returncode:
        raise RuntimeError(f'CDB exited {done.returncode}: {done.stderr.decode(errors="replace")}')
    return done.stdout.decode(errors='replace')


def run(exe, destination):
    gate, probes = make_points(BASE, OWNER)
    points = [gate, *probes]
    with tempfile.TemporaryDirectory(prefix='engine-', dir=HERE) as staging:
        folder = Path(staging)
        install = [p.install() for p in points]
        # A minidump does not support bp/bl. Verify registration and exact quoting
        # in the same engine on a disposable, never-resumed local child.
        commands = [*install, '.echo R10_INVENTORY', 'bl', '.echo R10_CLEAN',
                    'bc *', 'bl', '.echo R10_END', 'q']
        raw = debug(exe, folder, 'inventory', commands, [os.environ['ComSpec'], '/d', '/c', 'exit'])
        listing = '\n'.join(line for line in raw.splitlines() if re.match(r'^\s*\d+ [ed] ', line))
        if not all(p.matches(listing) for p in points):
            raise ValueError('CDB bl differs from the production point list')
        tail = raw.split('\nR10_CLEAN\r\n')[-1] if '\nR10_CLEAN\r\n' in raw else raw.split('\nR10_CLEAN\n')[-1]
        if re.search(r'^\s*\d+ [ed] ', tail, re.M) or 'R10_END' not in tail:
            raise ValueError('local child breakpoint cleanup not verified')

        # Record the dump limitation directly, instead of silently replacing its inventory.
        limitation = debug(exe, folder, 'dump-limits',
                           [gate.install(), 'bl', '? @$prcb', 'q'], ['-z', str(DUMP)])
        if limitation.count('Operation not supported by current debuggee') != 2:
            raise ValueError('unexpected CDB dump breakpoint capability')
        observations = {}
        for label in ('common', 'arm'):
            dump = folder / (label+'.dmp')
            context_copy(dump, arm=label=='arm')
            lines = ['.ecxr', '? @$thread', 'r @$t0=0x1234']
            expected = []
            for p in probes:
                if not p.body.endswith('; gc'):
                    raise ValueError('unexpected breakpoint continuation')
                body = p.body.removesuffix('; gc').replace('@$prcb', '@$t0')
                name = re.search(r'R10-([A-Z_]+) ', body)[1]
                if (name.startswith('ARM_')) != (label == 'arm'):
                    continue
                lines.append(body)
                expected.extend(re.findall(r'\.printf "R10-([A-Z_]+) ', body))
            raw = debug(exe, folder, label, [*lines, 'q'], ['-z', str(dump)])
            actual = [line for line in raw.splitlines() if line.startswith('R10-')]
            observed = [line.split(' ')[0][4:] for line in actual]
            if observed != expected or any('cpu=0000000000001234' not in line for line in actual):
                raise ValueError(f'{label} expected {expected} got {actual}\n{raw[-5500:]}')
            observations[label] = actual
    result = dict(image_sha256=DIGEST, verified_bl_count=len(points), dump_body_rows=observations, listing=listing.splitlines(),
                  dump=str(DUMP), dump_sha256=hashlib.sha256(DUMP.read_bytes()).hexdigest(),
                  engine=str(exe), verified_cleanup=True,
                  limitations=['CDB -z rejects software breakpoint management.',
                               'An initial-stop local x64 child tests the exact install commands and bl.',
                               'The two ARM64 user-dump copies contain fixture register values.',
                               'The kernel PRCB is substituted by debugger pseudo register $t0.',
                               'No process or dump is continued. No device or boot is accessed.'])
    destination.write_text(json.dumps(result, indent=2)+'\n', encoding='utf-8')
    print(f'bl={len(points)} ARM64 printf rows={sum(map(len, observations.values()))} cleanup=empty')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--cdb', type=Path, default=CDB)
    parser.add_argument('--output', type=Path, default=HERE/'engine-verification.json')
    args = parser.parse_args()
    run(args.cdb, args.output)


