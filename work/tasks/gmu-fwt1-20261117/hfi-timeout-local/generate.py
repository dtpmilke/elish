"""Generate an inert, review-only HFI timeout RAM command proposal.

No debugger, transport, subprocess, target API, or live harness is imported.
All integer sizes/offsets in generated debugger expressions are explicitly hex.
"""
from pathlib import Path
import argparse
import hashlib
import json
import re
import struct

SHA256 = '9a261773186e662603fb1478be184de0dee5418571c00edf02a55b2f9a6020ce'
MAX_COMMAND = 3900
ACK_RESERVE = 128
REPO = Path(__file__).resolve().parents[4]
DEFAULT_PE = REPO / 'work/dev/p1x/qcdxkm8250-s4a-p1x.unsigned.sys'


def verify_pe(path):
    data = Path(path).read_bytes()
    if hashlib.sha256(data).hexdigest() != SHA256:
        raise ValueError('exact unsigned p1x SHA256 mismatch')
    pe = struct.unpack_from('<I', data, 0x3c)[0]
    if data[:2] != b'MZ' or data[pe:pe+4] != b'PE\0\0':
        raise ValueError('invalid PE')
    machine, count = struct.unpack_from('<HH', data, pe+4)
    optional_size = struct.unpack_from('<H', data, pe+20)[0]
    optional = pe+24
    if machine != 0xaa64 or struct.unpack_from('<H', data, optional)[0] != 0x20b:
        raise ValueError('not ARM64 PE32+')
    if struct.unpack_from('<I', data, optional+16)[0] != 0x1335f0:
        raise ValueError('entry RVA mismatch')
    sections = []
    for i in range(count):
        off = optional+optional_size+i*40
        name = data[off:off+8].rstrip(b'\0').decode('ascii')
        virtual_size, rva, raw_size, raw = struct.unpack_from('<4I', data, off+8)
        sections.append((name, rva, virtual_size, raw, raw_size))

    def read(rva, size):
        for name, start, vsize, raw, rawsize in sections:
            if start <= rva and rva+size <= start+min(vsize, rawsize):
                return name, data[raw+rva-start:raw+rva-start+size]
        raise ValueError('RVA not backed by section bytes')

    entry_section, _ = read(0x1335f0, 4)
    timeout_section, fingerprint = read(0x2bec5c, 4)
    if entry_section != '.text' or timeout_section != 'PAGE' or fingerprint != bytes.fromhex('68f4ff90'):
        raise ValueError('section or timeout fingerprint mismatch')
    for profile, types in ((0x1bbf90, (0, 4, 5)), (0x1bc010, (0, 1, 2))):
        for i, typ in enumerate(types):
            _, row = read(profile+i*0x20, 12)
            if struct.unpack('<3I', row) != (i, typ, 0x400):
                raise ValueError('static profile mismatch')
        if struct.unpack('<I', read(profile+0x68, 4)[1])[0] != 0:
            raise ValueError('profile sentinel mismatch')
    return {'sha256': SHA256, 'machine': 'ARM64', 'entry_rva': '0x1335f0',
            'entry_section': entry_section, 'timeout_rva': '0x2bec5c',
            'timeout_section': timeout_section, 'timeout_dword': '0x90fff468'}


def pointer(expr, size):
    # Nested conditions are used rather than relying on expression short circuit.
    return [f'({expr} & 0xffff000000000000) == 0xffff000000000000',
            f'({expr} & 0x7) == 0', f'$vvalid({expr},0x{size:x})']


def wrap(guards, body, unavailable):
    for condition in reversed(guards):
        body = f'.if ({condition}) {{ {body} }} .else {{ .echo [HFI-U] }}'
    if len(body.encode('ascii'))+ACK_RESERVE > MAX_COMMAND:
        raise ValueError('command exceeds budget including ACK reserve')
    return body


