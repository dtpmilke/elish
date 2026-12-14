from pathlib import Path
import argparse,os,json
p=argparse.ArgumentParser()
p.add_argument('--kd-dir',type=Path);p.add_argument('--tag');p.add_argument('--boot-id');p.add_argument('--seconds');a=p.parse_args()
(a.kd_dir/'broker-called').write_text('yes')
case=os.environ['HANG2_TEST_CASE']
if case=='POSTBOOT':(a.kd_dir/'post-boot-change').write_text('changed')
if case=='BLOCKED':(a.kd_dir/'blocked-request.json').write_text('{}')
(a.kd_dir/'mock-walk-manifest.json').write_text(json.dumps({'status':'optional_aborted' if case=='OPTIONAL' else 'completed'}))
raise SystemExit(2 if case=='HOLD' else 0)
