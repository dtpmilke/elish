"""Fail-closed nine-step capture. Importing this module never contacts KD."""
from pathlib import Path
import hashlib
import importlib.util
import json
import re
import struct

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location('hfi_capture_generator', HERE.parent / 'hfi-timeout-local' / 'generate.py')
generator = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(generator)
DEFAULT_PE = generator.DEFAULT_PE


class CaptureError(ValueError):
    pass


def require(value, reason):
    if not value:
        raise CaptureError(reason)


def write_json(path, value):
    with path.open('x', encoding='utf-8') as stream:
        json.dump(value, stream, indent=2)
        stream.write('\n')


def check_state(state, anchor):
    require(isinstance(state, dict), 'missing transport state')
    for key in ('boot_id', 'session', 'module_base', 'module_incarnation', 'break_since'):
        require(state.get(key) == anchor[key], 'changed stop identity: '+key)
    require(state.get('stop_id') == anchor['break_since'], 'changed stop ID')
    require(state.get('stopped') is True and state.get('pending') is False, 'break without pending required')
    require(state.get('history_proven') is True and state.get('hit_cursor') == anchor['cursor'],
            'continuous history from consumed hit not proved')
    require(isinstance(state.get('history_cursor'), str) and isinstance(state.get('raw_since_hit'), str),
            'history evidence absent')


def output_lines(raw):
    return [re.sub(r'^\s*(?:(?:\d+:\s*)?kd>\s*)+', '', line)
            for line in raw.splitlines() if not re.match(r'^\s*(?:\d+\s+)?>>>', line)]


def memory_value(raw, address, width):
    values = []
    for line in output_lines(raw):
        match = re.fullmatch(r'\s*([0-9a-fA-F`]{8,17})\s+([0-9a-fA-F`]+)\s*', line)
        if match and int(match[1].replace('`', ''), 16) == address:
            value = match[2].replace('`', '')
            require(len(value) == width, 'unexpected memory row width')
            values.append(int(value, 16))
    require(len(values) == 1, 'memory read missing or ambiguous')
    return values[0]


def source_facts(raw, base):
    raw = '\n'.join(output_lines(raw))
    facts = {}
    # Do not accept command echoes or registers embedded in unrelated text.
    for name in ('pc', 'x21', 'x20', 'x19', 'w23', 'sp'):
        values = re.findall(r'(?m)^\s*'+name+r'=([0-9a-fA-F`]+)\s*$', raw)
        require(len(values) == 1, 'missing or ambiguous source register '+name)
        facts[name] = int(values[0].replace('`', ''), 16)
    require(facts['pc'] == base+0x2bec5c and facts['w23'] == 0x102, 'timeout source mismatch')
    for name in ('x21', 'x20', 'x19', 'sp'):
        require(facts[name] & 0xffff000000000000 == 0xffff000000000000 and facts[name] & 7 == 0,
                'invalid source pointer '+name)
    rows = re.findall(r'(?m)^\s*([0-9a-fA-F`]{8,17})\s+([0-9a-fA-F]{8}`[0-9a-fA-F]{8}|[0-9a-fA-F]{16})\s*$', raw)
    saved = [int(value.replace('`', ''), 16) for address, value in rows
             if int(address.replace('`', ''), 16) == facts['sp']+8]
    require(len(saved) == 1, 'saved LR read missing or ambiguous')
    facts['saved_lr'] = saved[0]
    return facts


def check_reply(reply, marker):
    require(isinstance(reply, dict), 'missing sender receipt')
    raw, ack = reply.get('raw'), reply.get('ack')
    require(reply.get('success') is True and isinstance(reply.get('sender'), dict), 'operation not confirmed')
    require(isinstance(reply.get('request_id'), str) and reply['request_id'], 'request identity missing')
    require(isinstance(raw, str) and isinstance(ack, str) and ack and '\n' not in ack and '\r' not in ack,
            'raw acknowledgement missing')
    require(output_lines(raw).count(ack) == 1, 'unique standalone ACK required')
    require(output_lines(raw).count(marker) == 1, 'unique successful guard marker required')
    require(not re.search(r'\[HFI-U\]|Unable to|Memory access error|Syntax error|Could not|Write error|error\s+[0-9a-fx]+', '\n'.join(output_lines(raw)), re.I),
            'guard or debugger operation failed')
    return raw


