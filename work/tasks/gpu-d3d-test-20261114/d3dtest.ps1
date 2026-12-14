# d3dtest.ps1 - критерий «рабочий GPU»: D3D11 clear + draw + readback пикселей на ЯВНО выбранном Qualcomm/Adreno-адаптере (не WARP/BasicRender).
# Запуск на планшете (Windows ARM64):  powershell -NoProfile -ExecutionPolicy Bypass -File C:\elish\gpu\d3dtest.ps1 [-Runs 3] [-PauseSec 4] [-Match 'Qualcomm|Adreno|QCOM']
# Только D3D11 через DXGI/COM по vtable (Add-Type C#, компилируется на месте). Лог: C:\elish\gpu\d3dtest.log.
param([int]$Runs = 3, [int]$PauseSec = 4, [string]$Match = 'Qualcomm|Adreno|QCOM', [switch]$ListOnly, [int]$Mode = 0)  # Mode: bit0 = карта пикселей draw в лог, bit1 = Flush+Sleep(100) перед copy после draw
$ErrorActionPreference = 'Stop'
$src = @'
using System;
using System.Runtime.InteropServices;
using System.Text;
public static class D3DT {
  [DllImport("dxgi.dll")] static extern int CreateDXGIFactory1(ref Guid riid, out IntPtr f);
  [DllImport("d3d11.dll")] static extern int D3D11CreateDevice(IntPtr adapter, int driverType, IntPtr sw, uint flags, int[] levels, uint nLevels, uint sdk, out IntPtr dev, out int level, out IntPtr ctx);
  [DllImport("d3dcompiler_47.dll")] static extern int D3DCompile(byte[] src, UIntPtr len, string name, IntPtr defs, IntPtr inc, string entry, string target, uint f1, uint f2, out IntPtr code, out IntPtr err);

  [UnmanagedFunctionPointer(CallingConvention.StdCall)] delegate uint FRelease(IntPtr self);
  [UnmanagedFunctionPointer(CallingConvention.StdCall)] delegate int FEnumAdapters1(IntPtr self, uint i, out IntPtr a);
  [UnmanagedFunctionPointer(CallingConvention.StdCall)] delegate int FGetDesc1(IntPtr self, IntPtr desc);
  [UnmanagedFunctionPointer(CallingConvention.StdCall)] delegate int FCreateTex2D(IntPtr self, ref TexDesc d, IntPtr init, out IntPtr t);
  [UnmanagedFunctionPointer(CallingConvention.StdCall)] delegate int FCreateRTV(IntPtr self, IntPtr res, IntPtr desc, out IntPtr v);
  [UnmanagedFunctionPointer(CallingConvention.StdCall)] delegate int FCreateShader(IntPtr self, IntPtr code, UIntPtr len, IntPtr link, out IntPtr s);
  [UnmanagedFunctionPointer(CallingConvention.StdCall)] delegate int FRemoved(IntPtr self);
  [UnmanagedFunctionPointer(CallingConvention.StdCall)] delegate void FGetCtx(IntPtr self, out IntPtr c);
  [UnmanagedFunctionPointer(CallingConvention.StdCall)] delegate void FClear(IntPtr self, IntPtr rtv, float[] rgba);
  [UnmanagedFunctionPointer(CallingConvention.StdCall)] delegate void FCopy(IntPtr self, IntPtr dst, IntPtr src);
  [UnmanagedFunctionPointer(CallingConvention.StdCall)] delegate int FMap(IntPtr self, IntPtr res, uint sub, int type, uint flags, out Mapped m);
  [UnmanagedFunctionPointer(CallingConvention.StdCall)] delegate void FUnmap(IntPtr self, IntPtr res, uint sub);
  [UnmanagedFunctionPointer(CallingConvention.StdCall)] delegate void FSetShader(IntPtr self, IntPtr sh, IntPtr inst, uint n);
  [UnmanagedFunctionPointer(CallingConvention.StdCall)] delegate void FTopo(IntPtr self, int t);
  [UnmanagedFunctionPointer(CallingConvention.StdCall)] delegate void FOMRT(IntPtr self, uint n, IntPtr[] rtvs, IntPtr dsv);
  [UnmanagedFunctionPointer(CallingConvention.StdCall)] delegate void FVP(IntPtr self, uint n, Viewport[] vp);
  [UnmanagedFunctionPointer(CallingConvention.StdCall)] delegate void FDraw(IntPtr self, uint count, uint start);
  [UnmanagedFunctionPointer(CallingConvention.StdCall)] delegate void FFlush(IntPtr self);
  [UnmanagedFunctionPointer(CallingConvention.StdCall)] delegate IntPtr FBlobPtr(IntPtr self);
  [UnmanagedFunctionPointer(CallingConvention.StdCall)] delegate UIntPtr FBlobSize(IntPtr self);

