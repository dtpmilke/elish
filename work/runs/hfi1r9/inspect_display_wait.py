"""Inspect the r9 display wait on the same boot and release our debugger stop."""
import json
import subprocess
from live_kd import KD, LIVE, PS, kd, known, state, store


def main():
    pin = known()
    assert state()['State'] == 'running'
    reply = subprocess.run([PS, '-NoProfile', '-File', 'C:/elish-pc/tools/kd-v3/kd-break.ps1',
                            '-TimeoutSeconds', '25'], capture_output=True, check=True, timeout=40)
    br = json.loads(reply.stdout.decode('utf-8-sig'))
    assert br['ExitCode'] == 0 and state()['State'] == 'break' and known() == pin
    store('display-wait-break.json', br)
    try:
        for name, cmd in [
            ('event', 'dt nt!_KEVENT ffff9402f161c040'),
            ('dwm', '!thread ffff9402f6eb5080 16'),
            ('waiter26', '!thread ffff9402f5048100 16'),
            ('poaction', '!poaction'),
            ('qcdx-stacks', '!stacks 2 qcdxkm8250'),
        ]:
            receipt=kd('display-'+name, cmd)
            print(name, len(receipt['Output']), flush=True)
    finally:
        if known() == pin and state()['State'] == 'break' and not (KD/'blocked-request.json').exists():
            kd('display-resume', 'g')


if __name__ == '__main__':
    main()
