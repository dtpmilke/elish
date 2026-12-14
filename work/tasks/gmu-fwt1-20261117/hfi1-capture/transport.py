"""Explicitly opted-in host capture transport. Importing performs no I/O.

Uses the pinned adapter's runtime and exact raw ACK validators. Every dispatch
is admitted under the v3 queue with the same break/session checked again.
"""
from pathlib import Path
import importlib.util
import json
import re


class TransportError(RuntimeError):
    pass


QUEUE_SCRIPT = r'''
param([string]$Config)
$ErrorActionPreference='Stop'
$c=Get-Content -LiteralPath $Config -Raw | ConvertFrom-Json
. $c.library
$q=Enter-KdSendQueue -Root $c.kd_dir -WaitSeconds 0
if (-not $q.Ok) { throw 'capture queue admission refused' }
try {
 $s=Get-KdStatus -Root $c.kd_dir
 if ($s.Verdict -ne 'ok' -or -not $s.Alive -or -not $s.KdAlive -or
     $s.EffectiveState -ne 'break' -or $s.BootId -ne $c.boot_id -or
     $s.WrapperPid -ne $c.wrapper_pid -or $s.KdPid -ne $c.kd_pid -or
     $s.Raw.WrapperStartTicks -ne $c.wrapper_start_ticks -or
     (Get-KdProcStartTicks $c.kd_pid) -ne $c.kd_start_ticks -or
     $s.Raw.KernelBase -cne $c.kernel_base -or
     $s.Raw.BreakSinceUtc -cne $c.break_since -or
     (Get-KdLogPos $c.kd_dir) -cne $c.cursor) { throw 'capture identity/stop/cursor changed at queue admission' }
 foreach ($n in @('in.txt','break','blocked-request.json')) {
  if (Test-Path -LiteralPath (Join-Path $c.kd_dir $n)) { throw 'pending request at capture admission' }
 }
 $lines=[IO.File]::ReadAllLines($c.command_file)
 if ($lines.Count -ne 1 -or $lines[0] -cne $c.command) { throw 'command file changed' }
 # Equivalent to Stay / NoNormalize: validate without normalization, then the
 # one-request primitive while retaining the queue through the final receipt.
 $v=Test-KdCommandLine -Line $lines[0] -AllowDanger:([bool]$c.allow_blob)
 if (-not $v.Ok -or $v.Command -cne $lines[0]) { throw 'capture command rejected' }
 $r=Send-KdOne -Root $c.kd_dir -Kind ordinary -Command $lines[0] -TimeoutSeconds 3
 $r.Mode='Stay'
 $r | ConvertTo-Json -Depth 12 -Compress
 exit ([int]$r.ExitCode)
} finally { Exit-KdSendQueue $q }
'''


