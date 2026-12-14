using System;
using System.Collections.Generic;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.IO;
using System.Runtime.InteropServices;
using System.Windows.Forms;

namespace ElishPad {
    static class Native {
        public const int WS_EX_LAYERED = 0x00080000;
        public const int WS_EX_TOPMOST = 0x00000008;
        public const int WS_EX_NOACTIVATE = 0x08000000;

        public const int WM_TOUCH = 0x0240;
        public const int WM_POINTERDOWN = 0x0246;
        public const int WM_POINTERUPDATE = 0x0245;
        public const int WM_POINTERUP = 0x0247;
        public const int WM_POINTERCAPTURECHANGED = 0x024C;

        public const int TOUCHEVENTF_MOVE = 0x0001;
        public const int TOUCHEVENTF_DOWN = 0x0002;
        public const int TOUCHEVENTF_UP = 0x0004;

        [StructLayout(LayoutKind.Sequential)]
        public struct TOUCHINPUT {
            public int x;
            public int y;
            public IntPtr hSource;
            public uint dwID;
            public uint dwFlags;
            public uint dwMask;
            public uint dwTime;
            public IntPtr dwExtraInfo;
            public uint cxContact;
            public uint cyContact;
        }

        [StructLayout(LayoutKind.Sequential)]
        public struct POINTER_INFO {
            public int pointerType;
            public uint pointerId;
            public uint frameId;
            public int pointerFlags;
            public IntPtr sourceDevice;
            public IntPtr hwndTarget;
            public POINT ptPixelLocation;
            public POINT ptHimetricLocation;
            public POINT ptPixelLocationRaw;
            public POINT ptHimetricLocationRaw;
            public uint dwTime;
            public uint historyCount;
            public int InputData;
            public uint dwKeyStates;
            public ulong PerformanceCount;
            public int ButtonChangeType;
        }

        [StructLayout(LayoutKind.Sequential)]
        public struct POINT { public int X; public int Y; }

        [StructLayout(LayoutKind.Sequential)]
        public struct INPUT {
            public int type;
            public KEYBDINPUT ki;
            public long pad;
        }

        [StructLayout(LayoutKind.Sequential)]
        public struct KEYBDINPUT {
            public ushort wVk;
            public ushort wScan;
            public uint dwFlags;
            public uint time;
            public IntPtr dwExtraInfo;
        }

        [DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
        [DllImport("user32.dll")] public static extern bool EnableMouseInPointer(bool fEnable);
        [DllImport("user32.dll")] public static extern bool RegisterTouchWindow(IntPtr hWnd, uint ulFlags);
        [DllImport("user32.dll")] public static extern bool GetTouchInputInfo(IntPtr hTouchInput, int cInputs, [Out] TOUCHINPUT[] pInputs, int cbSize);
        [DllImport("user32.dll")] public static extern bool CloseTouchInputHandle(IntPtr hTouchInput);
        [DllImport("user32.dll")] public static extern bool GetPointerInfo(uint pointerId, out POINTER_INFO pointerInfo);
        [DllImport("user32.dll")] public static extern bool ScreenToClient(IntPtr hWnd, ref POINT lpPoint);
        [DllImport("user32.dll")] public static extern uint SendInput(uint nInputs, INPUT[] pInputs, int cbSize);
        [DllImport("user32.dll")] public static extern bool SetWindowPos(IntPtr hWnd, IntPtr hWndInsertAfter, int X, int Y, int cx, int cy, uint uFlags);
        [DllImport("user32.dll")] public static extern void keybd_event(byte bVk, byte bScan, uint dwFlags, UIntPtr dwExtraInfo);
        [DllImport("user32.dll")] public static extern IntPtr SetWindowsHookEx(int idHook, LowLevelMouseProc lpfn, IntPtr hMod, uint dwThreadId);
        [DllImport("user32.dll")] public static extern bool UnhookWindowsHookEx(IntPtr hhk);
        [DllImport("user32.dll")] public static extern IntPtr CallNextHookEx(IntPtr hhk, int nCode, IntPtr wParam, IntPtr lParam);
        [DllImport("kernel32.dll")] public static extern IntPtr GetModuleHandle(string lpModuleName);

        public delegate IntPtr LowLevelMouseProc(int nCode, IntPtr wParam, IntPtr lParam);

        [StructLayout(LayoutKind.Sequential)]
        public struct MSLLHOOKSTRUCT {
            public POINT pt;
            public uint mouseData;
            public uint flags;
            public uint time;
            public IntPtr dwExtraInfo;
        }

        public static uint SendKey(ushort vk, ushort scan, bool ext, bool down) {
            uint flags = (ext ? 0x0001u : 0u) | (down ? 0u : 0x0002u);
            keybd_event((byte)vk, (byte)scan, flags, UIntPtr.Zero);
            return 1;
        }
    }

