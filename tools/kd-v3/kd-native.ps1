# kd-native.ps1 - Win32 helpers for the v3 kd harness (PS 5.1, ASCII only).
Add-Type -TypeDefinition @'
using System;
using System.IO;
using System.Text;
using System.Threading;
using System.Collections.Concurrent;
using System.Runtime.InteropServices;
using Microsoft.Win32.SafeHandles;

public static class KdNative
{
    [DllImport("kernel32.dll", SetLastError = true, CharSet = CharSet.Unicode)]
    public static extern bool CreateProcess(
        string lpApplicationName,
        StringBuilder lpCommandLine,
        ref SECURITY_ATTRIBUTES lpProcessAttributes,
        ref SECURITY_ATTRIBUTES lpThreadAttributes,
        bool bInheritHandles,
        uint dwCreationFlags,
        IntPtr lpEnvironment,
        string lpCurrentDirectory,
        ref STARTUPINFO lpStartupInfo,
        out PROCESS_INFORMATION lpProcessInformation);

    [DllImport("kernel32.dll", SetLastError = true)]
    public static extern bool CreatePipe(out IntPtr hReadPipe, out IntPtr hWritePipe, ref SECURITY_ATTRIBUTES lpPipeAttributes, uint nSize);

    [DllImport("kernel32.dll", SetLastError = true)]
    public static extern bool SetHandleInformation(IntPtr hObject, uint dwMask, uint dwFlags);

    [DllImport("kernel32.dll", SetLastError = true)]
    public static extern bool CloseHandle(IntPtr hObject);

    [DllImport("kernel32.dll", SetLastError = true)]
    public static extern bool GetExitCodeProcess(IntPtr hProcess, out uint lpExitCode);

    [DllImport("kernel32.dll", SetLastError = true)]
    public static extern bool TerminateProcess(IntPtr hProcess, uint uExitCode);

    [DllImport("kernel32.dll")]
    public static extern bool FreeConsole();

    [DllImport("kernel32.dll", SetLastError = true)]
    public static extern bool AttachConsole(uint dwProcessId);

    [DllImport("kernel32.dll", SetLastError = true)]
    public static extern bool GenerateConsoleCtrlEvent(uint dwCtrlEvent, uint dwProcessGroupId);

    [DllImport("kernel32.dll", SetLastError = true)]
    public static extern bool SetConsoleCtrlHandler(HandlerRoutine handler, bool add);

    public delegate bool HandlerRoutine(uint ctrlType);

    [DllImport("kernel32.dll")]
    public static extern IntPtr GetConsoleWindow();

    [DllImport("user32.dll")]
    public static extern bool IsWindowVisible(IntPtr hWnd);

    [DllImport("user32.dll")]
    public static extern bool ShowWindow(IntPtr hWnd, int nCmdShow);

    public const uint CREATE_NEW_CONSOLE = 0x00000010;
    public const uint CREATE_NEW_PROCESS_GROUP = 0x00000200;
    public const uint CREATE_NO_WINDOW = 0x08000000;
    public const uint STARTF_USESTDHANDLES = 0x00000100;
    public const uint STARTF_USESHOWWINDOW = 0x00000001;
    public const ushort SW_HIDE = 0;
    public const ushort SW_SHOW = 1;
    public const uint HANDLE_FLAG_INHERIT = 0x00000001;
    public const uint CTRL_BREAK_EVENT = 1;
    public const uint STILL_ACTIVE = 259;

    [StructLayout(LayoutKind.Sequential)]
    public struct SECURITY_ATTRIBUTES
    {
        public uint nLength;
        public IntPtr lpSecurityDescriptor;
        public int bInheritHandle;
    }