class RealTransport:
    def __init__(self, adapter, anchor, kd_output, *, cwd_reader=None):
        self.adapter, self.anchor = adapter, dict(anchor)
        self.kd_output = Path(kd_output).resolve(strict=True)
        self.cwd_reader = cwd_reader or self._process_cwd
        self.pending = False
        self._transcripts = []
        self._ordinal = 1
        p = adapter.pins
        spec = importlib.util.spec_from_file_location('hfi_transport_generator', Path(__file__).resolve().parent.parent/'hfi-timeout-local'/'generate.py')
        generator = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(generator)
        self._plan = generator.generate(p.module_base, p.boot_id, 'hfi1', generator.DEFAULT_PE, False)['commands']
        for key, value in {'boot_id': p.boot_id, 'session': p.session,
                           'module_base': p.module_base}.items():
            if anchor.get(key) != value:
                raise TransportError('capture anchor pin mismatch: ' + key)
        for key in ('break_since', 'cursor', 'module_incarnation', 'owner'):
            if not isinstance(anchor.get(key), str) or not anchor[key]:
                raise TransportError('missing capture anchor: ' + key)

    @staticmethod
    def _process_cwd(pid):
        # psutil queries the native process cwd; StartInfo.WorkingDirectory and
        # the host Python cwd are not evidence of the debugger's current cwd.
        import psutil
        return psutil.Process(pid).cwd()

    def _cwd(self):
        if Path(self.cwd_reader(self.adapter.pins.kd_pid)).resolve(strict=True) != self.kd_output:
            raise TransportError('debugger actual working directory differs from approved blob output')

    @staticmethod
    def _transcript(raw):
        return [line[4:] for line in raw.splitlines() if line.startswith('>>> ')]

    def _check(self, probe):
        raw_status = probe['Status']['Raw']
        if raw_status.get('BreakSinceUtc') != self.anchor['break_since']:
            raise TransportError('capture stop changed')
        raw = self.adapter._raw_interval(self.anchor['cursor'], probe['LogPos'])
        if self._transcript(raw) != self._transcripts:
            raise TransportError('foreign/missing/reordered transcript in capture history')
        for line in raw.splitlines():
            if line.lstrip().startswith('>>>') and not line.startswith('>>> '):
                raise TransportError('malformed transcript in capture history')
            if re.search(r'(?i)ModLoad:|ModUnload:|Connected to|Shutdown occurred|Target machine', line):
                raise TransportError('module/session event in capture history')
        return raw

    def inspect(self):
        if self.pending:
            raise TransportError('unresolved capture request; no retry')
        probe = self.adapter._probe()
        self._cwd()
        raw = self._check(probe)
        a = self.anchor
        return dict(boot_id=a['boot_id'], session=a['session'], module_base=a['module_base'],
                    module_incarnation=a['module_incarnation'], stop_id=a['break_since'],
                    break_since=a['break_since'], history_cursor=probe['LogPos'],
                    hit_cursor=a['cursor'], raw_since_hit=raw, history_proven=True,
                    stopped=True, pending=False)

    def send(self, command, ordinal, expected_blob_bytes=None, command_file=None):
        if self.pending:
            raise TransportError('unresolved capture request; no retry')
        if not isinstance(command, str) or any(c in command for c in '\r\n\0'):
            raise TransportError('one physical command line required')
        if type(ordinal) is not int or ordinal != self._ordinal or not 1 <= ordinal <= len(self._plan):
            raise TransportError('canonical capture ordinal required')
        step = self._plan[ordinal-1]
        if command != step['command'] or expected_blob_bytes != step['expected_blob_bytes']:
            raise TransportError('only canonical generated capture command permitted')
        blob = bool(expected_blob_bytes)
        if ('.writemem' in command.lower()) != blob:
            raise TransportError('AllowDanger requires declared blob operation')
        path = Path(command_file).resolve()
        if path.read_text(encoding='utf-8-sig').splitlines() != [command]:
            raise TransportError('exclusive per-command file mismatch')
        p = self.adapter.pins
        pre = self.adapter._probe()
        self._check(pre)
        self._cwd()
        cfg = dict(library=str(Path(p.tools_dir)/'kdv3-lib.ps1'), kd_dir=p.kd_dir,
                   boot_id=p.boot_id, wrapper_pid=p.wrapper_pid, kd_pid=p.kd_pid,
                   wrapper_start_ticks=p.wrapper_start_ticks, kd_start_ticks=p.kd_start_ticks,
                   kernel_base=p.kernel_base, break_since=self.anchor['break_since'],
                   cursor=pre['LogPos'], command_file=str(path), command=command, allow_blob=blob)
        script = path.with_suffix('.transport.ps1')
        config = path.with_suffix('.transport.json')
        with script.open('x', encoding='utf-8') as f:
            f.write(QUEUE_SCRIPT)
        with config.open('x', encoding='utf-8') as f:
            json.dump(cfg, f)
        self.pending = True
        # _run is the existing strict JSON/process-result helper. Any exception
        # leaves pending set permanently: no retry or continuation is dispatched.
        result = self.adapter.sender._run(['-File', str(script), '-Config', str(config)], 6)
        post = self.adapter._probe(read_only_pending=True)
        raw = self.adapter._confirmed(result, pre, post)
        expected = [command, '.echo ' + result['Ack']]
        interval = self.adapter._raw_interval(pre['LogPos'], post['LogPos'])
        if self._transcript(interval) != expected:
            raise TransportError('foreign/missing transcript around owned request')
        self._transcripts.extend(expected)
        self._check(post)
        self._cwd()
        if re.search(r'(?im)^\s*(?:syntax error|could not|unable to|memory access error|error\b)', raw):
            raise TransportError('KD operation error in capture output')
        self.pending = False
        self._ordinal += 1
        return dict(raw=raw, sender=result, request_id=result['RequestId'], ack=result['Ack'], success=True)