    class PadButton {
        public string Label;
        public RectangleF NormRect;
        public ushort Vk;
        public ushort Scan;
        public bool Ext;
        public Color FillColor;
        public bool IsPressed;
        public HashSet<uint> Pointers = new HashSet<uint>();
        public bool IsCloseButton;

        public Rectangle GetPixelRect(int w, int h) {
            return new Rectangle(
                (int)(NormRect.X * w),
                (int)(NormRect.Y * h),
                (int)(NormRect.Width * w),
                (int)(NormRect.Height * h)
            );
        }
    }

    class OverlayForm : Form {
        private List<PadButton> buttons = new List<PadButton>();
        private Dictionary<uint, PadButton> activePointers = new Dictionary<uint, PadButton>();
        private PadButton mouseButton = null;
        private DateTime mouseDownTime = DateTime.MinValue;
        private readonly Color keyColor = Color.Magenta;
        private Timer topTimer;
        private IntPtr hookId = IntPtr.Zero;
        private Native.LowLevelMouseProc hookProc;
        private PadButton hookButton = null;

        public OverlayForm() {
            FormBorderStyle = FormBorderStyle.None;
            StartPosition = FormStartPosition.Manual;
            ShowInTaskbar = false;
            TopMost = true;
            DoubleBuffered = true;
            BackColor = keyColor;
            TransparencyKey = keyColor;
            Opacity = 0.80;
            Bounds = Screen.PrimaryScreen.Bounds;

            topTimer = new Timer { Interval = 500 };
            topTimer.Tick += (s, e) => {
                if (IsHandleCreated) {
                    Native.SetWindowPos(Handle, new IntPtr(-1), 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0010);
                }
            };
            topTimer.Start();

            // Left side: Steering + Up/Down
            AddBtn("◀", 0.02f, 0.62f, 0.11f, 0.18f, 0x25, 0x4B, true, Color.FromArgb(45, 45, 55));
            AddBtn("▶", 0.14f, 0.62f, 0.11f, 0.18f, 0x27, 0x4D, true, Color.FromArgb(45, 45, 55));
            AddBtn("▲", 0.08f, 0.43f, 0.11f, 0.16f, 0x26, 0x48, true, Color.FromArgb(45, 45, 55));
            AddBtn("▼", 0.08f, 0.82f, 0.11f, 0.15f, 0x28, 0x50, true, Color.FromArgb(45, 45, 55));

            // Top bar: Menu helpers
            AddBtn("ESC",   0.02f, 0.03f, 0.08f, 0.08f, 0x1B, 0x01, false, Color.FromArgb(60, 60, 70));
            AddBtn("ENTER", 0.11f, 0.03f, 0.09f, 0.08f, 0x0D, 0x1C, false, Color.FromArgb(30, 110, 60));
            AddBtn("R",     0.21f, 0.03f, 0.07f, 0.08f, 0x52, 0x13, false, Color.FromArgb(70, 60, 30));
            buttons.Add(new PadButton {
                Label = "✕",
                NormRect = new RectangleF(0.93f, 0.03f, 0.05f, 0.08f),
                FillColor = Color.FromArgb(140, 35, 35),
                IsCloseButton = true
            });

            // Right side: Gas, Brake, Nitro, Handbrake
            AddBtn("НИТРО",  0.74f, 0.56f, 0.11f, 0.16f, 0xA2, 0x1D, false, Color.FromArgb(170, 95, 20));  // LCtrl
            AddBtn("РУЧНИК", 0.74f, 0.75f, 0.11f, 0.18f, 0x20, 0x39, false, Color.FromArgb(140, 40, 40));  // Space
            AddBtn("ТОРМОЗ", 0.86f, 0.75f, 0.12f, 0.18f, 0x28, 0x50, true,  Color.FromArgb(120, 40, 50));  // Down
            AddBtn("ГАЗ",    0.86f, 0.50f, 0.12f, 0.22f, 0x26, 0x48, true,  Color.FromArgb(35, 130, 55));  // Up
        }