def capture(transport, anchor, kd_dir, archive_dir, tag='hfi1', binary=DEFAULT_PE):
    """Run only fixed generated reads; preserve partial evidence and never retry.

    The caller validates the durable consumed-hit ownership handoff. The
    transport holds the exclusive channel throughout this call and verifies
    real stop counters and unchanged raw history from anchor.cursor.
    kd_dir is the independently verified working directory of the KD process.
    """
    archive = Path(archive_dir)
    archive.mkdir(parents=False, exist_ok=False)
    result = {'status': 'HOLD', 'reason': 'capture not completed', 'accepted_steps': [], 'blobs': []}
    try:
        require(isinstance(anchor, dict), 'consumed hit anchor required')
        for key in ('owner', 'session', 'module_incarnation', 'break_since', 'cursor'):
            require(isinstance(anchor.get(key), str) and anchor[key], 'invalid anchor '+key)
        for key in ('boot_id', 'module_base'):
            require(type(anchor.get(key)) is int and anchor[key] > 0, 'invalid anchor '+key)
        require(re.fullmatch('[0-9a-f]{32}', anchor['owner']), 'invalid owner nonce')
        kd = Path(kd_dir)
        require(kd.is_absolute() and kd.is_dir(), 'confirmed absolute KD working directory required')
        require(archive.resolve() != kd.resolve(), 'archive must be separate from KD outputs')
        proposal = generator.generate(anchor['module_base'], anchor['boot_id'], tag, binary, False)
        require(len(proposal['commands']) == 9, 'fixed nine-step plan required')
        write_json(archive / 'anchor.json', anchor)
        write_json(archive / 'proposal.json', proposal)
        source = None
        sequence = None
        requests = set()
        for step in proposal['commands']:
            ordinal, name, size = step['ordinal'], step['name'], step['expected_blob_bytes']
            command_file = archive / f'{ordinal:02d}-{name}.kd'
            with command_file.open('x', encoding='ascii', newline='') as stream:
                stream.write(step['command']+'\n')
            pre = transport.inspect()
            check_state(pre, anchor)
            write_json(archive / f'{ordinal:02d}-pre.json', pre)
            blob = kd / f'{tag}-{name}.bin' if size else None
            require(blob is None or not blob.exists() and not blob.is_symlink(), 'refuse existing KD output')
            reply = transport.send(step['command'], ordinal, size, command_file)
            write_json(archive / f'{ordinal:02d}-receipt.json', reply)
            marker = {'bind-source': '[HFI-SOURCE-BOUND]', 'saved-caller': '[HFI-SAVED-CALLER]',
                      'end-proof': '[HFI-END-PROOF]'}.get(name, f'[HFI-PROPOSED-{name}]')
            raw = check_reply(reply, marker)
            require(reply['request_id'] not in requests, 'reused request identity')
            requests.add(reply['request_id'])
            post = transport.inspect()
            write_json(archive / f'{ordinal:02d}-post.json', post)
            check_state(post, anchor)
            if name in ('bind-source', 'end-proof'):
                facts = source_facts(raw, anchor['module_base'])
                if source is None:
                    source = facts
                    sequence = memory_value(raw, facts['x19']+0x24, 8)
                else:
                    require(facts == source, 'end-proof differs from bound source')
            if name == 'saved-caller':
                require(memory_value(raw, source['sp']+8, 16) == source['saved_lr'], 'saved caller differs from bound source')
                require(memory_value(raw, source['x19']+0x24, 8) == sequence, 'saved sequence differs from bound source')
            if blob is not None:
                counts = re.findall(r'^Writing ([0-9a-fA-F]+) bytes\.*\s*$', '\n'.join(output_lines(raw)), re.M)
                require(len(counts) == 1 and int(counts[0], 16) == size, 'writemem byte-count proof missing or wrong')
                require(blob.is_file() and not blob.is_symlink(), 'new binary missing or not regular file')
                data = blob.read_bytes()
                require(len(data) == size, 'binary exact length mismatch')
                if name == 'waiter':
                    require(struct.unpack_from('<I', data, 0x24)[0] == sequence, 'waiter sequence differs from source')
                digest = hashlib.sha256(data).hexdigest()
                target = archive / blob.name
                with target.open('xb') as stream:
                    stream.write(data)
                require(hashlib.sha256(target.read_bytes()).hexdigest() == digest, 'archive copy SHA256 mismatch')
                result['blobs'].append({'name': name, 'path': str(target.resolve()), 'bytes': size, 'sha256': digest})
            result['accepted_steps'].append(ordinal)
        require(len(result['blobs']) == 6, 'six accepted binaries required')
        result.update(status='COMPLETE', reason='nine guarded reads and six exact archived binaries accepted; CPU remains stopped')
    except Exception as exc:
        result['reason'] = f'{type(exc).__name__}: {exc}'
    write_json(archive / 'result.json', result)
    return result
