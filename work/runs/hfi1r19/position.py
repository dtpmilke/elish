"""Map a same-stop IB register sample onto captured PM4 packet boundaries."""
import argparse
from bisect import bisect_right
from dataclasses import dataclass
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import struct
import sys
from xml.etree import ElementTree

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]/'tasks/gmu-fwt1-20261117/buffer-review/HANG8'))
from depth1 import explicit_calls, parse_pm4
sys.path.insert(0, str(HERE.parent/'hfi1r17'))
from cp_queue import read_capture
from packet import analyze


def load_json(path):
    return json.loads(path.read_bytes())


@lru_cache(maxsize=1)
def opcode_names():
    xml = HERE.parents[1]/'tasks/gmu-fwt1-20261117/native-wddm-review/resource-adreno-pm4.xml'
    enum = ElementTree.parse(xml).find('.//{*}enum[@name="adreno_pm4_type3_packets"]')
    result = {}
    for entry in enum:
        value = entry.get('value')
        if value and entry.get('variants') in (None,'A4XX-','A5XX-','A6XX'):
            result.setdefault(int(value,0),[]).append(entry.attrib['name'])
    return result

@dataclass
class Buffer:
    va: int
    words: int
    sha256: str
    packets: list
    starts: list
    callers: list

    def at(self, word):
        if not 0 <= word < self.words:
            return None
        packet = self.packets[bisect_right(self.starts, word)-1]
        field = word-packet['word']
        names = opcode_names().get(packet['opcode_or_register'],[]) if packet['type']==7 else ['PKT4']
        return dict(word=word, header_word=packet['word'], end_word=packet['word']+1+packet['count'],
                    packet_type=packet['type'], opcode_or_register=packet['opcode_or_register'],
                    names=names,role='header' if field == 0 else 'payload', word_in_packet=field)


def read_buffer(path, item, manifest, root, callers):
    data = path.read_bytes()
    va, words = item['va'], item['words']
    if (va<=0 or va%4 or words<=0 or va+words*4>1<<39 or item['bytes']!=len(data)
            or words*4!=len(data) or hashlib.sha256(data).hexdigest()!=item['sha256']):
        raise ValueError(f'Buffer binary/extent mismatch: {path}')
    # The filename or address alone cannot bind an IB to a particular address space.
    leaves = {}
    for entry in manifest['walks']:
        if entry['status']=='leaf' and entry['trace'][0]['table']==root:
            leaves.setdefault(entry['va'], set()).add(entry['pa'])
    pages = {p['pa']:p['sha256'] for p in manifest['pages']}
    off = 0
    while off<len(data):
        matches = leaves.get(va+off, set())
        if len(matches)!=1:
            raise ValueError(f'Missing or conflicting root-bound translation at {va+off:#x}')
        pa, = matches
        page = pa & ~4095
        raw = (path.parent/f'page-{page:x}.bin').read_bytes()
        n = min(len(data)-off, 4096-(pa-page))
        if (len(raw)!=4096 or hashlib.sha256(raw).hexdigest()!=pages.get(page)
                or raw[pa-page:pa-page+n]!=data[off:off+n]):
            raise ValueError(f'Physical source differs at {va+off:#x}')
        off += n
    packets = parse_pm4(data,top=False)
    return Buffer(va,words,item['sha256'],packets,[p['word'] for p in packets],callers)


