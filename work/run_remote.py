import subprocess, base64, sys

def run_ps(ps_code):
    b64 = base64.b64encode(ps_code.encode('utf-16le')).decode('ascii')
    cmd = f"powershell -NoProfile -EncodedCommand {b64}"
    res = subprocess.run(
        ['ssh', '-o', 'StrictHostKeyChecking=no', '-i', 'C:/elish-pc/secrets/elish_ed25519', 'user@192.0.2.1', cmd],
        capture_output=True, text=True, encoding='cp866', errors='replace'
    )
    return res.stdout, res.stderr

if __name__ == '__main__':
    code = sys.stdin.read() if not sys.argv[1:] else sys.argv[1]
    out, err = run_ps(code)
    if out:
        print(out)
    if err:
        print("ERR:", err, file=sys.stderr)
