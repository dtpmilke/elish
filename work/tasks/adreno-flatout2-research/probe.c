#define COBJMACROS
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <d3d9.h>

int _fltused;

static void text(const char *s)
{
    DWORD n;
    WriteFile(GetStdHandle(STD_OUTPUT_HANDLE), s, (DWORD)lstrlenA(s), &n, NULL);
}
static void field(const char *s, DWORD v)
{
    char h[] = "0x00000000\r\n";
    for (unsigned i = 0; i < 8; ++i) h[9-i] = "0123456789ABCDEF"[(v >> (i*4)) & 15];
    text(s); text(h);
}
static DWORD start(const char *s)
{
    text("BEGIN "); text(s); text("\r\n");
    return GetTickCount();
}
static void stop(const char *s, DWORD t, DWORD status)
{
    text("END "); text(s); field(" RESULT=", status);
    field("DURATION_MS=", GetTickCount()-t);
}
static BOOL pump(DWORD ms)
{
    MSG m;
    DWORD t = GetTickCount();
    do {
        while (PeekMessageW(&m, NULL, 0, 0, PM_REMOVE)) {
            if (m.message == WM_QUIT) return FALSE;
            DispatchMessageW(&m);
        }
        Sleep(10);
    } while (GetTickCount()-t < ms);
    return TRUE;
}
static LRESULT CALLBACK window(HWND h, UINT msg, WPARAM w, LPARAM l)
{
    if (msg == WM_CLOSE) { PostQuitMessage(0); return 0; }
    return DefWindowProcW(h,msg,w,l);
}
static BOOL module(const wchar_t *name)
{
    HMODULE h = GetModuleHandleW(name);
    wchar_t path[MAX_PATH];
    char utf8[MAX_PATH*3];
    if (!h) return FALSE;
    if (GetModuleFileNameW(h,path,MAX_PATH) &&
        WideCharToMultiByte(CP_UTF8,0,path,-1,utf8,sizeof utf8,NULL,NULL)) {
        text("MODULE="); text(utf8); text("\r\n");
    }
    return TRUE;
}
static int run(void)
{
    enum { W=1280, H=800 };
    const DWORD clear = 0xffe02040;
    const DWORD rgb = clear & 0xffffff;
    IDirect3D9 *d3d = NULL;
    IDirect3DDevice9 *dev = NULL;
    IDirect3DSurface9 *back = NULL, *sys = NULL;
    HWND h = NULL;
    HINSTANCE instance = GetModuleHandleW(NULL);
    WNDCLASSW wc = { .lpfnWndProc=window, .hInstance=instance, .lpszClassName=L"ElishABProbe" };
    D3DPRESENT_PARAMETERS pp = { .BackBufferWidth=W,.BackBufferHeight=H,.BackBufferFormat=D3DFMT_X8R8G8B8,
        .BackBufferCount=1,.SwapEffect=D3DSWAPEFFECT_DISCARD,.Windowed=TRUE,.PresentationInterval=D3DPRESENT_INTERVAL_ONE };
    RECT frame={0,0,W,H};
    HRESULT hr;
    DWORD t;
    int result=1;
#define CALL(label, expr) do { t=start(label); hr=(expr); stop(label,t,(DWORD)hr); if (FAILED(hr)) goto out; } while (0)
#define RELEASE(label, expr) do { t=start(label); DWORD refs=(expr); stop(label,t,refs); } while (0)
    field("PID=",GetCurrentProcessId()); field("TID=",GetCurrentThreadId());
    SetProcessDPIAware();
    if (!RegisterClassW(&wc) || !AdjustWindowRect(&frame,WS_OVERLAPPEDWINDOW,FALSE)) goto out;
    h=CreateWindowExW(WS_EX_TOPMOST,wc.lpszClassName,L"Elish dgVoodoo A/B render",
        WS_OVERLAPPEDWINDOW,64,64,frame.right-frame.left,frame.bottom-frame.top,NULL,NULL,instance,NULL);
    if (!h) goto out;
    field("HWND=",(DWORD)(ULONG_PTR)h);
    pp.hDeviceWindow=h;
    ShowWindow(h,SW_SHOW); SetForegroundWindow(h);
    if (!pump(200)) goto out;
    module(L"d3d9.dll");
    t=start("Direct3DCreate9"); d3d=Direct3DCreate9(D3D_SDK_VERSION);
    stop("Direct3DCreate9",t,d3d?0:1);
    if (!d3d) goto out;
    CALL("CreateDevice",IDirect3D9_CreateDevice(d3d,0,D3DDEVTYPE_HAL,h,D3DCREATE_HARDWARE_VERTEXPROCESSING,&pp,&dev));
    module(L"d3d11.dll");
    field("QCDX_LOADED=",module(L"qcdx11x86um8250.dll"));
    field("WARP_LOADED=",module(L"d3d10warp.dll"));
#ifdef ELISH_D3D12_TRACE
    field("D3D12_LOADED=",module(L"d3d12.dll"));
    field("D3D12CORE_LOADED=",module(L"d3d12core.dll"));
    field("QCDX12_LOADED=",module(L"qcdx12x86um8250.dll"));
#endif
    field("D3D9_WINDOWED=",pp.Windowed);
    CALL("GetBackBuffer",IDirect3DDevice9_GetBackBuffer(dev,0,0,D3DBACKBUFFER_TYPE_MONO,&back));
    D3DSURFACE_DESC desc;
    CALL("GetDesc",IDirect3DSurface9_GetDesc(back,&desc));
    field("BACKBUFFER_WIDTH=",desc.Width); field("BACKBUFFER_HEIGHT=",desc.Height);
    field("BACKBUFFER_FORMAT=",desc.Format); field("BACKBUFFER_MSAA=",desc.MultiSampleType);
    if (!pp.Windowed || desc.Width!=W || desc.Height!=H || desc.Format!=D3DFMT_X8R8G8B8 || desc.MultiSampleType!=D3DMULTISAMPLE_NONE) goto out;
    CALL("CreateOffscreenPlainSurface",IDirect3DDevice9_CreateOffscreenPlainSurface(dev,W,H,desc.Format,D3DPOOL_SYSTEMMEM,&sys,NULL));
    CALL("SetFVF",IDirect3DDevice9_SetFVF(dev,D3DFVF_XYZRHW|D3DFVF_DIFFUSE));
    CALL("CullMode",IDirect3DDevice9_SetRenderState(dev,D3DRS_CULLMODE,D3DCULL_NONE));
    CALL("SRGBWrite",IDirect3DDevice9_SetRenderState(dev,D3DRS_SRGBWRITEENABLE,FALSE));
    struct { float x,y,z,rhw; DWORD color; } tri[] = {
        {320,600,.5f,1,0xffffffff},{640,160,.5f,1,0xffffffff},{960,600,.5f,1,0xffffffff}
    };
    CALL("Clear",IDirect3DDevice9_Clear(dev,0,NULL,D3DCLEAR_TARGET,clear,1,0));
    CALL("BeginScene",IDirect3DDevice9_BeginScene(dev));
    CALL("DrawPrimitiveUP",IDirect3DDevice9_DrawPrimitiveUP(dev,D3DPT_TRIANGLELIST,1,tri,sizeof tri[0]));
    CALL("EndScene",IDirect3DDevice9_EndScene(dev));
    CALL("GetRenderTargetData",IDirect3DDevice9_GetRenderTargetData(dev,back,sys));
    D3DLOCKED_RECT lock;
    CALL("LockRect",IDirect3DSurface9_LockRect(sys,&lock,NULL,D3DLOCK_READONLY));
    DWORD corner=0, center=0;
    if (lock.pBits && lock.Pitch >= W*4) {
        const BYTE *b=lock.pBits;
        corner=*(const DWORD *)(b+8*lock.Pitch+8*4)&0xffffff;
        center=*(const DWORD *)(b+(H/2)*lock.Pitch+(W/2)*4)&0xffffff;
    }
    CALL("UnlockRect",IDirect3DSurface9_UnlockRect(sys));
    field("READBACK_CORNER=",corner); field("READBACK_TRIANGLE=",center);
    if (corner!=rgb || center!=0xffffff) goto out;
    CALL("Present",IDirect3DDevice9_Present(dev,NULL,NULL,NULL,NULL));
    if (hr!=S_OK || !pump(750)) goto out;
#ifdef ELISH_EXTERNAL_CAPTURE
    text("CAPTURE_READY\r\n");
    if (!pump(9000)) goto out;
#else
    POINT a={8,8}, b={W/2,H/2};
    if (GetForegroundWindow()==h && ClientToScreen(h,&a) && ClientToScreen(h,&b) &&
        WindowFromPoint(a)==h && WindowFromPoint(b)==h) {
        t=start("ScreenPixels");
        HDC screen=GetDC(NULL);
        if (screen) {
            COLORREF c1=GetPixel(screen,a.x,a.y), c2=GetPixel(screen,b.x,b.y);
            ReleaseDC(NULL,screen);
            field("SCREEN_BG_COLORREF=",c1); field("SCREEN_TRI_COLORREF=",c2);
            if (c1==RGB(0xe0,0x20,0x40) && c2==RGB(255,255,255)) text("SCREEN_MATCH=YES\r\n");
        }
        stop("ScreenPixels",t,0);
    } else text("SCREEN_UNVERIFIED=FOCUS_OR_OCCLUSION\r\n");
#endif
    result=0;
out:
    if (sys) RELEASE("ReleaseSystem",IDirect3DSurface9_Release(sys));
    if (back) RELEASE("ReleaseBack",IDirect3DSurface9_Release(back));
    if (dev) RELEASE("ReleaseDevice",IDirect3DDevice9_Release(dev));
    if (d3d) RELEASE("ReleaseD3D9",IDirect3D9_Release(d3d));
    if (h) DestroyWindow(h);
    return result;
}
void entry(void)
{
    int rc=run();
    text(rc ? "PROBE_INCOMPLETE\r\n" : "READBACK_AND_PRESENT_OK\r\n");
    ExitProcess(rc);
}
