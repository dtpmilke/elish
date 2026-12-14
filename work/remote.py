import subprocess
import sys
import base64

def run_remote_ps(ps_cmd, timeout=30):
    b64_cmd = base64.b64encode(ps_cmd.encode('utf-16le')).decode('ascii')
    cmd = [
        r'C:\Program Files\Git\usr\bin\ssh.exe',
        '-i', r'C:\elish-pc\secrets\elish_ed25519',
        '-o', 'StrictHostKeyChecking=no',
        '-o', 'ConnectTimeout=10',
        'user@192.0.2.1',
        f'powershell.exe -NoProfile -NonInteractive -EncodedCommand {b64_cmd}'
    ]
    res = subprocess.run(cmd, capture_output=True, timeout=timeout)
    def decode_bytes(b):
        try:
            return b.decode('utf-8')
        except UnicodeDecodeError:
            try:
                return b.decode('cp866')
            except UnicodeDecodeError:
                return b.decode('latin1', errors='replace')
    stdout = decode_bytes(res.stdout)
    stderr = decode_bytes(res.stderr)
    return res.returncode, stdout, stderr

if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == '-':
        cmd_text = sys.stdin.read()
    elif len(sys.argv) > 1:
        cmd_text = ' '.join(sys.argv[1:])
    else:
        cmd_text = sys.stdin.read()
    rc, out, err = run_remote_ps(cmd_text)
    if out:
        print(out)
    if err:
        lines = [l for l in err.splitlines() if not l.startswith('**')]
        if lines:
            print("STDERR:\n" + "\n".join(lines), file=sys.stderr)
    sys.exit(rc)
