"""Offline experiment: private callback client + original WaitForEvent.

Fixed invented dump only. No live attach/connect or existing KD access.
"""
from pathlib import Path
import ctypes as C
import hashlib
import json
import os
import sys

ROOT = Path(__file__).resolve().parent
E = ROOT.parent / 'hfi-breakpoint-local/engine-evidence'
sys.path.insert(0, str(E / 'python-libs'))
import comtypes
import comtypes.client
comtypes.client.gen_dir = str(E / 'python-libs/comtypes/gen')
D = comtypes.client.GetModule(str(E / 'dbgeng.tlb'))
for key in ('_NT_SYMBOL_PATH', '_NT_ALT_SYMBOL_PATH', '_NT_DEBUGGER_EXTENSION_PATH'):
    os.environ[key] = ''
directory = os.add_dll_directory(str(E))
dll = C.WinDLL(str(E / 'dbgeng.dll'))
dll.DebugCreate.restype = C.c_long
dll.DebugCreate.argtypes = [C.POINTER(comtypes.GUID), C.POINTER(C.POINTER(D.IDebugClient))]
client = C.POINTER(D.IDebugClient)()
if dll.DebugCreate(C.byref(D.IDebugClient._iid_), C.byref(client)) != 0:
    raise RuntimeError('new local engine failed')
events = []


class Events(comtypes.COMObject):
    _com_interfaces_ = [D.IDebugEventCallbacks]
    def __init__(self, label):
        self.label = label
    def GetInterestMask(self, mask):
        mask[0] = 0x1FFF
        return 0
    def Breakpoint(self, bp):
        events.append([self.label, 'Breakpoint']); return 0
    def Exception(self, exception, first):
        events.append([self.label, 'Exception']); return 0
    def CreateProcess(self, *args):
        events.append([self.label, 'CreateProcess']); return 0
    def LoadModule(self, *args):
        events.append([self.label, 'LoadModule']); return 0
    def UnloadModule(self, *args):
        events.append([self.label, 'UnloadModule']); return 0
    def SessionStatus(self, *args): return 0
    def CreateThread(self, *args): return 0
    def ExitThread(self, *args): return 0
    def ExitProcess(self, *args): return 0
    def SystemError(self, *args): return 0
    def ChangeDebuggeeState(self, *args): return 0
    def ChangeEngineState(self, *args): return 0
    def ChangeSymbolState(self, *args): return 0


original = Events('original')
private = Events('private')
client.SetEventCallbacks(original.QueryInterface(D.IDebugEventCallbacks))
before = C.POINTER(D.IDebugEventCallbacks)()
client.GetEventCallbacks(C.byref(before))
other = C.POINTER(D.IDebugClient)()
client.CreateClient(C.byref(other))
other.SetEventCallbacks(private.QueryInterface(D.IDebugEventCallbacks))
after = C.POINTER(D.IDebugEventCallbacks)()
client.GetEventCallbacks(C.byref(after))
control = client.QueryInterface(D.IDebugControl)
hr_open = client.OpenDumpFile(str(E / 'synthetic-arm64.dmp').encode())
hr_wait = control.WaitForEvent(0, 1000)
result = dict(scope='OFFLINE_SYNTHETIC_DUMP_ONLY', original_callbacks_unchanged=(
    C.cast(before, C.c_void_p).value == C.cast(after, C.c_void_p).value),
    open_dump=hr_open, wait_for_event=hr_wait, events=events,
    engine_sha256=hashlib.sha256((E / 'dbgeng.dll').read_bytes()).hexdigest())
other.SetEventCallbacks(None)
client.SetEventCallbacks(None)
client.EndSession(2)
print(json.dumps(result, indent=2))
