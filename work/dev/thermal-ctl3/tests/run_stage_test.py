# Host-side regression test for StageRaw/StageUpdate.
# Extracts the exact functions from tc2 (before) and tc3 (after) sources,
# compiles them into a freestanding x64 DLL (no CRT), and drives them from Python.
# This is test-only: no kernel headers, no device access, no writes outside the sandbox.
import ctypes
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TC2 = Path(r"C:\elish-pc\work\dev\thermal-ctl2\src\elishtsens.c")
TC3 = ROOT / "src" / "elishtsens.c"
TESTDIR = ROOT / "tests"
CLANG = r"C:\Program Files\LLVM\bin\clang.exe"
LLD = r"C:\Program Files\LLVM\bin\lld-link.exe"

T_MINFREQ = 110000
T_HYST = 5000


def extract_func(path: Path, marker: str) -> str:
    text = path.read_text(encoding="utf-8")
    start = text.index(marker)
    brace = text.index("{", start)
    depth = 0
    for i in range(brace, len(text)):
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                return text[start:i + 1]
    raise RuntimeError(f"unbalanced braces for {marker} in {path}")


def renamed(code: str, prefix: str) -> str:
    code = re.sub(r"\bStageRaw\b", prefix + "_StageRaw", code)
    code = re.sub(r"\bStageUpdate\b", prefix + "_StageUpdate", code)
    return code


old_raw = renamed(extract_func(TC2, "static ULONG StageRaw"), "old")
old_upd = renamed(extract_func(TC2, "static VOID StageUpdate"), "old")
new_raw = renamed(extract_func(TC3, "static ULONG StageRaw"), "new")
new_upd = renamed(extract_func(TC3, "static ULONG StageUpdate"), "new")

C_SRC = f"""
typedef unsigned int ULONG;
typedef int LONG;
typedef void VOID;
#define T_MINFREQ {T_MINFREQ}L
#define T_HYST {T_HYST}L

{old_raw}
{old_upd}
{new_raw}
{new_upd}

__declspec(dllexport)
unsigned sim_old(unsigned st0, int T, int T1, int T2, unsigned n, unsigned *seq)
{{
    ULONG st = st0, pend = 0;
    unsigned i;
    for (i = 0; i < n; i++) {{
        old_StageUpdate(&st, &pend, (LONG)T, (LONG)T1, (LONG)T2);
        if (seq) seq[i] = st;
    }}
    return st;
}}

__declspec(dllexport)
unsigned sim_new(unsigned st0, int T, int T1, int T2, unsigned n, unsigned *seq)
{{
    ULONG st = st0, pend = 0;
    unsigned i;
    for (i = 0; i < n; i++) {{
        new_StageUpdate(&st, &pend, (LONG)T, (LONG)T1, (LONG)T2);
        if (seq) seq[i] = st;
    }}
    return st;
}}

__declspec(dllexport)
unsigned step_old(unsigned st0, unsigned pend0, int T, int T1, int T2,
                  unsigned *outSt, unsigned *outPend)
{{
    ULONG st = st0, pend = pend0;
    old_StageUpdate(&st, &pend, (LONG)T, (LONG)T1, (LONG)T2);
    *outSt = st; *outPend = pend;
    return 0;
}}

__declspec(dllexport)
unsigned step_new(unsigned st0, unsigned pend0, int T, int T1, int T2,
                  unsigned *outSt, unsigned *outPend)
{{
    ULONG st = st0, pend = pend0;
    ULONG raw = new_StageUpdate(&st, &pend, (LONG)T, (LONG)T1, (LONG)T2);
    *outSt = st; *outPend = pend;
    return raw;
}}

__declspec(dllexport)
unsigned raw_old(int T, int T1, int T2) {{ return old_StageRaw((LONG)T, (LONG)T1, (LONG)T2); }}
__declspec(dllexport)
unsigned raw_new(int T, int T1, int T2) {{ return new_StageRaw((LONG)T, (LONG)T1, (LONG)T2); }}
"""

TESTDIR.mkdir(exist_ok=True)
src = TESTDIR / "stage_sim.c"
obj = TESTDIR / "stage_sim.obj"
dll = TESTDIR / "stage_sim.dll"
src.write_text(C_SRC, encoding="utf-8")

cc = subprocess.run([CLANG, "-target", "x86_64-pc-windows-msvc", "-c", "-O2",
                     str(src), "-o", str(obj)], capture_output=True, text=True)
if cc.returncode != 0:
    print(cc.stdout)
    print(cc.stderr)
    sys.exit("clang failed")
ld = subprocess.run([LLD, "/DLL", "/NOENTRY", "/NODEFAULTLIB",
                     f"/OUT:{dll}", f"/EXPORT:sim_old", f"/EXPORT:sim_new",
                     f"/EXPORT:step_old", f"/EXPORT:step_new",
                     f"/EXPORT:raw_old", f"/EXPORT:raw_new", str(obj)],
                    capture_output=True, text=True)
if ld.returncode != 0:
    print(ld.stdout)
    print(ld.stderr)
    sys.exit("lld-link failed")

