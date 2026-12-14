# Native typed DbgEng bridge — local preparation only

`hfi_bridge.dll` is an x64 WinDbg extension with the real exported entry point
`HRESULT CALLBACK hfi(PDEBUG_CLIENT4, PCSTR)`. It implements one synchronous
typed `inspect`, `install`, or `clear` operation per invocation. It never calls
`Execute`, `SetExecutionStatus`, attach/connect APIs, or a continuation API.
There is no worker or background sender. No live KD process or device was used
to build or test this directory.

Build and run the bounded offline checks from this directory:

```powershell
./build.ps1
```

The script uses the already installed local MSYS2 x64 GCC 16.2 compiler and
mingw-w64 `dbgeng.h`. C++ and threading support libraries are linked statically;
the DLL imports only Windows kernel and UCRT system libraries. All source builds
use `-Wall -Wextra -Werror`. No compiler or package is downloaded.

## Wire contract

The extension command name is `!hfi_bridge.hfi`. Its arguments contain the
operation followed by **exactly these twelve** space-separated tokens, in any
order:

```text
inspect version=1 req=<32lowerhex> owner=<32lowerhex> base=<hex> entry=<hex> timestamp=672239f0 imagesize=35b000 session=<lowerhex> boot=<lowerhex> maxms=<hex> deadline=<hex> epoch=0
```

All numbers are unprefixed lowercase hexadecimal. `session` and `boot` have
1–128 hex characters. `base` must be an aligned kernel address; `entry` must be
`base+0x1335f0`. `maxms` is 1–5000 milliseconds. `deadline` is an absolute Windows
`GetTickCount64()` value. The host maps its monotonic deadline to that clock
conservatively, reserving at least 32 milliseconds for tick granularity. Queue
delay consumes the absolute deadline. Native checks it before AddBreakpoint,
immediately before enabling or removing the exact object, and after completion.
A synchronous engine call cannot be cancelled safely: the host must enforce its
own outer deadline and treat a late or missing result as HOLD.

The first `inspect epoch=0` establishes the native callback observation epoch.
Its `facts.module_incarnation` is a 48-character hex token. Subsequent inspection,
installation, and cleanup requests bind that token as `epoch=<token>`. Mutations
with `epoch=0` refuse. The host must independently verify and pin the exact engine
and bridge files, signed driver file bytes, KD process/start, harness process/start,
boot identity, exclusive sender, stopped state, and request journal. `session` and
`boot` are host assertions echoed in the response; they are not discoveries made
by the extension.

One call emits one line prefixed `HFI_BRIDGE_JSON:` followed by JSON with schema
`hfi-kd-bridge-v1`. It contains `request_nonce`, `operation`, `owner`, host assertion
echoes, `ok`, `mutation`, `before`, `after`, `facts`, `error`, and unsigned `hr`.
`mutation` is `none`, `installed`, `cleared`, or `partial`. Snapshot fields and raw
breakpoint fields match `hfi-breakpoint-local/lifecycle.py`. `consumed` is always
empty: the host must establish consumption using the independent evidence below.
Refusal is a successful command transport with `ok:false`; callers must inspect
the JSON, not just the HRESULT returned by the extension entry point.

## Typed checks and mutation

Every complete capture verifies `DEBUG_STATUS_BREAK`, actual and effective ARM64,
and a live remote kernel debuggee (class 1, qualifier 0). It reads current module
base, timestamp, size, and names via `IDebugSymbols`, and separately reads DOS/PE
headers and the exact timeout opcode using `ReadVirtual`. Missing or unmapped
memory refuses. The target timestamp, ARM64 PE machine, SizeOfImage, entry RVA,
runtime module name and image basename must agree with the fixed signed p1x
metadata. This is a runtime metadata/opcode check, not a hash of relocated target
memory or independent verification of the host's signed-file assertion.

