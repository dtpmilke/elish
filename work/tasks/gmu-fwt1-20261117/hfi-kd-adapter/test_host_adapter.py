"""Unit tests only: temporary files and injected sender, no debugger process."""
from dataclasses import asdict, replace
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from uuid import uuid4

from host_adapter import Pins, RealKdAdapter, RealBreakpointLifecycle, REAL_MODE, cursor, model, strict_json


class FakeClock:
    value = 100.0
    def now(self):
        return self.value


class FilesystemSender:
    """A log-producing harness simulation, intentionally not a real adapter."""
    def __init__(self, pins, clock):
        self.pins, self.clock = pins, clock
        self.log = Path(pins.kd_dir) / "out.log"
        self.log.write_text("initial\n", encoding="utf-8")
        self.log.with_name("out.gen").write_text("1", encoding="utf-8")
        self.bp = None
        self.hook = None
        self.calls = []
        self.boot = pins.boot_id
        self.running = False
        self.pc = pins.module_base+model.ENTRY_RVA
        self.facts_extra = {}

    def pos(self):
        stat = self.log.stat()
        birth_ns = getattr(stat, "st_birthtime_ns", stat.st_ctime_ns)
        return f"1:{stat.st_size}:{621355968000000000+birth_ns//100}"

    def probe(self, timeout=4):
        p = self.pins
        return {"Status": {"Verdict": "ok", "Alive": True, "KdAlive": True, "BootId": self.boot,
                           "WrapperPid": p.wrapper_pid, "KdPid": p.kd_pid,
                           "EffectiveState": "running" if self.running else "break",
                           "Raw": {"WrapperStartTicks": p.wrapper_start_ticks, "KernelBase": p.kernel_base}},
                "Pending": False, "KdStartTicks": p.kd_start_ticks, "HostBootTicks": p.host_boot_ticks,
                "LogPos": self.pos(), "Modules": [
                    {"Name": "dbgeng.dll", "Path": p.engine_path, "Sha256": p.engine_sha256, "Version": "10.0.29661.1004"},
                    {"Name": "hfi_bridge.dll", "Path": p.extension_path, "Sha256": p.extension_sha256, "Version": "1"}]}

    def snapshot(self):
        return {"pc": self.pc, "timeout_opcode": model.TIMEOUT_OPCODE,
                "free_execution_slots": 1 if self.bp else 2, "breakpoints": [asdict(self.bp)] if self.bp else [], "consumed": []}

    def send(self, command, timeout):
        self.calls.append(command)
        tokens = command.split()
        op = tokens[1]
        args = dict(token.split("=", 1) for token in tokens[2:])
        before = self.snapshot()
        owner = args["owner"]
        if op == "install":
            self.bp = model.Breakpoint(17, "hardware", "execute", 4, self.pins.module_base+model.TIMEOUT_RVA,
                       True, owner, 1, 0xaa64, 0x14, 4, f".echo [HFI-TIMEOUT-STOP:{owner}]; r pc")
        elif op == "clear":
            self.bp = None
        bridge = {"schema": "hfi-kd-bridge-v1", "request_nonce": args["req"], "operation": op,
                  "owner": owner, "session_assertion": args["session"], "boot_assertion": args["boot"],
                  "ok": True, "hr": 0, "mutation": {"inspect": "none", "install": "installed", "clear": "cleared"}[op],
                  "before": before, "after": self.snapshot(),
                  "facts": {"machine": "ARM64", "module_base": self.pins.module_base, "pe_timestamp": 1730296304,
                            "image_size": 0x10000, "module_name": "qcdxkm8250", "execution_status": 6,
                            "entry_rva": model.ENTRY_RVA, "debuggee_type": 1, "debuggee_qualifier": 0,
                            "image_name": "qcdxkm8250.sys", "module_incarnation": "e12345",
                            "module_epoch_verified": True, "hit_confirmed": False, "hit_owner": "", "w23": 0}}
        bridge["facts"].update(self.facts_extra)
        sender_id = uuid4().hex
        ack = f"__KD_ACK_{sender_id}_END__"
        result = {"RequestId": sender_id, "ExitCode": 0, "State": "acknowledged", "Consumed": True,
                  "TargetState": "break", "BootId": self.boot, "Errors": [], "Ack": ack,
                  "LogPos": self.pos(), "Output": "deliberately ignored"}
        lines = ["HFI_BRIDGE_JSON:"+json.dumps(bridge), ack]
        if self.hook:
            self.hook(result, bridge, lines)
            if lines[0].startswith("HFI_BRIDGE_JSON:"):
                lines[0] = "HFI_BRIDGE_JSON:"+json.dumps(bridge)
        with self.log.open("a", encoding="utf-8", newline="\n") as handle:
            handle.write("\n".join(lines)+"\n")
        result["LogPosEnd"] = self.pos()
        self.clock.value += 0.01
        return result

    def request_break(self, timeout):
        self.running = False
        return {"Code": "ok", "ExitCode": 0, "RequestId": uuid4().hex}


class AdapterTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name)
        self.pins = Pins(str(self.path), str(self.path), str(self.path / "hfi_bridge.dll"), "a"*64,
                         str(self.path / "driver.sys"), "1:2:3:4", 1, 1, 2, 3, 4, 5,
                         "0xffff800000000000", 0xfffff80010000000, "dbgeng:10.0.29661.1004", "b"*64,
                         str(self.path / "dbgeng.dll"), "c"*64, "d"*64, "e"*64, "f"*64)
        self.clock = FakeClock()
        self.sender = FilesystemSender(self.pins, self.clock)
        def local_fixture(adapter):
            adapter.image_size = 0x10000
        # Separate receipt/protocol tests from unavailable signed production bytes.
        self.addCleanup(patch.stopall)
        patch.object(RealKdAdapter, "_validate_files", local_fixture).start()
        self.adapter = RealKdAdapter(self.pins, self.path / "journal", execute=True,
                                     sender=self.sender, now=self.clock.now, tick_ms=lambda: 100000)
        self.adapter.context()  # Initial native epoch discovery is a typed inspect.
        self.sender.calls.clear()

    def request(self, operation="inspect"):
        owner = "a"*32
        bp = model.Breakpoint(17, "hardware", "execute", 4, self.pins.module_base+model.TIMEOUT_RVA,
                              True, owner, 1, 0xaa64, 0x14, 4, f".echo [HFI-TIMEOUT-STOP:{owner}]; r pc")
        return model.Request(uuid4().hex, operation, owner, self.adapter.context(), bp,
                             self.adapter.clock_source, 7.0)

    def test_real_mode_and_explicit_gate(self):
        self.assertEqual(self.adapter.mode, REAL_MODE)
        with self.assertRaisesRegex(model.Refusal, "opt-in"):
            RealKdAdapter(self.pins, self.path / "denied", sender=self.sender)
        self.assertFalse((self.path / "denied").exists())

    def test_inspect_exact_raw_receipt(self):
        receipt = self.adapter.exchange(self.request())
        self.assertEqual(receipt.ack.disposition, "confirmed")
        self.assertEqual(receipt.snapshot.breakpoints, ())
        self.assertIsNone(receipt.checked_before)
        self.assertIn("deadline=", self.sender.calls[0])
        self.assertIn("entry=fffff800101335f0", self.sender.calls[0])

    def test_install_requires_configured_cutoff(self):
        with self.assertRaisesRegex(model.Refusal, "configured"):
            self.adapter.exchange(self.request("install"))
        self.assertEqual(self.sender.calls, [])

    def test_prompt_prefixed_bridge_and_ack(self):
        def prompt(result, bridge, lines):
            lines[:] = ['7: kd> 7: kd> '+line for line in lines]
        self.sender.hook = prompt
        self.assertEqual(self.adapter.exchange(self.request()).ack.disposition, 'confirmed')

    def test_prompt_prefixed_bridge_input_echo_refused(self):
        self.sender.hook = lambda result, bridge, lines: lines.__setitem__(0, '7: kd> >>> '+lines[0])
        with self.assertRaisesRegex(model.Refusal, 'anchored'):
            self.adapter.exchange(self.request())

    def test_install_and_clear_typed_readbacks(self):
        self.adapter.configure_deadline(190, 160)
        installed = self.adapter.exchange(self.request("install"))
        self.assertEqual(installed.checked_before.breakpoints, ())
        self.assertEqual(installed.snapshot.breakpoints[0].flags, 0x14)
        cleared = self.adapter.exchange(self.request("clear"))
        self.assertEqual(cleared.snapshot.breakpoints, ())
        self.assertEqual(cleared.checked_before.breakpoints[0].id, 17)

    def test_echo_is_never_accepted_as_ack(self):
        self.sender.hook = lambda result, bridge, lines: lines.__setitem__(1, ">>> .echo "+result["Ack"])
        with self.assertRaisesRegex(model.Refusal, "standalone"):
            self.adapter.exchange(self.request())
        self.assertTrue(self.adapter.pending)

    def test_bridge_command_echo_is_never_receipt(self):
        self.sender.hook = lambda result, bridge, lines: lines.__setitem__(0, ">>> "+lines[0])
        with self.assertRaisesRegex(model.Refusal, "anchored"):
            self.adapter.exchange(self.request())

    def test_foreign_nonce_fails_closed(self):
        self.sender.hook = lambda result, bridge, lines: bridge.__setitem__("request_nonce", "0"*32)
        with self.assertRaisesRegex(model.Refusal, "identity"):
            self.adapter.exchange(self.request())
        self.assertTrue(self.adapter.pending)

    def test_sender_consumed_false_fails_closed(self):
        self.sender.hook = lambda result, bridge, lines: result.__setitem__("Consumed", False)
        with self.assertRaisesRegex(model.Refusal, "synchronous"):
            self.adapter.exchange(self.request())

    def test_same_raw_file_generation_required(self):
        def bad(result, bridge, lines):
            result["LogPos"] = result["LogPos"].replace("1:", "2:", 1)
        self.sender.hook = bad
        with self.assertRaisesRegex(model.Refusal, "cursor"):
            self.adapter.exchange(self.request())

    def test_raw_generation_rechecked_after_probe(self):
        def bad(result, bridge, lines):
            self.sender.log.with_name("out.gen").write_text("2", encoding="utf-8")
        self.sender.hook = bad
        with self.assertRaisesRegex(model.Refusal, "generation changed"):
            self.adapter.exchange(self.request())

    def test_boot_change_fails_before_send(self):
        request = self.request()
        self.sender.boot = 2
        with self.assertRaisesRegex(model.Refusal, "identity changed"):
            self.adapter.exchange(request)
        self.assertEqual(self.sender.calls, [])

    def test_pending_keeps_readonly_poll_but_prevents_dispatch(self):
        request = self.request()
        self.adapter.pending = True
        self.assertTrue(self.adapter.poll_state()["pending"])
        with self.assertRaisesRegex(model.Refusal, "unresolved"):
            self.adapter.exchange(request)
        self.assertEqual(self.sender.calls, [])

    def test_consumed_claim_from_bridge_is_rejected(self):
        bp = asdict(self.request().breakpoint)
        def bad(result, bridge, lines):
            bridge["after"]["consumed"] = [bp]
        self.sender.hook = bad
        with self.assertRaisesRegex(model.Refusal, "consumption"):
            self.adapter.exchange(self.request())

    def test_duplicate_and_nonfinite_json_fail(self):
        for text in ('{"x":1,"x":2}', '{"x":NaN}'):
            with self.assertRaises(model.Refusal):
                strict_json(text)

    def test_module_incarnation_is_native_event_token(self):
        self.assertEqual(self.adapter.identity.module_incarnation, "e12345")
        self.sender.facts_extra["module_incarnation"] = "e12346"
        with self.assertRaisesRegex(model.Refusal, "epoch changed"):
            self.adapter.exchange(self.request())

    def test_module_epoch_without_tracker_verification_refuses(self):
        self.sender.facts_extra["module_epoch_verified"] = False
        with self.assertRaisesRegex(model.Refusal, "incarnation unverified"):
            self.adapter.exchange(self.request())

    def prepare_consumed(self, marker=True):
        self.adapter.configure_deadline(190, 160)
        self.adapter.exchange(self.request("install"))
        self.sender.bp = None
        self.sender.pc = self.pins.module_base+model.TIMEOUT_RVA
        self.sender.facts_extra.update(hit_confirmed=True, hit_owner="a"*32, w23=0x102)
        if marker:
            with self.sender.log.open("a", encoding="utf-8") as handle:
                handle.write("[HFI-TIMEOUT-STOP:"+"a"*32+"]\n")

    def test_consumed_requires_native_hit_and_exact_raw_marker(self):
        self.prepare_consumed()
        receipt = self.adapter.exchange(self.request())
        self.assertEqual(receipt.snapshot.consumed, (self.request().breakpoint,))
        self.assertTrue(self.adapter.poll_state()["hit"])

    def test_absence_with_marker_but_no_native_hit_is_not_consumed(self):
        self.prepare_consumed()
        self.sender.facts_extra["hit_confirmed"] = False
        self.assertEqual(self.adapter.exchange(self.request()).snapshot.consumed, ())

    def test_prompt_prefixed_hit_requires_exact_unique_output(self):
        self.prepare_consumed(marker=False)
        marker = '[HFI-TIMEOUT-STOP:'+'a'*32+']'
        with self.sender.log.open('a', encoding='utf-8') as handle:
            handle.write('7: kd> '+marker+'\n')
        self.assertEqual(len(self.adapter.exchange(self.request()).snapshot.consumed), 1)
        with self.sender.log.open('a', encoding='utf-8') as handle:
            handle.write('kd> '+marker+'\n')
        with self.assertRaisesRegex(model.Refusal, 'hit marker'):
            self.adapter.exchange(self.request())

    def test_echoed_marker_does_not_prove_consumption(self):
        self.prepare_consumed(marker=False)
        with self.sender.log.open("a", encoding="utf-8") as handle:
            handle.write(">>> .echo [HFI-TIMEOUT-STOP:"+"a"*32+"]\n")
        with self.assertRaisesRegex(model.Refusal, "hit marker"):
            self.adapter.exchange(self.request())

    def test_wrong_sequence_is_not_consumed(self):
        self.prepare_consumed()
        self.sender.facts_extra["w23"] = 102  # Decimal 102 is not STATUS_TIMEOUT (0x102).
        self.assertEqual(self.adapter.exchange(self.request()).snapshot.consumed, ())

    def test_cleanup_context_and_inspect_share_one_budget(self):
        self.adapter.configure_deadline(190, 160)
        self.adapter.exchange(self.request("install"))
        self.sender.calls.clear()
        original = self.sender.probe
        def slow_probe(timeout=4):
            self.clock.value += 1.5
            return original(timeout)
        self.sender.probe = slow_probe
        self.adapter.begin_cleanup(timeout=8)
        self.adapter.exchange(self.request("inspect"))
        with self.assertRaisesRegex(model.Refusal, "budget|exhausted"):
            self.adapter.exchange(self.request("clear"))
        self.assertEqual(len(self.sender.calls), 1)
        self.assertIn(" inspect ", self.sender.calls[0])
        self.assertIsNotNone(self.sender.bp)
        self.adapter.end_cleanup()

    def test_late_cleanup_uses_five_seconds_without_resetting_deadline(self):
        self.adapter.resume_deadline(99, self.adapter.clock_source)
        self.adapter.begin_cleanup(timeout=8)
        self.assertEqual(self.adapter.deadline, 99)
        self.assertEqual(self.adapter._cleanup_cutoff, self.clock.value+5)
        self.clock.value += 4.5
        with self.assertRaisesRegex(model.Refusal, "budget exhausted"):
            self.adapter.context()
        self.adapter.end_cleanup()

    def test_identical_deadline_admission_is_idempotent_without_extension(self):
        self.adapter.configure_deadline(190, 160)
        self.clock.value += 5
        self.adapter.configure_deadline(190, 160)
        self.assertEqual(self.adapter.deadline, 190)
        for deadline, cutoff in ((191, 160), (190, 161), (189, 159)):
            with self.assertRaisesRegex(model.Refusal, "cannot be changed"):
                self.adapter.configure_deadline(deadline, cutoff)

    def test_new_journal_is_exclusive(self):
        with self.assertRaisesRegex(model.Refusal, "exclusive"):
            RealKdAdapter(self.pins, self.path / "journal", execute=True, sender=self.sender)

    def test_probe_script_uses_real_pending_marker(self):
        script = (Path(__file__).parent / "runtime_probe.ps1").read_text()
        self.assertIn("blocked-request.json", script)
        self.assertNotIn("'blocked.json'", script)

    def lifecycle(self, adapter=None):
        adapter = adapter or self.adapter
        context = adapter.context()
        evidence = model.SizeEvidence(True, 4, context.engine_identity, context.kernel_identity,
            "ARM64", "SIMULATED_HOST_RECEIPT_TEST", True, context.engine_sha256, "f"*64,
            "SIMULATED", "execute", "SIMULATED")
        patch.object(model, "ACCEPTED_SIZE_EVIDENCE", (evidence,)).start()
        return RealBreakpointLifecycle(store=model.FileStore(self.path / "ownership.json"), transport=adapter,
            clock=model.EpochClock(lambda: adapter.clock_source, adapter.now), identity=adapter.identity,
            context=adapter.context, evidence=evidence, deadline_seconds=90)

    def test_hfi1r2_unreadable_page_at_verified_entry(self):
        run = Path(__file__).resolve().parents[3] / "runs/hfi1r2"
        pins = json.loads((run/"runtime.json").read_text())
        receipt = json.loads((run/"native-inspect.json").read_text())
        self.assertEqual((receipt["operation"], receipt["mutation"], receipt["hr"]),
                         ("inspect", "none", 0x8007001e))
        output = json.loads((run/"final-breakpoints.json").read_text())["Output"].replace(chr(96), "")
        self.assertIn(f"pc={pins['module_base']+model.ENTRY_RVA:x}", output)
        self.assertIn(f"{pins['module_base']+model.TIMEOUT_RVA:x}  ????????", output)
        snapshot = self.sender.snapshot
        self.sender.snapshot = lambda: dict(snapshot(), timeout_opcode=None)
        self.adapter.configure_deadline(190, 160)
        lifecycle = self.lifecycle()
        self.assertEqual(lifecycle.install().status, "INSTALLED")
        self.adapter.begin_cleanup(timeout=8)
        self.assertEqual(lifecycle.cleanup().status, "CLEARED")

    def test_real_lifecycle_persists_mode_and_cleans_exact_owned_object(self):
        self.adapter.configure_deadline(190, 160)
        lifecycle = self.lifecycle()
        result = lifecycle.install()
        self.assertEqual(result.status, "INSTALLED", result.reason)
        record = lifecycle.store.read()
        self.assertEqual(record["mode"], REAL_MODE)
        self.assertEqual(record["identity"]["module_incarnation"], "e12345")
        self.assertIn("real_event_baseline", record)
        self.adapter.begin_cleanup(timeout=8)
        result = lifecycle.cleanup()
        self.adapter.end_cleanup()
        self.assertEqual(result.status, "CLEARED", result.reason)
        self.assertEqual(lifecycle.store.read()["state"], "cleared")

    def test_baseline_write_failure_still_allows_exact_owned_cleanup(self):
        self.adapter.configure_deadline(190, 160)
        lifecycle = self.lifecycle()
        update = lifecycle.store.update
        def fail_event_baseline(record):
            if "real_event_baseline" in record:
                raise OSError("simulated baseline write failure")
            update(record)
        with patch.object(lifecycle.store, "update", side_effect=fail_event_baseline):
            result = lifecycle.install()
        self.assertEqual(result.status, "HOLD")
        self.assertEqual(lifecycle.store.read()["state"], "installed")
        self.assertFalse(self.adapter.pending)
        self.adapter.begin_cleanup(timeout=8)
        result = lifecycle.cleanup()
        self.adapter.end_cleanup()
        self.assertEqual(result.status, "CLEARED", result.reason)

    def test_fresh_adapter_restores_owned_event_baseline_for_consumed_cleanup(self):
        self.adapter.configure_deadline(190, 160)
        lifecycle = self.lifecycle()
        self.assertEqual(lifecycle.install().status, "INSTALLED")
        owner = lifecycle.store.read()["owner"]
        self.sender.bp = None
        self.sender.pc = self.pins.module_base+model.TIMEOUT_RVA
        self.sender.facts_extra.update(hit_confirmed=True, hit_owner=owner, w23=0x102)
        with self.sender.log.open("a", encoding="utf-8") as handle:
            handle.write(f"[HFI-TIMEOUT-STOP:{owner}]\n")
        fresh = RealKdAdapter(self.pins, self.path / "journal-cleanup", execute=True,
                              sender=self.sender, now=self.clock.now, tick_ms=lambda: 100000)
        fresh.resume_deadline(lifecycle.store.read()["deadline"], fresh.clock_source)
        fresh.begin_cleanup(timeout=8)
        restored = self.lifecycle(fresh)
        result = restored.cleanup()
        fresh.end_cleanup()
        self.assertEqual(result.status, "CONSUMED", result.reason)
        self.assertEqual(restored.store.read()["state"], "consumed")

    def test_full_cli_control_preserves_preconstruction_deadline(self):
        import adapter_cli
        import deadline
        context = self.adapter.context()
        evidence = model.SizeEvidence(True, 4, context.engine_identity, context.kernel_identity,
            "ARM64", "SIMULATED_CLI_TEST", True, context.engine_sha256, "f"*64,
            "SIMULATED", "execute", "SIMULATED")
        manifest = self.path / "manifest.json"
        manifest.write_text(json.dumps(asdict(self.pins)), encoding="utf-8")
        actual_run_control = deadline.run_control
        def advance(delay):
            self.clock.value += max(delay, 10)
        def control(controller, adapter, **kwargs):
            return actual_run_control(controller, adapter, sleep=advance, **kwargs)
        output = io.StringIO()
        with patch.object(adapter_cli, "RealKdAdapter", return_value=self.adapter), \
             patch.object(model, "ACCEPTED_SIZE_EVIDENCE", (evidence,)), \
             patch.object(model, "ENGINE_SIZE4_EVIDENCE", evidence), \
             patch.object(deadline, "run_control", side_effect=control), redirect_stdout(output):
            exit_code = adapter_cli.main(["control", "--execute", "--manifest", str(manifest),
                "--journal-dir", str(self.path / "cli-journal"), "--ownership-record", str(self.path / "cli-owner.json")])
        result = json.loads(output.getvalue())
        self.assertEqual(exit_code, 0, result)
        self.assertEqual(result["status"], "WAIT_RESUME_TIMEOUT_CLEANED")
        self.assertTrue(result["deadline_met"])


if __name__ == "__main__":
    unittest.main()
