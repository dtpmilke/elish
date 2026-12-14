"""Position the engine timeout on the probe's QPC clock using adjacent VSync events."""
import json
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
import subprocess

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / 'hfi1r14'))
from queue_report import read_events

capture = HERE / 'disk-80fb3d0c' / 'result'
with TemporaryDirectory() as temp:
    xml = Path(temp) / 'events.xml'
    subprocess.run(['tracerpt.exe', str(capture/'frame.etl.001'), '-of', 'XML', '-o', str(xml), '-y'],
                   check=True, cwd=temp, stdout=subprocess.DEVNULL)
    events = sorted(read_events(xml, {17, 540}))
timeout = next(r for r in events if r[2] == 540 and r[4]['EngineOrdinal'] == 0)
vsync = [r for r in events if r[2] == 17 and r[4]['pDxgAdapter'] == timeout[4]['pDxgAdapter']
         and r[4].get('VidPnTargetId') == 0 and r[4].get('VidPnSourceId') == 0]
before = next(r for r in reversed(vsync) if r[0] < timeout[0])
after = next(r for r in vsync if r[0] > timeout[0])
series = (capture/'series.log').read_text()
start = int(re.search(r' started qpc=([0-9a-f]+)',series)[1],16)
freq = int(re.search(r'qpc_frequency=([0-9a-f]+)',series)[1],16)
print(json.dumps(dict(timeout_row=timeout[1], frame_before=before[4], frame_after=after[4],
                      next_vsync_row=after[1], next_vsync_ms_after_timeout=(after[0]-timeout[0])/1e6,
                      probe_start_qpc=start, qpc_frequency=freq,
                      probe_seconds_after_next_vsync=(start-after[4]['FrameQPCTime'])/freq),indent=2))