Inventory uses `GetId`, `GetType`, `GetFlags`, `GetOffset`, `GetDataParameters`,
and `GetCommand`. Unknown types/flags, missing parameters, deferred breakpoints,
duplicate IDs, truncated commands, more than 256 objects, and contradictory ARM64
execution slot counts refuse. The bridge admits at most two enabled execution
data breakpoints. It compares the full inventory and context again immediately
before mutation and compares every foreign object after mutation.

Installation additionally requires the exact entry PC, vacant ID17, and one free
execution slot. It creates DATA/ARM64 ID17 disabled, sets flags `0x10`, timeout
offset, Size4/access4, and the exact stop-only command:

```text
.echo [HFI-TIMEOUT-STOP:<32lowerhexowner>]; r pc
```

It reads every field back while disabled, checks context/epoch/deadline again,
and adds ENABLED **last**. Successful flags are exactly `0x14`. Cleanup accepts
only the exact owned ID17, parameters, offset, flags, and command. It never
executes a wildcard clear or removes a replacement. Any partial failure remains
HOLD: partially configured or even fully configured disabled flags `0x10`
objects are deliberately not eligible for automatic cleanup by this protocol.

## Event observation

The extension creates a private `IDebugClient` on the existing CLI thread and
registers its own event callback there. It never replaces the original client's
callbacks. Each invocation checks the owner thread and retained private callback
registration. The callback object and DLL code are pinned until KD exits;
extension uninitialization invalidates the observer and, on its owner thread,
removes only its private registration. Reload after uninitialization refuses;
the process-lifetime observer is not silently reset.

The native observation token combines a process/thread/QPC source and an event
counter. Matching module load/unload events and every session-status event advance
the counter and invalidate armed/hit state. Host session/boot/base changes refuse.
`module_epoch_verified:true` means this private observer is registered and still
bound to its original owner thread and assertions. It identifies the observation
interval beginning at bootstrap; it does not recover module history before the
observer was registered. The exact engine's same-thread callback delivery was
verified offline; physical module unload/reload on an ARM64 kernel was not tested.

All event handlers return `DEBUG_STATUS_NO_CHANGE`. A breakpoint callback caches
`hit_confirmed:true` and `hit_owner` only for the exact armed typed ID17 object,
current PC at the timeout offset, and typed `x23` low 32 bits equal to
`STATUS_TIMEOUT`, **0x102 (258 decimal)**. Decimal 102 is rejected. The host still
requires the owned marker anchored after the successful installation cursor,
current PC/status corroboration, and ID17 absence before constructing a consumed
receipt. An absent object by itself is HOLD. Callback caching emits no output.

## Local evidence and remaining limits

* `core-results.txt`: 30 C++ fake-engine cases exercise exact install/clear,
  rechecks, foreign changes, partial failures, deadlines, epoch changes, strict
  wire parsing, and exact hit policy including the hex/decimal status distinction.
* `callback-results.txt`: the exact local engine delivers SessionStatus and
  Exception to the private client on the original WaitForEvent thread. Production
  LoadModule/UnloadModule/SessionStatus handlers are directly exercised for epoch
  invalidation. The invented dump does not emit a real initial LoadModule event.
* `entrypoint-results.txt`: the real built DLL entry point is invoked on a newly
  created engine with only the repository's invented ARM64 user dump. It emits
  one tagged refusal for the live-kernel precondition; breakpoint count stays 0.

The fake tests do not prove physical breakpoint programming, actual one-shot
removal timing, kernel hit callback field ordering, target memory accessibility,
or end-to-end CLI transport. The user dump deliberately cannot pass the native
live-kernel mutation precondition. No breakpoint was enabled in a real debugger
engine during these native tests. Live execution remains outside this preparation.

Primary API contracts used for the private observer:
[client objects](https://learn.microsoft.com/en-us/windows-hardware/drivers/debugger/client-objects),
[CreateClient thread affinity and exception](https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/dbgeng/nf-dbgeng-idebugclient-createclient),
and [same-session-thread callback delivery](https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/dbgeng/nf-dbgeng-idebugclient-dispatchcallbacks).
