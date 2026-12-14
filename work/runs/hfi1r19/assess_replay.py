"""Check real r18 absence and inject labelled examples into a copy of the boot log."""
import hashlib
import json
from pathlib import Path
import shutil
import tempfile

from assess import FIELDS, HERE, assess, decode, load_capture, read_capture


def verify():
    folder = HERE.parent/'hfi1r18/kd-01'
    log = (folder/'run-kd.log').read_text(errors='replace')
    result = assess(folder, log)
    assert result['samples']==[] and result['first_tdr_line'] > 0
    assert not any(result['configured_observers'].values())
    cap = load_capture(folder)
    cp = read_capture(folder)
    ring = decode((folder/'ring.bin').read_bytes())
    top = cap['top']
    child = cap['children'][0]
    values = dict(A=ring['adapter'], H=ring['engine'], D=0xffff000000010000,
                  ROOT=cap['identity']['root'], START=16, DONE=15, RB=cp['ring_gpu'],
                  WPTR=1005, RPTR=884, CAP=16384, CTL=13,
                  IB1=top.va, REM1=top.words-10, IB2=child.va, REM2=12)
    def sample(**updated):
        payload = values | updated
        return 'R19_CP_REGS '+' '.join(f'{k}={payload[k]:x}' for k in FIELDS)
    reset = f'R19_RESET A={values["A"]:x} NODE=0'
    injected = log.splitlines()
    injected[result['first_tdr_line']-1:result['first_tdr_line']-1] = [
        'R19_COLLECT H=12', 'R19_COLLECT_FLAG FLAG=0', sample()]
    injected += ['R19_COLLECT_IRQL IRQL=2','R19_CP_HIT','R19_SKIP_OWNER',
                 '>>> .printf "'+sample()+'"', sample(), sample(START=17),
                 sample(ROOT=values['ROOT']+4096), reset, sample()]
    with tempfile.TemporaryDirectory() as tmp:
        fixture = Path(tmp)/'synthetic'
        shutil.copytree(folder,fixture)
        actions = HERE/'prepared-01'
        for action in actions.glob('*.kd'):
            shutil.copyfile(action,fixture/action.name)
        prep = json.loads((fixture/'prep.json').read_bytes())
        preset = (fixture/'preset.kd').read_bytes()
        prep['PresetSha1'] = hashlib.sha1(preset).hexdigest()
        prep['Lines'] = [dict(Command=line,Result='accepted',ExitCode=0)
                         for line in preset.decode('ascii').splitlines()]
        (fixture/'prep.json').write_text(json.dumps(prep))
        replay = assess(fixture, '\n'.join(injected))
    assert all(replay['configured_observers'].values())
    assert replay['observed_diagnostics']['before_first_tdr']['R19_COLLECT_FLAG FLAG=0x0']==1
    assert replay['observed_diagnostics']['after_first_tdr']['R19_SKIP_OWNER']==1
    before, after, wrong, foreign, late = replay['samples']
    assert before['timing']=='before_first_tdr' and 'position' in before
    assert after['timing']=='after_first_tdr_without_intervening_observed_reset'
    assert after['position']['ib2']['candidates'][0]['following_word']['header_word']==292
    assert wrong['mismatches']==['START'] and 'position' not in wrong
    assert foreign['mismatches']==['ROOT'] and 'position' not in foreign
    assert late['timing']=='after_observed_reset' and 'position' not in late
    assert replay['correlated_samples']==2
    print(f"r18 real: 0 register samples, first TDR line {result['first_tdr_line']}. "
          "Synthetic: both sides of TDR classified, wrong fence/root and post-reset excluded.")


if __name__=='__main__':
    verify()
