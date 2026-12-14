using System;
using System.Diagnostics;
using System.IO;
using System.Runtime.InteropServices;

class Fo2Threads {
    [StructLayout(LayoutKind.Sequential)]
    struct FLOATING_SAVE_AREA {
        public uint ControlWord, StatusWord, TagWord, ErrorOffset, ErrorSelector, DataOffset, DataSelector;
        [MarshalAs(UnmanagedType.ByValArray, SizeConst = 80)] public byte[] RegisterArea;
        public uint Cr0NpxState;
    }

    [StructLayout(LayoutKind.Sequential)]
    struct CONTEXT86 {
        public uint ContextFlags;
        public uint Dr0, Dr1, Dr2, Dr3, Dr6, Dr7;
        public FLOATING_SAVE_AREA FloatSave;
        public uint SegGs, SegFs, SegEs, SegDs;
        public uint Edi, Esi, Ebx, Edx, Ecx, Eax;
        public uint Ebp, Eip, SegCs, EFlags, Esp, SegSs;
        [MarshalAs(UnmanagedType.ByValArray, SizeConst = 512)] public byte[] ExtendedRegisters;
    }

    [DllImport("kernel32.dll")] static extern IntPtr OpenProcess(uint access, bool inherit, int pid);
    [DllImport("kernel32.dll")] static extern IntPtr OpenThread(uint access, bool inherit, uint tid);
    [DllImport("kernel32.dll")] static extern uint SuspendThread(IntPtr hThread);
    [DllImport("kernel32.dll")] static extern uint ResumeThread(IntPtr hThread);
    [DllImport("kernel32.dll")] static extern bool GetThreadContext(IntPtr hThread, ref CONTEXT86 ctx);
    [DllImport("kernel32.dll")] static extern bool ReadProcessMemory(IntPtr hProc, IntPtr addr, byte[] buf, int size, out int read);
    [DllImport("kernel32.dll")] static extern bool CloseHandle(IntPtr h);
    [DllImport("dbghelp.dll", SetLastError = true)]
    static extern bool MiniDumpWriteDump(IntPtr hProcess, int ProcessId, IntPtr hFile, int DumpType, IntPtr ExceptionParam, IntPtr UserStreamParam, IntPtr CallbackParam);

    static string ResolveAddr(ProcessModuleCollection mods, uint addr) {
        foreach (ProcessModule m in mods) {
            uint b = (uint)m.BaseAddress.ToInt64();
            uint e = b + (uint)m.ModuleMemorySize;
            if (addr >= b && addr < e) {
                return string.Format("{0}+0x{1:X}", m.ModuleName, addr - b);
            }
        }
        return null;
    }

    static void Main(string[] args) {
        var procs = Process.GetProcessesByName("FlatOut2");
        if (procs.Length == 0) { Console.WriteLine("FlatOut2 not running"); return; }
        var p = procs[0];
        IntPtr hProc = OpenProcess(0x001F0FFF, false, p.Id);
        if (hProc == IntPtr.Zero) { Console.WriteLine("OpenProcess failed"); return; }

        if (args.Length > 0 && args[0] == "--dump") {
            using (var fs = File.Create(@"C:\elish\fo2_hang.dmp")) {
                bool ok = MiniDumpWriteDump(hProc, p.Id, fs.SafeFileHandle.DangerousGetHandle(), 0 /* MiniDumpNormal */, IntPtr.Zero, IntPtr.Zero, IntPtr.Zero);
                Console.WriteLine("MiniDumpWriteDump=" + ok);
            }
        }

        var mods = p.Modules;
        foreach (ProcessThread t in p.Threads) {
            IntPtr hTh = OpenThread(0x001A, false, (uint)t.Id); // SUSPEND_RESUME | GET_CONTEXT
            if (hTh == IntPtr.Zero) continue;
            SuspendThread(hTh);
            CONTEXT86 ctx = new CONTEXT86();
            ctx.ContextFlags = 0x10007; // CONTEXT_FULL
            bool got = GetThreadContext(hTh, ref ctx);
            Console.WriteLine("TID={0} State={1} Wait={2} CPU={3:F2}s got={4}", t.Id, t.ThreadState, t.WaitReason, t.TotalProcessorTime.TotalSeconds, got);
            if (got) {
                Console.WriteLine("  EIP=0x{0:X8} ({1}) ESP=0x{2:X8} EBP=0x{3:X8}", ctx.Eip, ResolveAddr(mods, ctx.Eip) ?? "?", ctx.Esp, ctx.Ebp);
                // Scan stack (up to 1KB) for module return addresses
                byte[] stk = new byte[1024];
                int r;
                if (ReadProcessMemory(hProc, new IntPtr(ctx.Esp), stk, stk.Length, out r)) {
                    int hits = 0;
                    for (int i = 0; i + 4 <= r && hits < 16; i += 4) {
                        uint val = BitConverter.ToUInt32(stk, i);
                        string sym = ResolveAddr(mods, val);
                        if (sym != null) {
                            Console.WriteLine("  [ESP+0x{0:X3}] 0x{1:X8} -> {2}", i, val, sym);
                            hits++;
                        }
                    }
                }
            }
            ResumeThread(hTh);
            CloseHandle(hTh);
        }
        CloseHandle(hProc);
    }
}