lib = ctypes.CDLL(str(dll))
U = ctypes.c_uint
I = ctypes.c_int
lib.sim_old.argtypes = [U, I, I, I, U, ctypes.POINTER(U)]
lib.sim_old.restype = U
lib.sim_new.argtypes = [U, I, I, I, U, ctypes.POINTER(U)]
lib.sim_new.restype = U
for fn in (lib.step_old, lib.step_new):
    fn.argtypes = [U, U, I, I, I, ctypes.POINTER(U), ctypes.POINTER(U)]
    fn.restype = U
lib.raw_old.argtypes = [I, I, I]
lib.raw_old.restype = U
lib.raw_new.argtypes = [I, I, I]
lib.raw_new.restype = U

fail = 0


def check(name, got, want):
    global fail
    ok = got == want
    if not ok:
        fail += 1
    print(("PASS " if ok else "FAIL ") + name + f": got={got} want={want}")


def seq(sim, st0, T, T1, T2, n):
    a = (U * n)()
    sim(st0, T, T1, T2, n, a)
    return list(a)


def step(fn, st, pend, T, T1, T2):
    os_, op = U(), U()
    raw = fn(st, pend, T, T1, T2, ctypes.byref(os_), ctypes.byref(op))
    return raw, os_.value, op.value


print("--- root cause: old tc2 at 48 C (big 75/95) ---")
check("old big 48C sequence (9 polls)", seq(lib.sim_old, 0, 48000, 75000, 95000, 9),
      [2, 1, 0, 2, 1, 0, 2, 1, 0])
check("old silver 48C sequence (9 polls)", seq(lib.sim_old, 0, 48000, 85000, 95000, 9),
      [2, 1, 0, 2, 1, 0, 2, 1, 0])
check("old raw at 48C is 0 (phantom is state machine, not raw)", lib.raw_old(48000, 75000, 95000), 0)

print("--- fixed tc3: cold CPU stays at 0 ---")
check("new big 48C 20 polls", seq(lib.sim_new, 0, 48000, 75000, 95000, 20), [0] * 20)
check("new silver 48C 20 polls", seq(lib.sim_new, 0, 48000, 85000, 95000, 20), [0] * 20)

print("--- fixed tc3: thresholds and hysteresis (big) ---")
r, st, p = step(lib.step_new, 0, 0, 76000, 75000, 95000)
check("76000 first pass: raw=1, stage=0, pend=1", (r, st, p), (1, 0, 1))
r, st, p = step(lib.step_new, st, p, 76000, 75000, 95000)
check("76000 second pass: stage=1", (r, st, p), (1, 1, 0))
r, st, p = step(lib.step_new, st, p, 96000, 75000, 95000)
check("96000: jump to 2", (r, st, p), (2, 2, 0))
r, st, p = step(lib.step_new, st, p, 111000, 75000, 95000)
check("111000: jump to 3", (r, st, p), (3, 3, 0))
r, st, p = step(lib.step_new, st, p, 103000, 75000, 95000)
check("103000 (<110000-5000): 3 -> 2", (r, st, p), (2, 2, 0))
r, st, p = step(lib.step_new, st, p, 88000, 75000, 95000)
check("88000 (<95000-5000): 2 -> 1", (r, st, p), (1, 1, 0))
r, st, p = step(lib.step_new, st, p, 68000, 75000, 95000)
check("68000 (<75000-5000): 1 -> 0", (r, st, p), (0, 0, 0))
r, st, p = step(lib.step_new, st, p, 68000, 75000, 95000)
check("68000 again: 0 stays 0", (r, st, p), (0, 0, 0))

print("--- fixed tc3: thresholds and hysteresis (silver 85/95) ---")
r, st, p = step(lib.step_new, 0, 0, 86000, 85000, 95000)
check("86000 first pass: raw=1, stage=0, pend=1", (r, st, p), (1, 0, 1))
r, st, p = step(lib.step_new, st, p, 86000, 85000, 95000)
check("86000 second pass: stage=1", (r, st, p), (1, 1, 0))
r, st, p = step(lib.step_new, st, p, 96000, 85000, 95000)
check("96000: jump to 2", (r, st, p), (2, 2, 0))
r, st, p = step(lib.step_new, st, p, 111000, 85000, 95000)
check("111000: jump to 3", (r, st, p), (3, 3, 0))
r, st, p = step(lib.step_new, st, p, 103000, 85000, 95000)
check("103000 (<110000-5000): 3 -> 2", (r, st, p), (2, 2, 0))
r, st, p = step(lib.step_new, st, p, 88000, 85000, 95000)
check("88000 (<95000-5000): 2 -> 1", (r, st, p), (1, 1, 0))
r, st, p = step(lib.step_new, st, p, 68000, 85000, 95000)
check("68000 (<85000-5000): 1 -> 0", (r, st, p), (0, 0, 0))

print("--- raw boundaries ---")
for T, want in ((74999, 0), (75000, 1), (94999, 1), (95000, 2), (109999, 2), (110000, 3)):
    check(f"big raw({T})", lib.raw_new(T, 75000, 95000), want)
for T, want in ((84999, 0), (85000, 1), (94999, 1), (95000, 2), (109999, 2), (110000, 3)):
    check(f"silver raw({T})", lib.raw_new(T, 85000, 95000), want)

print()
print("RESULT:", "PASS" if fail == 0 else f"FAIL ({fail})")
sys.exit(0 if fail == 0 else 1)
