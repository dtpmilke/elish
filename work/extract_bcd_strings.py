import re

def extract_utf16_strings(path):
    with open(path, 'rb') as f:
        data = f.read()
    # UTF-16LE pattern: sequence of printable ascii chars followed by \x00
    res = []
    pattern = re.compile(b'(?:[\x20-\x7e]\x00){3,}')
    for m in pattern.finditer(data):
        try:
            s = m.group(0).decode('utf-16le')
            res.append(s)
        except:
            pass
    return res

s1 = extract_utf16_strings(r"C:\elish-pc\work\BCD_pulled")
print(f"BCD_pulled strings ({len(s1)}):")
for s in s1[:40]:
    if any(k in s.lower() for k in ['windows', 'efi', 'boot', 'system', 'path', 'debug', 'test', 'device']):
        print(" ", s)

s2 = extract_utf16_strings(r"C:\elish-pc\work\BCD_pre_bootseq")
print(f"\nBCD_pre_bootseq strings ({len(s2)}):")
for s in s2[:40]:
    if any(k in s.lower() for k in ['windows', 'efi', 'boot', 'system', 'path', 'debug', 'test', 'device']):
        print(" ", s)
