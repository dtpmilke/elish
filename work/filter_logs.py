import glob, os

for f in sorted(glob.glob(r'C:\elish-pc\work\logfs_latest\logfs\UefiLog*.txt')):
    with open(f, 'rb') as fp:
        raw = fp.read()
    txt = raw.decode('latin1', 'ignore')
    lines = [l.strip() for l in txt.splitlines() if len(l.strip()) > 3]
    print(f"=== {os.path.basename(f)} (lines: {len(lines)}) ===")
    # Look for interesting strings
    for l in lines:
        if any(w in l for w in ['Slot', 'reboot', 'Reset', 'EBS', 'ExitBootServices', 'Windows', 'bootmgfw', 'crash', 'Error', 'Exception', 'pureason']):
            print("  ", l)
