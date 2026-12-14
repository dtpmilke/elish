"""Capture and validate QCDX's node-zero CP ring at the r16 event-540 stop."""
import hashlib
import json
from pathlib import Path
import re
import struct

import pefile


HERE = Path(__file__).resolve().parent
R16 = HERE.parent / 'hfi1r16'
IMAGE = R16 / 'candidate/qcdxkm8250.signed.sys'
REFERENCE = HERE.parents[1] / 'dev/p1x/qcdxkm8250-s4a-p1x.unsigned.sys'
R16_HASH = 'dde785bc8eb26de4a57b6856cf3c8a87af8cfd9630a3d047ea0515c3f9878ee1'
REF_HASH = '9a261773186e662603fb1478be184de0dee5418571c00edf02a55b2f9a6020ce'
WINDOWS = [(0x1a910, 0x60), (0x1ab08, 0x24), (0x1cc00, 0x30),
           (0x2b409c, 0xd0), (0x2b5e9c, 0xa4), (0x2ac688, 0x68),
           (0x1fc60, 0xd8), (0x19068, 0x48)]


def verify_image():
    def load(path, expected):
        data = path.read_bytes()
        if hashlib.sha256(data).hexdigest() != expected:
            raise ValueError(f'Image fingerprint mismatch: {path}')
        return pefile.PE(data=data, fast_load=True)

    ref = load(REFERENCE, REF_HASH)
    image = load(IMAGE, R16_HASH)
    for start, length in WINDOWS:
        if ref.get_data(start, length) != image.get_data(start, length):
            raise ValueError(f'Queue field evidence changed at {start:#x}')


def capture_commands(out):
    """Return KD commands for an r16-compatible first stop, after adapter binding."""
    verify_image()
    root = Path(out).resolve().as_posix()
    if not re.fullmatch(r'[A-Za-z]:/[\w./-]+', root, flags=re.ASCII):
        raise ValueError('Capture path must be an ordinary absolute Windows path')

    def dump(name, addr, length):
        return f'.writemem "{root}/cp-{name}.bin" {addr} L?0x{length:x}'

    def guard(check, commands, error):
        return '.if (' + check + ') { ' + '; '.join(commands) + ' } .else { .echo R17_SKIP_' + error + ' }'

    # $t10..16 were established by the r16 OS/miniport binding path; do not
    # overwrite them. Independently check the OS adapter from this event.
    h, f = '@$t11', '@$t13'
    data = [
        dump('descriptor', h+'+0x12c8', 24),
        dump('memstore-descriptor', h+'+0x290', 16),
        dump('header-before', '@$t0', 16), dump('progress-before', f, 52),
        dump('ring', '@$t1', 65536),
        dump('progress-after', f, 52), dump('header-after', '@$t0', 16),
        '.echo R17_CP_CAPTURE_END',
    ]
    capture = guard(f'(dwo(@$t0)==0x4000) & (poi({h}+0x19e8)=={f}+0x18) & (dwo({h}+0x1b60)==0)',
                    data, 'LAYOUT')
    pointers = [
        f'r @$t0=poi({h}+0x12c8)', f'r @$t1=poi({h}+0x12d8)',
        guard(f'($vvalid(@$t0,0x10)!=0) & ($vvalid(@$t1,0x10000)!=0) & '
              f'($vvalid({f},0x34)!=0) & (poi({h}+0x12d0)!=0) & (poi({h}+0x290)!=0)',
              [capture], 'POINTERS'),
    ]
    binding = guard(f'(poi(@$t10+0x638)=={h}) & (poi({h}+0x298)=={f}) & '
                    '(poi(@$t14+0xfc0)==poi(@sp+8)) & (poi(@$t10+0x80)==dxgkrnl!DxgNotifyInterruptCB) & '
                    f'(dwo({h}+0x78)==0xdeadbeef) & ((dwo({h}+0x7c)&1)!=0)',
                    pointers, 'BINDING')
    return [guard(f'(@pc==dxgmms2+0x3c3f8) & (dwo(@sp)==0) & (dwo(@sp+4)==0) & '
                  f'($vvalid({h},0x1b64)!=0) & ($vvalid(@$t10,0x640)!=0) & '
                  '($vvalid(@$t14,0xfc8)!=0)', [binding], 'CONTEXT')]


def read_capture(out):
    root = Path(out)
    def read(name, size):
        data = (root / f'cp-{name}.bin').read_bytes()
        if len(data) != size:
            raise ValueError(f'Short CP capture: {name}')
        return data

    header_va, ring_gpu, ring_va = struct.unpack('<QQQ', read('descriptor', 24))
    memstore_gpu, memstore_va = struct.unpack('<QQ', read('memstore-descriptor', 16))
    if not all((header_va, ring_gpu, ring_va, memstore_gpu, memstore_va)):
        raise ValueError('Invalid CP address binding')
    result = dict(ring_gpu=ring_gpu, memstore_gpu=memstore_gpu, ring_cpu=ring_va,
                  header_cpu=header_va, memstore_cpu=memstore_va)
    for side in ('before', 'after'):
        capacity, cached, write, token = struct.unpack('<4I', read('header-'+side, 16))
        progress = (root/f'cp-progress-{side}.bin').read_bytes()
        if len(progress) not in (28, 52):
            raise ValueError(f'Invalid memstore sample: {side}')
        started, _, completed, _, preempt, _, shadow = struct.unpack_from('<7I', progress)
        if capacity != 0x4000 or max(cached, shadow) >= capacity or write > capacity:
            raise ValueError(f'CP ring index out of bounds: {side}')
        result[side] = dict(capacity=capacity, header_rptr=cached, software_wptr=write,
                            header_fence=token, started=started, completed=completed,
                            preempt=preempt, rptr_shadow=shadow)
        if len(progress) == 52:
            result[side]['memstore_28'] = struct.unpack_from('<I',progress,0x28)[0]
            result[side]['memstore_30'] = struct.unpack_from('<I',progress,0x30)[0]
    ring = read('ring', 65536)
    result['ring_sha256'] = hashlib.sha256(ring).hexdigest()
    result['samples_agree'] = result['before'] == result['after']
    return result


if __name__ == '__main__':
    import argparse
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('action', choices=['commands', 'decode'])
    ap.add_argument('folder', type=Path)
    args = ap.parse_args()
    if args.action == 'commands':
        print('\n'.join(capture_commands(args.folder)))
    else:
        print(json.dumps(read_capture(args.folder), indent=2))