def load_capture(folder):
    folder = Path(folder)
    src = folder/'ib-confirm'
    if not src.is_dir():
        src = folder/'ib'
    m = load_json(src/'manifest.json')
    node, engine, adapter, done, submitted = struct.unpack('<IIQQQ',(folder/'event540.bin').read_bytes())
    if (m['status']!='captured' or (node,engine)!=(0,0) or not adapter
            or done!=m['previous'] or m['fence']!=done+1 or m['fence']>submitted):
        raise ValueError('IB manifest does not match the engine-0 timeout')
    top = read_buffer(src/'active-ib.bin',m['active_ib'],m,m['root'],[])
    cp = read_capture(folder)
    if (cp!=m['cp'] or not cp['samples_agree'] or cp['before']['started']!=m['fence']
            or cp['before']['completed']!=done):
        raise ValueError('Captured fence and CP queue no longer match the IB manifest')
    batch = analyze((folder/'cp-ring.bin').read_bytes(),fence=m['fence'],
                    memstore_gpu=cp['memstore_gpu'],ring_gpu=cp['ring_gpu'])
    targets = [(ib['gpu_va'],ib['length_dw']) for b in batch['candidates'] for ib in b['indirect_buffers']]
    if batch['status']!='unique' or targets!=[(top.va,top.words)]:
        raise ValueError('Captured IB address/size differs from the fence packet in the CP ring')
    calls, _ = explicit_calls(top.packets,True)
    references = {}
    for call in calls:
        references.setdefault((call['va'],call['words']),[]).append(call['parent_word'])
    children = []
    inventory = folder/'children/markers.json'
    seen = set()
    for i, child in enumerate(load_json(inventory) if inventory.is_file() else []):
        key = (child['va'],child['words'])
        if key in seen or key not in references or child['sites']!=references[key]:
            raise ValueError('Child manifest differs from calls decoded from the captured top IB')
        seen.add(key)
        matches = list(inventory.parent.glob(f'*/child-{i:02}-ib.bin'))
        if len(matches)!=1:
            raise ValueError(f'Missing or ambiguous child binary #{i}')
        manifest = load_json(matches[0].parent/'manifest.json')
        if manifest['boot_id']!=m['boot_id']:
            raise ValueError('Child from another boot')
        children.append(read_buffer(matches[0],child,manifest,m['root'],references[key]))
    identity = dict(boot_id=m['boot_id'],adapter=adapter,engine=engine,node=node,
                    fence=m['fence'],root=m['root'],top_sha256=top.sha256)
    return dict(top=top,children=children,identity=identity,
                missing_children=[dict(va=v,words=n,sites=sites)
                                  for (v,n),sites in references.items() if (v,n) not in seen])


def locate_level(buffers, base, remaining):
    if type(base)!=int or type(remaining)!=int or not (0<=base<1<<64 and 0<=remaining<1<<32):
        raise ValueError('Expected a raw 64-bit base and a raw 32-bit remaining count')
    result = dict(base=base,remaining_dwords=remaining,candidates=[])
    if base==0:
        result['status']='empty_registers' if remaining==0 else 'zero_base_with_remaining'
        return result
    if base%4:
        result['status']='unaligned_base'
        return result
    for buf in buffers:
        if remaining>buf.words:
            continue
        edge = buf.words-remaining
        models = []
        if base==buf.va:
            models.append('fixed_ib_base')
        if base==buf.va+edge*4:
            models.append('advancing_base_at_remaining_boundary')
        if models:
            # Boundary DW N means the fetcher accounts for N words consumed.
            # Prefetch and outstanding work prevent conversion into a retirement PC.
            result['candidates'].append(dict(va=buf.va,words=buf.words,sha256=buf.sha256,
                       models=models,boundary_dw=edge,preceding_word=buf.at(edge-1),
                       following_word=buf.at(edge),callers=buf.callers))
    if remaining==0:
        result['status']='zero_remaining_possibly_stale'
    elif not result['candidates']:
        result['status']='no_matching_extent'
    elif len(result['candidates'])==1:
        result['status']='one_matching_extent'
    else:
        result['status']='multiple_matching_extents'
    return result


def locate(capture, *, ib1, rem1, ib2, rem2):
    parent=locate_level([capture['top']],ib1,rem1)
    child=locate_level(capture['children'],ib2,rem2)
    near = []
    for candidate in parent['candidates']:
        for key in ('preceding_word','following_word'):
            packet=candidate[key]
            if packet and packet['packet_type']==7 and packet['opcode_or_register']==0x3f:
                near.append(packet['header_word'])
    for candidate in child['candidates']:
        candidate['call_sites_adjacent_to_parent_boundary']=sorted(set(near)&set(candidate['callers']))
    return dict(capture=capture['identity'],ib1=parent,ib2=child,
                missing_child_captures=capture['missing_children'],execution_pc_proven=False,
                interpretation='Candidate PM4 fetch boundaries assuming a remaining count in DWORDs. '
                'Zero counts can be stale. Parent and child registers may be sampled at different times. '
                'A matching parent call is supporting context only.')


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('folder',type=Path)
    for name in ('ib1','rem1','ib2','rem2'):
        ap.add_argument('--'+name,required=True,type=lambda x:int(x,0))
    args=vars(ap.parse_args())
    print(json.dumps(locate(load_capture(args.pop('folder')),**args),indent=2))
