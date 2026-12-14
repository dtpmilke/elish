import subprocess, sys

BS = chr(92)


def sh(hive, cmds):
    r = subprocess.run(['hivexsh', hive], input=cmds, capture_output=True, text=True)
    return r.stdout


def children(hive, path):
    return [x for x in sh(hive, 'cd ' + path + '\nls\n').split('\n') if x]


def scan(hive):
    out = {}
    base = BS + 'ControlSet001' + BS + 'Enum'
    for bus in children(hive, base):
        for dev in children(hive, base + BS + bus):
            for inst in children(hive, base + BS + bus + BS + dev):
                p = base + BS + bus + BS + dev + BS + inst
                v = sh(hive, 'cd ' + p + '\nlsval ConfigFlags\n').strip()
                if v and v != '0':
                    out[bus + BS + dev + BS + inst] = v
    return out


for h in sys.argv[1:]:
    r = scan(h)
    print('==', h, len(r))
    for k, v in sorted(r.items()):
        print(v, k)