        private void AddBtn(string label, float x, float y, float w, float h, ushort vk, ushort scan, bool ext, Color c) {
            buttons.Add(new PadButton {
                Label = label,
                NormRect = new RectangleF(x, y, w, h),
                Vk = vk,
                Scan = scan,
                Ext = ext,
                FillColor = c
            });
        }

        protected override CreateParams CreateParams {
            get {
                var cp = base.CreateParams;
                cp.ExStyle |= Native.WS_EX_LAYERED | Native.WS_EX_TOPMOST | Native.WS_EX_NOACTIVATE;
                return cp;
            }
        }

        protected override bool ShowWithoutActivation { get { return true; } }

        protected override void OnHandleCreated(EventArgs e) {
            base.OnHandleCreated(e);
            hookProc = HookCallback;
            using (var curProc = System.Diagnostics.Process.GetCurrentProcess())
            using (var curMod = curProc.MainModule) {
                hookId = Native.SetWindowsHookEx(14 /* WH_MOUSE_LL */, hookProc, Native.GetModuleHandle(curMod.ModuleName), 0);
                try { File.AppendAllText(@"C:\elish\pad.log", "HOOK=" + hookId + " Size=" + ClientSize + "\r\n"); } catch {}
            }
        }

        protected override void OnFormClosed(FormClosedEventArgs e) {
            if (hookId != IntPtr.Zero) Native.UnhookWindowsHookEx(hookId);
            base.OnFormClosed(e);
        }

        private IntPtr HookCallback(int nCode, IntPtr wParam, IntPtr lParam) {
            if (nCode >= 0) {
                int msg = wParam.ToInt32();
                if (msg == 0x0201 /* WM_LBUTTONDOWN */) {
                    var info = (Native.MSLLHOOKSTRUCT)Marshal.PtrToStructure(lParam, typeof(Native.MSLLHOOKSTRUCT));
                    var pt = new Point(info.pt.X, info.pt.Y);
                    var b = HitTest(pt);
                    try { File.AppendAllText(@"C:\elish\pad.log", string.Format("HOOK_DOWN pt={0} btn={1}\r\n", pt, b != null ? b.Label : "null")); } catch {}
                    if (b != null) {
                        if (b.IsCloseButton) { BeginInvoke((Action)(() => Application.Exit())); return (IntPtr)1; }
                        hookButton = b;
                        if (!b.IsPressed) {
                            b.IsPressed = true;
                            Native.SendKey(b.Vk, b.Scan, b.Ext, true);
                            BeginInvoke((Action)(() => Invalidate()));
                        }
                        return (IntPtr)1;
                    }
                } else if (msg == 0x0202 /* WM_LBUTTONUP */ && hookButton != null) {
                    var b = hookButton;
                    hookButton = null;
                    if (b.IsPressed) {
                        b.IsPressed = false;
                        Native.SendKey(b.Vk, b.Scan, b.Ext, false);
                        BeginInvoke((Action)(() => Invalidate()));
                    }
                    return (IntPtr)1;
                }
            }
            return Native.CallNextHookEx(hookId, nCode, wParam, lParam);
        }

        private PadButton HitTest(Point pt) {
            int w = ClientSize.Width;
            int h = ClientSize.Height;
            foreach (var b in buttons) {
                if (b.GetPixelRect(w, h).Contains(pt)) return b;
            }
            return null;
        }

        private void PressPointer(uint pid, PadButton target) {
            PadButton prev;
            if (activePointers.TryGetValue(pid, out prev)) {
                if (prev == target) return;
                ReleasePointer(pid);
            }
            if (target == null) return;
            if (target.IsCloseButton) { Application.Exit(); return; }
            activePointers[pid] = target;
            bool wasEmpty = target.Pointers.Count == 0;
            target.Pointers.Add(pid);
            if (wasEmpty) {
                target.IsPressed = true;
                Native.SendKey(target.Vk, target.Scan, target.Ext, true);
                Invalidate();
            }
        }

        private void ReleasePointer(uint pid) {
            PadButton prev;
            if (!activePointers.TryGetValue(pid, out prev)) return;
            activePointers.Remove(pid);
            prev.Pointers.Remove(pid);
            if (prev.Pointers.Count == 0 && prev.IsPressed) {
                prev.IsPressed = false;
                Native.SendKey(prev.Vk, prev.Scan, prev.Ext, false);
                Invalidate();
            }
        }

