"""Validate the node and voter identities used by the elish DDR owner."""
from pathlib import Path
import hashlib
import json

root = Path(__file__).resolve().parent
source = root.parent / 'gpu0-trial-20261213/end-to-end/pep-ddr-owner/elish-icb-topology.json'
raw = source.read_bytes()
assert hashlib.sha256(raw).hexdigest() == '5c496712fae9d47c33473339420553374ca681628111aca614c8acf841fde5df'
graph = json.loads(raw)
mem = {'MC0', 'SH0', 'ACV'}
expected = {'slv-ebi': {'MC0', 'ACV'}, 'slv-qns-llcc': {'SH0'}}
for voter in ('apps_rsc', 'disp_rsc'):
    attached = {}
    for node, props in graph['nodes'].items():
        hits = {b[1] for b in props['bcm'] if b[0] == voter and b[1] in mem}
        if hits:
            attached[node] = hits
    suffix = '_display' if voter == 'disp_rsc' else ''
    assert attached == {n + suffix: targets for n, targets in expected.items()}
routes = graph['routes']
for name, source_node in [('gpu_ddr','mas-qnm-gpu'), ('cpu_ddr','mas-chm-apps'),
                          ('usb_ddr','mas-xm-usb3-0'), ('pcie_ddr','mas-xm-pcie3-0')]:
    path = routes[name]['path']
    assert path[0] == source_node and path[-1] == 'slv-ebi' and 'slv-qns-llcc' in path
    for left, right in zip(path, path[1:]):
        assert right in graph['nodes'][left]['edges']
    assert {(r[0], r[1]) for r in routes[name]['votes'] if r[1] in mem} == {('apps_rsc', n) for n in mem}
assert all(r[0] == 'disp_rsc' for r in routes['mdp_ddr']['votes'])
selected = {r[1]: r[2:] for r in graph['bcm'].values() if r[0] == 'apps_rsc' and r[1] in mem}
assert selected == {'MC0':[0x50000,2700000,16,0],'SH0':[0x50004,4000000,64,1],'ACV':[0x5007c,1,0,11]}
print('PASS: APSS MC0/ACV belong to EBI, SH0 to LLCC, four CPU/GPU/USB/PCIe routes and separate display RSC')
print('Source SHA256', hashlib.sha256(raw).hexdigest())