    [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)]
    public struct STARTUPINFO
    {
        public uint cb;
        public string lpReserved;
        public string lpDesktop;
        public string lpTitle;
        public uint dwX;
        public uint dwY;
        public uint dwXSize;
        public uint dwYSize;
        public uint dwXCountChars;
        public uint dwYCountChars;
        public uint dwFillAttribute;
        public uint dwFlags;
        public ushort wShowWindow;
        public ushort cbReserved2;
        public IntPtr lpReserved2;
        public IntPtr hStdInput;
        public IntPtr hStdOutput;
        public IntPtr hStdError;
    }

    [StructLayout(LayoutKind.Sequential)]
    public struct PROCESS_INFORMATION
    {
        public IntPtr hProcess;
        public IntPtr hThread;
        public uint dwProcessId;
        public uint dwThreadId;
    }
    public class KdProcess : IDisposable
    {
        private FileStream stdin;
        private FileStream stdout;
        private Thread outThread;
        private ConcurrentQueue<string> output = new ConcurrentQueue<string>();
        private IntPtr processHandle;
        private uint pid;
        private bool disposed;
        public bool HasExited;
        public int ExitCode;

        public uint Pid { get { return pid; } }
        public IntPtr ProcessHandle { get { return processHandle; } }

        public static KdProcess Start(string exePath, string args, string workingDir, bool newConsole, bool hidden)
        {
            SECURITY_ATTRIBUTES noInherit = new SECURITY_ATTRIBUTES();
            noInherit.nLength = (uint)Marshal.SizeOf(typeof(SECURITY_ATTRIBUTES));
            noInherit.lpSecurityDescriptor = IntPtr.Zero;
            noInherit.bInheritHandle = 0;

            IntPtr hChildInRead, hParentInWrite;
            if (!CreatePipe(out hChildInRead, out hParentInWrite, ref noInherit, 0))
                throw new System.ComponentModel.Win32Exception(Marshal.GetLastWin32Error(), "CreatePipe(stdin) failed");
            SetHandleInformation(hChildInRead, HANDLE_FLAG_INHERIT, HANDLE_FLAG_INHERIT);

            IntPtr hParentOutRead, hChildOutWrite;
            if (!CreatePipe(out hParentOutRead, out hChildOutWrite, ref noInherit, 0))
                throw new System.ComponentModel.Win32Exception(Marshal.GetLastWin32Error(), "CreatePipe(stdout) failed");
            SetHandleInformation(hChildOutWrite, HANDLE_FLAG_INHERIT, HANDLE_FLAG_INHERIT);

            uint flags = newConsole ? (CREATE_NEW_CONSOLE | CREATE_NEW_PROCESS_GROUP) : CREATE_NO_WINDOW;

            STARTUPINFO si = new STARTUPINFO();
            si.cb = (uint)Marshal.SizeOf(typeof(STARTUPINFO));
            si.lpTitle = "kd-harness-v3";
            si.dwFlags = STARTF_USESTDHANDLES | STARTF_USESHOWWINDOW;
            si.wShowWindow = hidden ? SW_HIDE : SW_SHOW;
            si.hStdInput = hChildInRead;
            si.hStdOutput = hChildOutWrite;
            si.hStdError = hChildOutWrite;

            PROCESS_INFORMATION pi;
            string cmdLine = "\"" + exePath + "\"" + (string.IsNullOrEmpty(args) ? "" : " " + args);
            bool ok = CreateProcess(null, new StringBuilder(cmdLine), ref noInherit, ref noInherit, true, flags, IntPtr.Zero, workingDir, ref si, out pi);
            if (!ok)
            {
                int err = Marshal.GetLastWin32Error();
                CloseHandle(hChildInRead); CloseHandle(hParentInWrite);
                CloseHandle(hParentOutRead); CloseHandle(hChildOutWrite);
                throw new System.ComponentModel.Win32Exception(err, "CreateProcess failed");
            }
            CloseHandle(hChildInRead);
            CloseHandle(hChildOutWrite);

            KdProcess p = new KdProcess();
            p.processHandle = pi.hProcess;
            p.pid = pi.dwProcessId;
            p.stdin = new FileStream(new SafeFileHandle(hParentInWrite, true), FileAccess.Write);
            p.stdout = new FileStream(new SafeFileHandle(hParentOutRead, true), FileAccess.Read);
            p.outThread = new Thread(p.ReaderLoop);
            p.outThread.IsBackground = true;
            p.outThread.Start();
            return p;
        }

        private void ReaderLoop()
        {
            byte[] buf = new byte[4096];
            try
            {
                while (true)
                {
                    int n = stdout.Read(buf, 0, buf.Length);
                    if (n <= 0) break;
                    output.Enqueue(Encoding.UTF8.GetString(buf, 0, n));
                }
            }
            catch { }
        }

        public void WriteLine(string text)
        {
            byte[] bytes = Encoding.UTF8.GetBytes(text + "\r\n");
            stdin.Write(bytes, 0, bytes.Length);
            stdin.Flush();
        }

        public bool TryDequeue(out string chunk) { return output.TryDequeue(out chunk); }

        public bool IsAlive()
        {
            if (HasExited) return false;
            uint code;
            if (GetExitCodeProcess(processHandle, out code))
            {
                if (code != STILL_ACTIVE) { HasExited = true; ExitCode = (int)code; return false; }
                return true;
            }
            return false;
        }

        public void Kill()
        {
            try { TerminateProcess(processHandle, 1); } catch { }
        }

        public void Dispose()
        {
            if (disposed) return;
            disposed = true;
            try { stdin.Dispose(); } catch { }
            try { stdout.Dispose(); } catch { }
            try { if (!HasExited) TerminateProcess(processHandle, 1); } catch { }
            try { CloseHandle(processHandle); } catch { }
        }
    }
}
'@