def generate(module_base, boot_id, tag, binary=DEFAULT_PE, include_gx_packet=False):
    if isinstance(module_base, bool) or not isinstance(module_base, int) or not 0xffff000000000000 <= module_base <= 0xffffffffff000000 or module_base & 0xfff:
        raise ValueError('module base must be an aligned kernel address with image headroom')
    if isinstance(boot_id, bool) or not isinstance(boot_id, int) or boot_id < 1 or boot_id > 0x7fffffff:
        raise ValueError('positive bounded integer boot id required')
    if not isinstance(tag, str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9-]{0,39}', tag):
        raise ValueError('invalid exclusive tag')
    verified = verify_pe(binary)
    base = f'0x{module_base:x}'
    cookie = int(hashlib.sha256(f'{base}/{boot_id}/{tag}'.encode()).hexdigest()[:8], 16)
    core = [f'@pc == {base}+0x2bec5c', '$vvalid(@pc,0x4)',
            'dwo(@pc) == 0x90fff468', '@w23 == 0x102']
    core += pointer('@x21', 0x1c00)
    core += ['dwo(@x21+0x78) == 0xdeadbeef', '(dwo(@x21+0x7c) & 0x1) == 0x1']
    core += pointer('@x20', 0x5b0)
    core += ['@x20 == poi(@x21+0x1580)']
    core += pointer('@x19', 0x38) + pointer('@sp', 0x10)
    commands = []

    def add(name, extra, body, size=None):
        command = wrap(core+extra, body, 'HFI-UNAVAILABLE-'+name)
        commands.append({'ordinal': len(commands)+1, 'name': name, 'command': command,
                         'command_bytes': len(command.encode('ascii')),
                         'ack_reserve_bytes': ACK_RESERVE, 'expected_blob_bytes': size})

    add('bind-source', [], f'r @$t10=@x21; r @$t11=@x20; r @$t12=@x19; r @$t13=@sp; r @$t14=poi(@sp+0x8); r @$t15=0x{cookie:x}; .echo [HFI-SOURCE-BOUND]; r pc; r x21; r x20; r x19; r w23; r sp; dq @sp+0x8 L0x1; dd @x19+0x24 L0x1')
    core += [f'@$t15 == 0x{cookie:x}', '@x21 == @$t10', '@x20 == @$t11',
             '@x19 == @$t12', '@sp == @$t13', 'poi(@sp+0x8) == @$t14']

    def blob(name, expr, size, guards=()):
        # A relative, sanitized filename is proposed; output directory is an
        # explicit future transport responsibility. No live directory default.
        add(name, list(guards), f'.writemem {tag}-{name}.bin {expr} L?0x{size:x}; .echo [HFI-PROPOSED-{name}]', size)

    blob('H', '@x21', 0x1c00)
    blob('waiter', '@x19', 0x38)
    add('saved-caller', [], '.echo [HFI-SAVED-CALLER]; dq @sp+0x8 L0x1; dd @x19+0x24 L0x1')
    if include_gx_packet:
        blob('GXpacket', '@sp+0xc8', 0x10,
             [f'poi(@sp+0x8) == {base}+0x2bdc9c', '@x19 == @sp+0x90', '$vvalid(@sp+0xc8,0x10)'])

    s = 'poi(@x20+0x120)'
    a = 'poi(@x20+0xc8)'
    allocator = [f'poi(@x21+0x228) == {base}+0x26a170', f'poi(@x21+0x230) == {base}+0x26a220']
    owned = allocator+['dwo(@x20+0xc0) == 0x30b8', 'poi(@x20+0xe0) != 0']
    owned += pointer(a, 0x30b8)
    owned += ['dwo(@x20+0x128) == 0x3',
              f'(((dwo(@x21+0x1080) & 0x1000) != 0) & ({s} == {base}+0x1bc010) & (dwo(@x20) == 0x2)) | (((dwo(@x21+0x1080) & 0x1000) == 0) & ({s} == {base}+0x1bbf90) & (dwo(@x20) == 0x1))',
              f'$vvalid({s},0x70)', f'poi(@x20+0x118) == {a}+0x18']
    for i in range(3):
        record = f'{s}+0x{i*0x20:x}'
        owned += [f'dwo({record}) == 0x{i:x}', f'dwo({record}+0x8) == 0x400',
                  f'poi({record}+0x18) == {a}+0x{0xb0+i*0x1000:x}',
                  f'dwo({record}+0x10) == 0x{0xb0+i*0x1000:x}']
    owned += [f'dwo({s}+0x68) == 0']
    blob('hfi-q118', 'poi(@x20+0x118)', 0x90, owned+pointer('poi(@x20+0x118)', 0x90))
    blob('hfi-q120obj', '@x20+0x120', 0x100, owned)
    blob('hfi-qdata', f'poi({s}+0x18)', 0x3000, owned+pointer(f'poi({s}+0x18)', 0x3000))
    log = 'poi(@x21+0x1a48)'
    blob('gmu-log', log, 0x4000, allocator+['dwo(@x21+0x1a40) == 0x4000', 'poi(@x21+0x1a60) != 0']+pointer(log, 0x4000))
    add('end-proof', [], '.echo [HFI-END-PROOF]; r pc; r x21; r x20; r x19; r w23; r sp; dq @sp+0x8 L0x1; dd @x21+0x15c8 L0x1')
    return {'status': 'LOCAL_ONLY_NOT_READY', 'source_kind': 'HFI', 'boot_id': boot_id,
            'module_base': base, 'tag': tag, 'binary': verified,
            'hardware_install': {'status': 'ENGINE_SIZE4_CONFIRMED_LIVE_INSTALL_UNVALIDATED',
                                 'candidate_address': f'0x{module_base+0x2bec5c:x}',
                                 'selected_size': 4, 'executable_command': None,
                                 'engine_sha256': 'ad50a89dea9ec578a2db92273eccd6cd96f068a63e0b7b9fe8b9d74fdd73707b',
                                 'evidence_manifest_sha256': 'a2cb35862fc8f76ad21989f2d1d8fdc203831cb4779ecbb36cdd800aa5da3a46',
                                 'ba_parser_validated': False, 'hardware_arming_validated': False},
            'unavailable_components': {'L0': {'status': 'UNAVAILABLE_ALLOCATION_LIFETIME_NOT_PROVEN',
                'candidate_slot_rva': '0x1c6b80', 'legacy_requested_bytes': 0x2800,
                'reason': 'Current global/readability and legacy capture length do not establish source allocation/lifetime. No L0 memory command emitted.'}},
            'required_review': ['No commands have been sent. Root review required.',
                'Before EVERY command, future transport must prove stopped, same expected boot/module, exclusive epoch and no pending request; boot is not a target expression.',
                'Reserve debugger pseudo-registers t10 through t15 exclusively. Bind-source must succeed before subsequent commands.',
                'Do not retry or advance after missing acknowledgement, guard failure, partial file or changed stop. Validate response markers and exact file sizes independently.',
                'Same PC/pointers do not prove no intervening resume. Future transport must enforce no-resume epoch throughout.',
                'H7c inactive refuses explicitly; no fallback ownership assumption.',
                'Sequential RAM observations; CPU stop does not freeze GMU DMA. No atomicity or complete capture claim.',
                'Waiter includes raw reply pointer at +28; it is never dereferenced. Without reply bytes this cannot distinguish late/error ACK.',
                'First timeout is not filtered by sequence or caller. Optional GX packet requires exact current saved caller and stack waiter binding.',
                'L0 omitted: source allocation/lifetime proof for legacy 2800-byte span is unavailable.',
                'No .call, MMIO, software PAGE breakpoint, hardware install, continue or boot action is generated.'],
            'commands': commands}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--module-base', required=True, type=lambda x: int(x, 0))
    parser.add_argument('--boot-id', required=True, type=int)
    parser.add_argument('--tag', required=True)
    parser.add_argument('--binary', type=Path, default=DEFAULT_PE)
    parser.add_argument('--include-gx-packet', action='store_true')
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    proposal = generate(args.module_base, args.boot_id, args.tag, args.binary, args.include_gx_packet)
    # Refuse overwrite: a proposal cannot replace an existing source epoch.
    with args.output.open('x', encoding='utf-8') as stream:
        json.dump(proposal, stream, indent=2)
        stream.write('\n')


if __name__ == '__main__':
    main()
