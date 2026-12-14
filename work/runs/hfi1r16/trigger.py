"""Generate an offline KD preset for the first DxgKrnl 540 on engine zero."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import struct

import pefile

HERE = Path(__file__).resolve().parent
SYSTEM_IMAGE = HERE.parents[1] / 'tasks/nokd-20261115/dxgmms2-unmap/dxgmms2-arm64-26100.4202.carved.sys'
IMAGE_SHA = '0ef2a8f6f01072c2100265d36055e623efde0ed029858017f724f3ef47169890'
TEMPLATE = 'dxgmms2!McTemplateK0pqqxxqq_EtwWriteTransfer'
CALL_RVA = 0x3c3f8
DESCRIPTOR = 0x57fd8
CV = 0x5b754
RSDS = bytes.fromhex('525344536f5ab527e469b9ba2734c30dc2ec8dc401000000')
DXG_CV = 0xb6b40
DXG_RSDS = bytes.fromhex('52534453a94238d0032bc74df163b41e3aa98e9c01000000')


def verify_emitter():
    data = SYSTEM_IMAGE.read_bytes()
    if hashlib.sha256(data).hexdigest() != IMAGE_SHA:
        raise ValueError('Unrecognized dxgmms2 build')
    pe = pefile.PE(data=data, fast_load=True)
    if (pe.FILE_HEADER.Machine != 0xaa64 or pe.get_data(CV, len(RSDS)) != RSDS
            or pe.get_data(DESCRIPTOR, 16) != bytes.fromhex('1c020000000056010100000000000000')
            or pe.get_data(CALL_RVA, 4) != bytes.fromhex('1a23ff97')):
        raise ValueError('Incorrect event emitter or CodeView identity')
    # Validate the full EtwWriteTransfer payload layout, including its implicit metadata entry.
    stores = {0x3c398:'e4170029', 0x3c3a0:'e39b00a9', 0x3c3a8:'e70f00f9'}
    for rva, word in stores.items():
        if pe.get_data(rva, 4).hex() != word:
            raise ValueError(f'Unexpected payload store at {rva:#x}')
    return {'module':'dxgmms2', 'image_sha256':IMAGE_SHA, 'codeview_guid':'27b55a6f-69e4-bab9-2734-c30dc2ec8dc4',
            'age':1, 'rva':CALL_RVA, 'symbol':TEMPLATE+'+0x78', 'event_id':540}


def kd_path(path):
    value = str(path.resolve()).replace('\\','/')
    if not re.fullmatch(r'[a-zA-Z]:/[a-zA-Z0-9_./-]+',value):
        raise ValueError('Use a plain local KD path without spaces')
    return value


def boundary(data):
    if len(data) != 32:
        raise ValueError('Incomplete event payload')
    node, engine, adapter, completed, submitted = struct.unpack('<IIQQQ',data)
    if engine != 0 or not adapter:
        raise ValueError('Incorrect engine or adapter')
    return dict(node=node, engine=engine, adapter=adapter, completed=completed, submitted=submitted)


def generate(out, capture_commands):
    binding = verify_emitter()
    if not capture_commands:
        raise ValueError('Missing QCDX evidence commands')
    kd_path(out)
    out.mkdir(exist_ok=False, parents=True)
    action = out/'on-event.kd'
    # WinDbg reads the event's already-marshalled stack, before EtwWriteTransfer executes.
    # Never treat a foreign build or unreadable packet as an event and resume silently.
    checks = [f'(@pc == dxgmms2+0x{CALL_RVA:x})', f'(@x1 == dxgmms2+0x{DESCRIPTOR:x})',
              '(wo(@x1) == 0x21c)', '(@w3 == 8)', '(@x4 == @sp+0x20)']
    for n, (word,) in enumerate(struct.iter_unpack('<I', RSDS)):
        checks.append(f'(dwo(dxgmms2+0x{CV+4*n:x}) == 0x{word:x})')
    for n, (word,) in enumerate(struct.iter_unpack('<I', DXG_RSDS)):
        checks.append(f'(dwo(dxgkrnl+0x{DXG_CV+4*n:x}) == 0x{word:x})')
    on_hit = ['.echo R16_FIRST_ENGINE0', *capture_commands,
              f'.writemem "{kd_path(out/"event540.bin")}" @sp L0x20',
              '.echo R16_CAPTURE_END', 'bc 23']
    action.write_text('.if (' + ' & '.join(checks) + ') { .if (dwo(@sp+4) == 0) { '
                      + '; '.join(on_hit) + ' } .else { gc } } .else { .echo R16_BINDING_MISMATCH }\n',
                      encoding='ascii')
    (out/'preset.kd').write_text('sxd ld\nsxd ud\n'
                                 + f'bu23 {TEMPLATE}+0x78 "$$><{kd_path(action)}"\n', encoding='ascii')
    (out/'os-binding.json').write_text(json.dumps(binding,indent=2)+'\n', encoding='utf-8')
    from capture import RING, RING_SIZE
    manifest = json.loads((HERE/'candidate/manifest.json').read_bytes())
    post = manifest['post_preempt_rva']
    post_script = out/'on-post.kd'
    # The stub reaches this instruction only after publishing the returned row
    # for a node-0 DMA_PREEMPTED call. Check the adapter again on this stop.
    post_script.write_text(
        f'.if ((@pc == qcdxkm8250+0x{post:x}) & (@x20 == @$t10) & (@x19 == @$t16) & (dwo(@sp+0x30) == 2) & (dwo(@sp+0x40) == 0)) {{ '
        + f'.writemem "{kd_path(out/"ring-post.bin")}" qcdxkm8250+0x{RING:x} L?0x{RING_SIZE:x}; '
        + '.echo R16_POST_CAPTURE_END; bc 24 } .else { gc }\n',encoding='ascii')
    (out/'arm-post.kd').write_text(
        f'bp24 qcdxkm8250+0x{post:x} "$$><{kd_path(post_script)}"\n',encoding='ascii')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    from capture import stop_commands
    generate(args.out, stop_commands(args.out.resolve()/'ring.bin'))
