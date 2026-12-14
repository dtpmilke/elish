import re, difflib
rep = open(r'C:\elish-pc\work\dev\d5-audio\p3b\REPORT.md','rb').read().decode('utf-8')
fence = chr(96)*3
pat = re.escape(fence) + r'diff\n(.*?)' + re.escape(fence)
blocks = re.findall(pat, rep, re.S)
print('blocks:', len(blocks))
d1 = open(r'C:\elish-pc\work\dev\d5-audio\p3b\diff-dsp.h.diff','rb').read().decode('utf-8')
d2 = open(r'C:\elish-pc\work\dev\d5-audio\p3b\diff-plat.c.diff','rb').read().decode('utf-8')
if len(blocks) >= 2:
    b1, b2 = blocks[0], blocks[1]
    print('dsp.h diff identical:', b1.strip() == d1.strip())
    print('plat.c diff identical:', b2.strip() == d2.strip())
    for name, a, b in (('dsp', d1.strip(), b1.strip()), ('plat', d2.strip(), b2.strip())):
        if a != b:
            print('---', name, 'mismatch:')
            for line in list(difflib.unified_diff(a.splitlines(), b.splitlines(), 'file', 'report', lineterm=''))[:60]:
                print(line)
else:
    print('NOT ENOUGH BLOCKS')
