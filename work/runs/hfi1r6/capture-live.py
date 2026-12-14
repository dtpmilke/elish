from pathlib import Path
import sys,json
ROOT=Path('C:/elish-pc'); TASK=ROOT/'work/tasks/gmu-fwt1-20261117'; RUN=ROOT/'work/runs/hfi1r6'
sys.path[:0]=[str(TASK/'hfi-kd-adapter'),str(TASK/'hfi1-capture')]
from host_adapter import Pins,RealKdAdapter
from transport import RealTransport
from capture import capture
outcome=json.loads((RUN/'control-result.json').read_text(encoding='utf-8-sig'))
assert outcome['status']=='ID17_HIT' and outcome['cleanup17']=='CONSUMED' and outcome['deadline_met'] is True
record=json.loads((RUN/'diagnostic/ownership.json').read_text())
assert record['state']=='consumed'
pins=Pins(**json.loads((RUN/'runtime.json').read_text()))
adapter=RealKdAdapter(pins,RUN/'capture-transport',execute=True)
probe=adapter._probe()
raw=adapter._raw_interval(record['real_event_baseline']['install_cursor'],probe['LogPos'])
from host_adapter import kd_output_lines
marker='[HFI-TIMEOUT-STOP:'+record['owner']+']'
lines=kd_output_lines(raw)
assert lines.count(marker)==1
assert not any(line in ('>>> g','>>> pt','>>> t','>>> [break-in requested]') for line in lines[lines.index(marker)+1:])
# Preserve full installation-to-handoff interval for independent inspection.
(RUN/'capture-handoff-raw.txt').write_text(raw)
anchor=dict(boot_id=pins.boot_id,session=pins.session,module_base=pins.module_base,module_incarnation=record['identity']['module_incarnation'],owner=record['owner'],break_since=probe['Status']['Raw']['BreakSinceUtc'],cursor=probe['LogPos'])
import psutil
kdout=Path(psutil.Process(pins.kd_pid).cwd())
transport=RealTransport(adapter,anchor,kdout)
result=capture(transport,anchor,kdout,RUN/'capture')
print(json.dumps(result,indent=2))



