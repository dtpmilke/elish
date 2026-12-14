Add-Type -TypeDefinition '
using System;using System.Runtime.InteropServices;
public class S{
 [StructLayout(LayoutKind.Sequential)] public struct D{public uint W,H,M,A,F,SC,SQ,U,B,C,X;}
 [DllImport("d3d11.dll")] static extern int D3D11CreateDevice(IntPtr a,int t,IntPtr s,uint f,uint[] l,uint n,uint v,out IntPtr d,out uint fl,out IntPtr c);
 delegate int CT(IntPtr d,ref D q,IntPtr i,out IntPtr t);
 delegate int CR(IntPtr d,IntPtr r,IntPtr q,out IntPtr o);
 delegate int GR(IntPtr d);
 delegate void CL(IntPtr c,IntPtr r,float[] col);
 delegate void CP(IntPtr c,IntPtr dst,IntPtr src);
 delegate void FL(IntPtr c);
 delegate uint RL(IntPtr u);
 static T V<T>(IntPtr o,int s){return Marshal.GetDelegateForFunctionPointer<T>(Marshal.ReadIntPtr(Marshal.ReadIntPtr(o),s*IntPtr.Size));}
 public static string Go(int n){
  IntPtr d,c,t1,t2,r;uint fl;
  int h=D3D11CreateDevice(IntPtr.Zero,1,IntPtr.Zero,0,new uint[]{0xc100,0xc000,0xb100,0xb000},4,7,out d,out fl,out c);
  if(h!=0)return "FAIL "+h;
  var q=new D{W=1024,H=1024,M=1,A=1,F=28,SC=1,B=0x28};
  V<CT>(d,5)(d,ref q,IntPtr.Zero,out t1); V<CT>(d,5)(d,ref q,IntPtr.Zero,out t2); V<CR>(d,9)(d,t1,IntPtr.Zero,out r);
  var cl=V<CL>(c,50); var cp=V<CP>(c,47); var fls=V<FL>(c,111);
  var sw=System.Diagnostics.Stopwatch.StartNew();
  for(int i=0;i<n;i++){cl(c,r,new float[]{0.2f,0.5f,0.8f,1f}); cp(c,t2,t1); if((i%20)==0)fls(c);}
  fls(c); sw.Stop();
  int rm=V<GR>(d,37)(d);
  V<RL>(r,2)(r);V<RL>(t2,2)(t2);V<RL>(t1,2)(t1);V<RL>(c,2)(c);V<RL>(d,2)(d);
  return string.Format("PASS FL=0x{0:X4} iters={1} ms={2} RemovedReason=0x{3:X8}",fl,n,sw.ElapsedMilliseconds,rm);
 }
}'
[S]::Go(200)
Get-Process dwm,explorer | Select-Object ProcessName,Id,Responding | Format-Table -AutoSize
