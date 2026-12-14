
import hashlib, json, sys
from pathlib import Path
from Registry import Registry

ROOT = Path(r'C:/elish-pc')
T = ROOT/'work/tasks/bcd-local-fix-20261108'
R = ROOT/'work/runs/hive-20261108-afterboot'
EXP = {
 R/'BCD.before-bootseq': '68c0e218fa7f6c3ca98d3363702ccb11da68c0bdb48fbda033ccee8f0d842840',
 R/'BCD': 'ef029b6e01c1c282bdbfc4ff52eda0f471731ffcb8450c75724577d7a2c4e460',
 T/'BCD.fixed': '8ab37b34a5cff112f5b48b090d829c67486ff1da92a57b83c28f2623049d6c30',
}
GUID = '{69680f4d-d8d9-11f1-a795-000000005aad}'
KEY = '\\Objects\\{9dea862c-5cdd-4e70-acc1-f32b344d4795}\\Elements\\24000002\\Element'

def flat(f):
    out = {}
    def walk(k, p):
        out[p+'\\'+k.name()+''] = None  # key marker
        for v in k.values():
            out[p+'\\'+v.name()] = {'t': v.value_type(), 'raw': v.raw_data().hex(),
                                    'val': repr(v.value())}
        for s in k.subkeys():
            walk(s, p+'\\'+s.name())
    walk(Registry.Registry(str(f)).root(), '')
    return out

data = {}
for f in EXP:
    data[str(f)] = flat(f)

def diff(a, b):
    A, B = data[str(a)], data[str(b)]
    return [(k, A.get(k), B.get(k)) for k in sorted(set(A)|set(B)) if A.get(k)!=B.get(k)]

res = {'hashes': {}, 'hash_match': {}}
for f, h in EXP.items():
    got = hashlib.sha256(f.read_bytes()).hexdigest()
    res['hashes'][str(f)] = got
    res['hash_match'][str(f)] = (got == h)

b, bad, fx = R/'BCD.before-bootseq', R/'BCD', T/'BCD.fixed'
res['diff_before_fixed'] = diff(b, fx)
res['diff_bad_fixed'] = diff(bad, fx)
res['diff_before_bad'] = diff(b, bad)

node = data[str(fx)].get(KEY)
res['bootseq'] = node
want_hex = (GUID + '\x00\x00').encode('utf-16le').hex()
res['bootseq_expect_hex_matches'] = bool(node and node['raw'] == want_hex)
res['guid_key_exists'] = any(k.startswith('\\Objects\\'+GUID) for k in data[str(fx)])
res['counts'] = {str(k): len(v) for k, v in data.items()}
print(json.dumps(res, indent=2))