  [StructLayout(LayoutKind.Sequential)] public struct TexDesc { public uint W, H, Mips, Arr; public uint Fmt; public uint SC, SQ; public uint Usage, Bind, Cpu, Misc; }
  [StructLayout(LayoutKind.Sequential)] public struct Mapped { public IntPtr Data; public uint RowPitch, DepthPitch; }
  [StructLayout(LayoutKind.Sequential)] public struct Viewport { public float X, Y, W, H, MinD, MaxD; }

  static T V<T>(IntPtr obj, int idx) {
    IntPtr vt = Marshal.ReadIntPtr(obj);
    IntPtr fn = Marshal.ReadIntPtr(vt, idx * IntPtr.Size);
    return (T)(object)Marshal.GetDelegateForFunctionPointer(fn, typeof(T));
  }
  static void Rel(IntPtr o) { if (o != IntPtr.Zero) V<FRelease>(o, 2)(o); }
  static void Chk(int hr, string what) { if (hr < 0) throw new Exception(what + " failed hr=0x" + hr.ToString("X8")); }

  public static string[] List() {
    Guid iid = new Guid("770aae78-f26f-4dba-a829-253c83d1b387"); // IDXGIFactory1
    IntPtr f; Chk(CreateDXGIFactory1(ref iid, out f), "CreateDXGIFactory1");
    var en = V<FEnumAdapters1>(f, 12);
    System.Collections.Generic.List<string> r = new System.Collections.Generic.List<string>();
    for (uint i = 0; ; i++) {
      IntPtr a; if (en(f, i, out a) < 0) break;
      IntPtr d = Marshal.AllocHGlobal(512);
      Chk(V<FGetDesc1>(a, 10)(a, d), "GetDesc1");
      string name = Marshal.PtrToStringUni(d, 128).Split('\0')[0];
      uint ven = (uint)Marshal.ReadInt32(d, 256), dev = (uint)Marshal.ReadInt32(d, 260);
      long vram = Marshal.ReadInt64(d, 272);
      uint flags = (uint)Marshal.ReadInt32(d, 304);
      r.Add(i + "|" + name + "|ven=0x" + ven.ToString("X4") + "|dev=0x" + dev.ToString("X4") + "|vram=" + (vram >> 20) + "MB|flags=0x" + flags.ToString("X"));
      Marshal.FreeHGlobal(d); Rel(a);
    }
    Rel(f); return r.ToArray();
  }

  static IntPtr Compile(string hlsl, string entry, string target) {
    IntPtr code, err; byte[] b = Encoding.ASCII.GetBytes(hlsl);
    int hr = D3DCompile(b, (UIntPtr)b.Length, null, IntPtr.Zero, IntPtr.Zero, entry, target, 0, 0, out code, out err);
    if (hr < 0) { string m = ""; if (err != IntPtr.Zero) { m = Marshal.PtrToStringAnsi(V<FBlobPtr>(err, 3)(err)); } throw new Exception("D3DCompile " + target + " hr=0x" + hr.ToString("X8") + " " + m); }
    return code;
  }

