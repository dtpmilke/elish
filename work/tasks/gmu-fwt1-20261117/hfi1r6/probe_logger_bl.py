import os, struct, subprocess, sys, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from logger import make_logger

def run(cdb, dump):
    plan = make_logger(0xfffff803db3c0000, '21' * 16)
    with tempfile.TemporaryDirectory() as work:
        # Relocate the project's invented user dump to the run's numeric base.
        # Preserve the invented NOP page, at the logger page virtual address.
        data = bytearray(dump.read_bytes())
        streams = {kind:offset for kind, size, offset in struct.iter_unpack('<III', data[32:92])}
        module = streams[4] + 4
        struct.pack_into('<QI', data, module, plan.base, 0x35b000)
        name = 'qcdxkm8250.sys'.encode('utf-16le')
        struct.pack_into('<I', data, module + 20, len(data))
        data.extend(struct.pack('<I', len(name)) + name + b'\0\0')
        struct.pack_into('<Q', data, streams[5] + 4, plan.address & ~4095)
        context = struct.unpack_from('<I', data, streams[3] + 48)[0]
        struct.pack_into('<Q', data, context + 264, plan.address)
        struct.pack_into('<Q', data, streams[6] + 24, plan.address)
        fixture = Path(work, 'offline-arm64.dmp')
        fixture.write_bytes(data)
        commands = Path(work, 'commands.txt')
        commands.write_text(plan.install('') + '\n.echo HFI_BL_BEGIN\nbl\n.echo HFI_BL_END\nq\n')
        env = dict(os.environ, _NT_SYMBOL_PATH=work, _NT_ALT_SYMBOL_PATH=work, _NT_EXECUTABLE_IMAGE_PATH=work)
        result = subprocess.run([str(cdb), '-sins', '-noshell', '-y', work, '-i', work, '-z',
                                 str(fixture), '-cf', str(commands)], capture_output=True,
                                env=env, cwd=work, timeout=30)
        output = result.stdout.decode(errors='replace')
        for line in output.splitlines():
            if ('Operation not supported' in line or '0:000> bp18 ' in line or
                    line.strip() == '0:000> bl' or line.startswith('qcdxkm8250+')):
                print(line)
        result.check_returncode()
        if output.count('Operation not supported by current debuggee') == 2:
            print('UNSUPPORTED_ON_DUMP: engine refused bp18 and bl. No live-row evidence.')
            return
        import re
        match = re.search(r'^\s*(18 e\b[^\r\n]*)$', output.replace('\r',''), re.M)
        if not match or not plan.check(match[1]):
            raise ValueError('CDB bl row missing or rejected')
        print('Confirmed:', match[1])

if __name__ == '__main__':
    run(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())

