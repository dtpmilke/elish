"""Exercise hypothetical fetch boundaries against every packet captured in r18."""
import json
import re
import shutil
from tempfile import TemporaryDirectory
from pathlib import Path

from position import load_capture, locate, locate_level, read_buffer

HERE=Path(__file__).resolve().parent
SOURCE=HERE.parent/'hfi1r18/kd-01'


def independently_label_words(buf):
    labels=[]
    for packet in buf.packets:
        assert len(labels)==packet['word']
        labels.extend((packet['word'],index) for index in range(1+packet['count']))
    assert len(labels)==buf.words
    return labels


def verify():
    capture=load_capture(SOURCE)
    top=capture['top']
    children=capture['children']
    assert capture['missing_children']==[] and len(children)==20 and top.words==925
    assert top.sha256=='af1cf29f5fb9e2b881402fe5e3a8e2257a740e1bcf5f295254de9a669150091c'
    receipts=[]
    for buf in [top,*children]:
        words=independently_label_words(buf)
        for edge in range(buf.words+1):
            for model,base in (('fixed_ib_base',buf.va),
                               ('advancing_base_at_remaining_boundary',buf.va+4*edge)):
                item,=locate_level([buf],base,buf.words-edge)['candidates']
                assert model in item['models'] and item['boundary_dw']==edge
                for name,index in [('preceding_word',edge-1),('following_word',edge)]:
                    value=item[name]
                    if 0<=index<buf.words:
                        assert (value['header_word'],value['word_in_packet'])==words[index]
                    else:
                        assert value is None
        assert locate_level([buf],buf.va,buf.words+1)['status']=='no_matching_extent'
        receipts.append(dict(va=hex(buf.va),words=buf.words,sha256=buf.sha256,
                             packets=len(buf.packets),parent_calls=buf.callers,
                             modeled_boundaries_per_base_model=buf.words+1))

    duplicate,=[b for b in children if len(b.callers)>1]
    assert duplicate.callers==[574,633]
    for call in duplicate.callers:
        result=locate(capture,ib1=top.va,rem1=top.words-call-4,ib2=duplicate.va,rem2=duplicate.words-1)
        hit,=result['ib2']['candidates']
        assert hit['callers']==duplicate.callers and hit['call_sites_adjacent_to_parent_boundary']==[call]
        assert not result['execution_pc_proven']
    assert locate_level(children,0,0)['status']=='empty_registers'
    assert locate_level(children,0,1)['status']=='zero_base_with_remaining'
    assert locate_level(children,duplicate.va+1,1)['status']=='unaligned_base'
    assert not locate_level([top],top.va+4,top.words-20)['candidates']
    assert not locate_level(children,0xfffff000,1)['candidates']
    try:
        locate_level(children,duplicate.va,-1)
    except ValueError:
        pass
    else:
        raise AssertionError('Invalid raw register value accepted')
    # One actual neighbouring pair: the end of buffer A can equal the base of B.
    pairs=[(a,b) for a in children for b in children if a.va+4*a.words==b.va]
    assert pairs
    adjacent=locate_level(children,pairs[0][1].va,0)
    assert adjacent['status']=='zero_remaining_possibly_stale' and len(adjacent['candidates'])>=2
    info=json.loads((SOURCE/'ib-confirm/manifest.json').read_bytes())
    try:
        read_buffer(SOURCE/'ib-confirm/active-ib.bin',info['active_ib'],info,info['root']^4096,[])
    except ValueError:
        pass
    else:
        raise AssertionError('Foreign translation root was accepted')
    with TemporaryDirectory() as temporary:
        single=Path(temporary)
        for path in [SOURCE/'event540.bin', *SOURCE.glob('cp-*.bin')]:
            shutil.copyfile(path,single/path.name)
        # The ordinary first-pass folder contains the same completed manifest
        # layout. A second copy is optional; child capture can also be partial.
        shutil.copytree(SOURCE/'ib-confirm',single/'ib')
        first_only=load_capture(single)
        assert first_only['top'].sha256==top.sha256 and len(first_only['missing_children'])==20
        # Use the actual interrupted r18 first-pass manifest, which has the
        # full IB hash but no successful final root check.
        shutil.copyfile(SOURCE/'ib/manifest.json',single/'ib/manifest.json')
        try:
            load_capture(single)
        except ValueError:
            pass
        else:
            raise AssertionError('Unfinished first-pass capture was accepted')
    log=(SOURCE/'run-kd.log').read_text(errors='replace')
    hits=re.findall(r'(?mi)^\s*(?:[0-9a-f]+: kd>\s*)?R17_CP_REGS H=',log)
    assert not hits
    example=locate(capture,ib1=top.va,rem1=915,ib2=children[0].va,rem2=12)
    assert example['ib2']['candidates'][0]['following_word']['header_word']==292
    assert example['ib2']['candidates'][0]['following_word']['names']==['CP_EVENT_WRITE']
    return dict(source="hfi1r18/kd-01",actual_ib_register_samples=len(hits),identity=capture['identity'],
                real_buffers=receipts,real_pm4_packets=sum(r['packets'] for r in receipts),
                confirmed_first_pass_without_second_copy=True,unfinished_first_pass_rejected=True,
                synthetic_cases=sum(r['modeled_boundaries_per_base_model']*2 for r in receipts),
                duplicate_child_parent_calls=duplicate.callers,adjacent_distinct_pairs=len(pairs),
                synthetic_example=example)


if __name__=='__main__':
    report=verify()
    (HERE/'position-replay.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(f"Verified {len(report['real_buffers'])} buffers, {report['real_pm4_packets']} packets, "
          f"{report['synthetic_cases']} modeled cursor cases")