  // adapterIndex из List(); возвращает строки лога; бросает исключение при отказе
  public static string[] Run(int adapterIndex, int pauseMs, int runs, int mode) {
    var log = new System.Collections.Generic.List<string>();
    Guid iid = new Guid("770aae78-f26f-4dba-a829-253c83d1b387");
    IntPtr f; Chk(CreateDXGIFactory1(ref iid, out f), "CreateDXGIFactory1");
    IntPtr a; Chk(V<FEnumAdapters1>(f, 12)(f, (uint)adapterIndex, out a), "EnumAdapters1");
    IntPtr dev, ctx; int fl;
    int[] lv = new int[] { 0xb100, 0xb000, 0xa100, 0xa000 };
    Chk(D3D11CreateDevice(a, 0, IntPtr.Zero, 0, lv, (uint)lv.Length, 7, out dev, out fl, out ctx), "D3D11CreateDevice(explicit adapter)");
    log.Add("device created, feature level 0x" + fl.ToString("X"));
    // шейдеры
    IntPtr vsb = Compile("float4 main(uint id:SV_VertexID):SV_Position{float2 p=float2((id<<1)&2,id&2);return float4(p*float2(2,-2)+float2(-1,1),0,1);}", "main", "vs_4_0");
    IntPtr psb = Compile("float4 main():SV_Target{return float4(0,1,0,1);}", "main", "ps_4_0");
    IntPtr vs, ps;
    Chk(V<FCreateShader>(dev, 12)(dev, V<FBlobPtr>(vsb, 3)(vsb), V<FBlobSize>(vsb, 4)(vsb), IntPtr.Zero, out vs), "CreateVertexShader");
    Chk(V<FCreateShader>(dev, 15)(dev, V<FBlobPtr>(psb, 3)(psb), V<FBlobSize>(psb, 4)(psb), IntPtr.Zero, out ps), "CreatePixelShader");
    TexDesc td = new TexDesc(); td.W = 64; td.H = 64; td.Mips = 1; td.Arr = 1; td.Fmt = 87; /*B8G8R8A8_UNORM*/ td.SC = 1; td.SQ = 0; td.Usage = 0; td.Bind = 0x20; /*RENDER_TARGET*/
    IntPtr rt; Chk(V<FCreateTex2D>(dev, 5)(dev, ref td, IntPtr.Zero, out rt), "CreateTexture2D(RT)");
    TexDesc sd = td; sd.Usage = 3; /*STAGING*/ sd.Bind = 0; sd.Cpu = 0x20000; /*READ*/
    IntPtr st; Chk(V<FCreateTex2D>(dev, 5)(dev, ref sd, IntPtr.Zero, out st), "CreateTexture2D(staging)");
    IntPtr rtv; Chk(V<FCreateRTV>(dev, 9)(dev, rt, IntPtr.Zero, out rtv), "CreateRenderTargetView");
    var removed = V<FRemoved>(dev, 39);
    var clear = V<FClear>(ctx, 50); var copy = V<FCopy>(ctx, 47); var map = V<FMap>(ctx, 14); var unmap = V<FUnmap>(ctx, 15);
    var setvs = V<FSetShader>(ctx, 11); var setps = V<FSetShader>(ctx, 9); var topo = V<FTopo>(ctx, 24); var omrt = V<FOMRT>(ctx, 33);
    var rsvp = V<FVP>(ctx, 44); var draw = V<FDraw>(ctx, 13); var flush = V<FFlush>(ctx, 111);
    for (int run = 1; run <= runs; run++) {
      var sw = System.Diagnostics.Stopwatch.StartNew();
      // 1) clear в красный, readback
      clear(ctx, rtv, new float[] { 1f, 0f, 0f, 1f });
      copy(ctx, st, rt);
      Mapped m; Chk(map(ctx, st, 0, 1 /*READ*/, 0, out m), "Map(after clear)");
      uint px1 = (uint)Marshal.ReadInt32(m.Data, 0); uint px2 = (uint)Marshal.ReadInt32(m.Data, (int)(m.RowPitch * 32 + 32 * 4));
      unmap(ctx, st, 0);
      string c1 = (px1 == 0xFFFF0000u && px2 == 0xFFFF0000u) ? "PASS" : "FAIL";
      log.Add("run " + run + " clear-red readback px(0,0)=0x" + px1.ToString("X8") + " px(32,32)=0x" + px2.ToString("X8") + " expected 0xFFFF0000 -> " + c1 + "  t=" + sw.ElapsedMilliseconds + "ms");
      // 2) draw: полноэкранный треугольник пиксельным шейдером в зелёный
      omrt(ctx, 1, new IntPtr[] { rtv }, IntPtr.Zero);
      rsvp(ctx, 1, new Viewport[] { new Viewport { X = 0, Y = 0, W = 64, H = 64, MinD = 0, MaxD = 1 } });
      topo(ctx, 4 /*TRIANGLELIST*/); setvs(ctx, vs, IntPtr.Zero, 0); setps(ctx, ps, IntPtr.Zero, 0);
      draw(ctx, 3, 0);
      if ((mode & 2) != 0) { flush(ctx); System.Threading.Thread.Sleep(100); }
      copy(ctx, st, rt);
      Chk(map(ctx, st, 0, 1, 0, out m), "Map(after draw)");
      uint q1 = (uint)Marshal.ReadInt32(m.Data, 0); uint q2 = (uint)Marshal.ReadInt32(m.Data, (int)(m.RowPitch * 32 + 32 * 4)); uint q3 = (uint)Marshal.ReadInt32(m.Data, (int)(m.RowPitch * 63 + 63 * 4));
      if ((mode & 1) != 0) {
        int bad = 0; int minx = 99, miny = 99, maxx = -1, maxy = -1; System.Text.StringBuilder sb = new System.Text.StringBuilder();
        for (int y = 0; y < 64; y++) { StringBuilder row = new StringBuilder(); bool any = false;
          for (int x = 0; x < 64; x++) { uint v = (uint)Marshal.ReadInt32(m.Data, (int)(m.RowPitch * y + x * 4)); char c = v == 0xFF00FF00u ? 'G' : (v == 0xFFFF0000u ? 'R' : '?'); row.Append(c);
            if (c != 'G') { bad++; any = true; if (x < minx) minx = x; if (y < miny) miny = y; if (x > maxx) maxx = x; if (y > maxy) maxy = y; } }
          if (any) sb.Append(" | y" + y.ToString("D2") + " " + row.ToString()); }
        log.Add("run " + run + " draw map: non-green pixels=" + bad + (bad > 0 ? " bbox x[" + minx + ".." + maxx + "] y[" + miny + ".." + maxy + "]" + sb.ToString() : ""));
      }
      int badFull = 0; for (int y = 0; y < 64; y++) for (int x = 0; x < 64; x++) { if ((uint)Marshal.ReadInt32(m.Data, (int)(m.RowPitch * y + x * 4)) != 0xFF00FF00u) badFull++; }
      unmap(ctx, st, 0);
      if ((mode & 4) != 0 && badFull > 0) {
        // эксперимент «вытеснение кэша CPU»: обход 64 МБ, затем повторное чтение ТОЙ ЖЕ staging-памяти без нового copy
        byte[] big = new byte[64 * 1024 * 1024]; long acc = 0;
        for (int i = 0; i < big.Length; i += 64) big[i] = (byte)(i >> 6);
        for (int i = 0; i < big.Length; i += 64) acc += big[i];
        Mapped m2; Chk(map(ctx, st, 0, 1, 0, out m2), "Map(after cache eviction)");
        int bad2 = 0; for (int y = 0; y < 64; y++) for (int x = 0; x < 64; x++) { if ((uint)Marshal.ReadInt32(m2.Data, (int)(m2.RowPitch * y + x * 4)) != 0xFF00FF00u) bad2++; }
        unmap(ctx, st, 0);
        log.Add("run " + run + " EVICT-TEST: non-green before=" + badFull + " after CPU-cache eviction (re-read, no new copy)=" + bad2 + (bad2 < badFull ? "  => линии были устаревшими в кэше CPU" : "  => данные в DDR действительно неверны (или затёрты)") + " (acc=" + acc + ")");
      }
      string c2 = (q1 == 0xFF00FF00u && q2 == 0xFF00FF00u && q3 == 0xFF00FF00u) ? "PASS" : "FAIL";
      log.Add("run " + run + " draw-green readback px(0,0)=0x" + q1.ToString("X8") + " px(32,32)=0x" + q2.ToString("X8") + " px(63,63)=0x" + q3.ToString("X8") + " expected 0xFF00FF00 -> " + c2 + "  t=" + sw.ElapsedMilliseconds + "ms");
      flush(ctx);
      int rr = removed(dev);
      log.Add("run " + run + " GetDeviceRemovedReason=0x" + rr.ToString("X8") + (rr == 0 ? " (ok)" : " (DEVICE REMOVED)"));
      if (run < runs) System.Threading.Thread.Sleep(pauseMs);
    }
    return log.ToArray();
  }
}
'@
$logf = 'C:\elish\gpu\d3dtest.log'
function Log($s) { $l = "$(Get-Date -f s) $s"; Write-Output $l; Add-Content -Path $logf -Value $l }
Log "=== d3dtest start Runs=$Runs PauseSec=$PauseSec Mode=$Mode Match='$Match' ==="
Add-Type -TypeDefinition $src -Language CSharp
$ad = [D3DT]::List()
$ad | ForEach-Object { Log "adapter $_" }
if ($ListOnly) { return }
$pick = $null
foreach ($l in $ad) { $p = $l.Split('|'); if ($p[1] -match $Match -and $p[1] -notmatch 'Basic Render|WARP') { $pick = [int]$p[0]; Log "picked adapter index $pick : $($p[1])"; break } }
if ($null -eq $pick) { Log "FATAL: адаптер по маске '$Match' не найден (WARP/BasicRender не используем)"; exit 3 }
try {
  $res = [D3DT]::Run($pick, $PauseSec * 1000, $Runs, $Mode)
  $res | ForEach-Object { Log $_ }
  $fail = @($res | Where-Object { $_ -match 'FAIL|DEVICE REMOVED' }).Count
  Log ("=== d3dtest done: failures=" + $fail + " ===")
  if ($fail -eq 0) { Log "RESULT: PASS" } else { Log "RESULT: FAIL" }
} catch { Log ("EXCEPTION: " + $_.Exception.Message); Log "RESULT: FAIL"; exit 4 }