        protected override void WndProc(ref Message m) {
            if (m.Msg == Native.WM_TOUCH) {
                int count = (int)(m.WParam.ToInt64() & 0xFFFF);
                if (count > 0) {
                    var inputs = new Native.TOUCHINPUT[count];
                    if (Native.GetTouchInputInfo(m.LParam, count, inputs, Marshal.SizeOf(typeof(Native.TOUCHINPUT)))) {
                        for (int i = 0; i < count; i++) {
                            var ti = inputs[i];
                            if ((ti.dwFlags & Native.TOUCHEVENTF_UP) != 0) {
                                ReleasePointer(ti.dwID);
                            } else if ((ti.dwFlags & (Native.TOUCHEVENTF_DOWN | Native.TOUCHEVENTF_MOVE)) != 0) {
                                var pt = new Native.POINT { X = ti.x / 100, Y = ti.y / 100 };
                                Native.ScreenToClient(Handle, ref pt);
                                PressPointer(ti.dwID, HitTest(new Point(pt.X, pt.Y)));
                            }
                        }
                    }
                    Native.CloseTouchInputHandle(m.LParam);
                }
                m.Result = IntPtr.Zero;
                return;
            }
            if (m.Msg == Native.WM_POINTERDOWN || m.Msg == Native.WM_POINTERUPDATE ||
                m.Msg == Native.WM_POINTERUP || m.Msg == Native.WM_POINTERCAPTURECHANGED) {
                uint pid = (uint)(m.WParam.ToInt64() & 0xFFFF);
                if (m.Msg == Native.WM_POINTERUP || m.Msg == Native.WM_POINTERCAPTURECHANGED) {
                    ReleasePointer(pid);
                } else {
                    Native.POINTER_INFO pi;
                    if (Native.GetPointerInfo(pid, out pi)) {
                        var pt = pi.ptPixelLocation;
                        Native.ScreenToClient(Handle, ref pt);
                        PressPointer(pid, HitTest(new Point(pt.X, pt.Y)));
                    }
                }
                m.Result = IntPtr.Zero;
                return;
            }
            base.WndProc(ref m);
        }

        protected override void OnMouseDown(MouseEventArgs e) {
            var b = HitTest(e.Location);
            if (b != null) {
                if (b.IsCloseButton) { Application.Exit(); return; }
                mouseButton = b;
                mouseDownTime = DateTime.UtcNow;
                if (!b.IsPressed) {
                    b.IsPressed = true;
                    Native.SendKey(b.Vk, b.Scan, b.Ext, true);
                    Invalidate();
                }
            }
            base.OnMouseDown(e);
        }

        protected override void OnMouseUp(MouseEventArgs e) {
            if (mouseButton != null) {
                var btn = mouseButton;
                mouseButton = null;
                var elapsed = (DateTime.UtcNow - mouseDownTime).TotalMilliseconds;
                if (elapsed < 70) System.Threading.Thread.Sleep(70 - (int)elapsed);
                if (btn.IsPressed) {
                    btn.IsPressed = false;
                    Native.SendKey(btn.Vk, btn.Scan, btn.Ext, false);
                    Invalidate();
                }
            }
            base.OnMouseUp(e);
        }

        protected override void OnPaint(PaintEventArgs e) {
            var g = e.Graphics;
            g.SmoothingMode = SmoothingMode.AntiAlias;
            int w = ClientSize.Width;
            int h = ClientSize.Height;

            using (var font = new Font("Segoe UI", Math.Max(11f, h * 0.022f), FontStyle.Bold))
            using (var sf = new StringFormat { Alignment = StringAlignment.Center, LineAlignment = StringAlignment.Center }) {
                foreach (var b in buttons) {
                    var r = b.GetPixelRect(w, h);
                    var fill = b.IsPressed ? ControlPaint.Light(b.FillColor, 0.5f) : b.FillColor;
                    using (var br = new SolidBrush(fill))
                    using (var pen = new Pen(b.IsPressed ? Color.White : Color.FromArgb(200, 220, 220, 220), b.IsPressed ? 3f : 1.5f)) {
                        g.FillRectangle(br, r);
                        g.DrawRectangle(pen, r);
                        g.DrawString(b.Label, font, Brushes.White, r, sf);
                    }
                }
            }
        }
    }

    static class Program {
        [STAThread]
        static void Main() {
            Native.SetProcessDPIAware();
            Native.EnableMouseInPointer(true);
            Application.EnableVisualStyles();
            Application.Run(new OverlayForm());
        }
    }
}
