$ErrorActionPreference = 'Continue'

$code = @"
using System;
using System.Runtime.InteropServices;
using System.Collections.Generic;

public class CpuTopology {
    public const int RelationProcessorCore = 0;

    [StructLayout(LayoutKind.Sequential)]
    public struct GROUP_AFFINITY {
        public UIntPtr Mask;
        public ushort Group;
        [MarshalAs(UnmanagedType.ByValArray, SizeConst = 3)]
        public ushort[] Reserved;
    }

    [DllImport("kernel32.dll", SetLastError = true)]
    public static extern bool GetLogicalProcessorInformationEx(
        int RelationshipType,
        IntPtr Buffer,
        ref int ReturnedLength
    );

    public static void Dump() {
        int length = 0;
        GetLogicalProcessorInformationEx(RelationProcessorCore, IntPtr.Zero, ref length);
        if (length == 0) {
            Console.WriteLine("Failed to get length");
            return;
        }

        IntPtr ptr = Marshal.AllocHGlobal(length);
        try {
            if (!GetLogicalProcessorInformationEx(RelationProcessorCore, ptr, ref length)) {
                Console.WriteLine("Call failed: " + Marshal.GetLastWin32Error());
                return;
            }

            IntPtr cur = ptr;
            IntPtr end = new IntPtr(ptr.ToInt64() + length);
            int coreIdx = 0;

            while (cur.ToInt64() < end.ToInt64()) {
                int rel = Marshal.ReadInt32(cur, 0);
                int size = Marshal.ReadInt32(cur, 4);

                if (rel == RelationProcessorCore) {
                    byte flags = Marshal.ReadByte(cur, 8);
                    byte effClass = Marshal.ReadByte(cur, 9);
                    
                    // Group mask offset is 8 + 1 + 1 + 20 + 2 = 32
                    long mask = Marshal.ReadInt64(cur, 32);
                    Console.WriteLine(string.Format("Core {0}: Mask=0x{1:X2}, EfficiencyClass={2}, Flags=0x{3:X2}", 
                        coreIdx, mask, effClass, flags));
                    coreIdx++;
                }

                if (size == 0) break;
                cur = new IntPtr(cur.ToInt64() + size);
            }
        } finally {
            Marshal.FreeHGlobal(ptr);
        }
    }
}
"@

Add-Type -TypeDefinition $code -Language CSharp
[CpuTopology]::Dump()
