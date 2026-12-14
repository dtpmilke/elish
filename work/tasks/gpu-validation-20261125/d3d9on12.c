#define WIN32_LEAN_AND_MEAN
#define COBJMACROS
#include <windows.h>
#include <initguid.h>
#include <d3d9.h>
#include <d3d9on12.h>

typedef struct { float x, y, z, rhw; DWORD color; } Vertex;
int _fltused = 0x9875; /* freestanding MSVC ABI marker; no CRT linked */
static int closing;

static void text(const char *s)
{
    DWORD written;
    WriteFile(GetStdHandle(STD_OUTPUT_HANDLE), s, (DWORD)lstrlenA(s), &written, NULL);
}

static void hex(DWORD n)
{
    char s[11] = "0x00000000";
    for (unsigned i = 0; i < 8; ++i)
        s[9 - i] = "0123456789ABCDEF"[(n >> (i * 4)) & 15];
    text(s);
}

static void field(const char *s, DWORD n)
{
    text(s); hex(n); text("\r\n");
}

static LRESULT CALLBACK wndproc(HWND hwnd, UINT msg, WPARAM w, LPARAM l)
{
    if (msg == WM_CLOSE) { closing = 1; return 0; }
    return DefWindowProcW(hwnd, msg, w, l);
}

static int dwell(DWORD ms)
{
    const DWORD start = GetTickCount();
    do {
        MSG msg;
        while (PeekMessageW(&msg, NULL, 0, 0, PM_REMOVE)) DispatchMessageW(&msg);
        if (closing) return 0;
        Sleep(10);
    } while (GetTickCount() - start < ms);
    return 1;
}

static void module(const wchar_t *name)
{
    HMODULE m = GetModuleHandleW(name);
    if (!m) return;
    wchar_t path[MAX_PATH];
    char converted[MAX_PATH * 3];
    DWORD chars = GetModuleFileNameW(m, path, MAX_PATH);
    if (!chars || chars >= MAX_PATH) return;
    if (WideCharToMultiByte(CP_UTF8, 0, path, -1, converted, sizeof converted, NULL, NULL)) {
        text("MODULE="); text(converted); text("\r\n");
    }
}

static int run(BOOL windowed)
{
    IDirect3D9 *d3d = NULL;
    IDirect3DDevice9 *dev = NULL;
    IDirect3DDevice9On12 *on12 = NULL;
    IDirect3DSurface9 *back = NULL, *sys = NULL;
    IDirect3DSurface9 *alloc[8] = {0};
    HWND hwnd = NULL;
    int result = 1;
    HRESULT hr;
    D3DADAPTER_IDENTIFIER9 id;
    D3DDISPLAYMODE mode;
    D3DPRESENT_PARAMETERS pp = {0};
    HINSTANCE instance = GetModuleHandleW(NULL);
    WNDCLASSW wc = { .lpfnWndProc = wndproc, .hInstance = instance,
                     .lpszClassName = L"ElishD3D9On12" };

#define CHECK(label, call) do { hr = (call); if (FAILED(hr)) { field("FAIL " label " HR=", (DWORD)hr); goto out; } } while (0)
#ifdef ELISH_DGVOODOO
    d3d = Direct3DCreate9(D3D_SDK_VERSION);
    if (!d3d) { text("FAIL Direct3DCreate9 returned NULL\r\n"); goto out; }
    module(L"d3d9.dll");
#else
    D3D9ON12_ARGS force = { .Enable9On12 = TRUE };
    d3d = Direct3DCreate9On12(D3D_SDK_VERSION, &force, 1);
    if (!d3d) { text("FAIL Direct3DCreate9On12 returned NULL\r\n"); goto out; }
#endif
    CHECK("GetAdapterIdentifier", IDirect3D9_GetAdapterIdentifier(d3d, 0, 0, &id));
    text("ADAPTER="); text(id.Description); text("\r\n");
    field("VENDOR=", id.VendorId);
    field("DEVICE=", id.DeviceId);
#ifndef ELISH_DGVOODOO
    if (id.VendorId != 0x4d4f4351 && id.VendorId != 0x5143 && id.VendorId != 0x17cb) {
        text("FAIL default adapter is not Qualcomm\r\n"); goto out;
    }
#endif
    CHECK("GetAdapterDisplayMode", IDirect3D9_GetAdapterDisplayMode(d3d, 0, &mode));
    text(windowed ? "MODE=borderless-windowed\r\n" : "MODE=exclusive-requested\r\n");
    field("WIDTH=", mode.Width); field("HEIGHT=", mode.Height);
    field("REFRESH=", mode.RefreshRate); field("FORMAT=", mode.Format);
    if (mode.Width < 320 || mode.Height < 240 || mode.Width > 4096 || mode.Height > 4096) {
        text("FAIL display dimensions outside test bounds\r\n"); goto out;
    }
    if (!RegisterClassW(&wc)) { field("FAIL RegisterClass GLE=", GetLastError()); goto out; }
    hwnd = CreateWindowExW(WS_EX_TOPMOST, wc.lpszClassName, L"Elish x86 D3D9On12 test",
                          WS_POPUP, 0, 0, mode.Width, mode.Height, NULL, NULL, instance, NULL);
    if (!hwnd) { field("FAIL CreateWindow GLE=", GetLastError()); goto out; }
    ShowWindow(hwnd, SW_SHOW);
    SetForegroundWindow(hwnd);
    if (GetForegroundWindow() != hwnd) { text("FAIL test lacks console focus\r\n"); goto out; }
    pp.BackBufferWidth = mode.Width;
    pp.BackBufferHeight = mode.Height;
    pp.BackBufferFormat = mode.Format;
    pp.BackBufferCount = 1;
    pp.SwapEffect = D3DSWAPEFFECT_DISCARD;
    pp.hDeviceWindow = hwnd;
    pp.Windowed = windowed;
    pp.FullScreen_RefreshRateInHz = windowed ? 0 : mode.RefreshRate;
    pp.PresentationInterval = D3DPRESENT_INTERVAL_ONE;
    CHECK("CreateDevice HAL", IDirect3D9_CreateDevice(d3d, 0, D3DDEVTYPE_HAL, hwnd,
          D3DCREATE_HARDWARE_VERTEXPROCESSING, &pp, &dev));
#ifdef ELISH_DGVOODOO
    module(L"d3d11.dll"); module(L"qcdx11x86um8250.dll"); module(L"d3d10warp.dll");
    if (!GetModuleHandleW(L"qcdx11x86um8250.dll") || GetModuleHandleW(L"d3d10warp.dll")) {
        text("FAIL did not confirm Qualcomm hardware D3D11 backend\r\n"); goto out;
    }
#else
    CHECK("IDirect3DDevice9On12", IDirect3DDevice9_QueryInterface(dev, &IID_IDirect3DDevice9On12, (void **)&on12));
    text("I9ON12=YES\r\n");
    module(L"d3d9on12.dll"); module(L"d3d12core.dll"); module(L"qcdx12x86um8250.dll");
#endif
#ifndef ELISH_PRESENT_ONLY
    CHECK("GetBackBuffer", IDirect3DDevice9_GetBackBuffer(dev, 0, 0, D3DBACKBUFFER_TYPE_MONO, &back));
    CHECK("system surface", IDirect3DDevice9_CreateOffscreenPlainSurface(dev, mode.Width, mode.Height, mode.Format, D3DPOOL_SYSTEMMEM, &sys, NULL));
#endif
    CHECK("SetFVF", IDirect3DDevice9_SetFVF(dev, D3DFVF_XYZRHW | D3DFVF_DIFFUSE));
    CHECK("SetRenderState cull", IDirect3DDevice9_SetRenderState(dev, D3DRS_CULLMODE, D3DCULL_NONE));
    CHECK("SetRenderState sRGB", IDirect3DDevice9_SetRenderState(dev, D3DRS_SRGBWRITEENABLE, FALSE));
    const float w = (float)mode.Width, h = (float)mode.Height;
    const DWORD colors[] = { 0xffff0000, 0xff00ff00, 0xff0000ff };
    for (unsigned i = 0; i < 3; ++i) {
        if (i == 1) {
            for (unsigned n = 0; n < 8; ++n) {
                CHECK("CreateRenderTarget allocation", IDirect3DDevice9_CreateRenderTarget(dev, 2048, 2048, mode.Format, D3DMULTISAMPLE_NONE, 0, FALSE, &alloc[n], NULL));
                CHECK("ColorFill allocation", IDirect3DDevice9_ColorFill(dev, alloc[n], NULL, 0xff765432 + n));
            }
            text("MEM_PHASE=128_MiB_NOMINAL_RENDER_TARGETS_FILLED\r\n");
        } else if (i == 2) {
            for (unsigned n = 0; n < 8; ++n) { IDirect3DSurface9_Release(alloc[n]); alloc[n] = NULL; }
            text("MEM_PHASE=RELEASED\r\n");
        } else text("MEM_PHASE=BASELINE\r\n");
        if (GetForegroundWindow() != hwnd) { text("FAIL focus changed (not GPU verdict)\r\n"); goto out; }
        Vertex tri[] = { {w*.25f,h*.75f,.5f,1,0xffffffff},
                         {w*.50f,h*.20f,.5f,1,0xffffffff},
                         {w*.75f,h*.75f,.5f,1,0xffffffff} };
        CHECK("Clear", IDirect3DDevice9_Clear(dev, 0, NULL, D3DCLEAR_TARGET, colors[i], 1.0f, 0));
        CHECK("BeginScene", IDirect3DDevice9_BeginScene(dev));
        CHECK("DrawPrimitiveUP", IDirect3DDevice9_DrawPrimitiveUP(dev, D3DPT_TRIANGLELIST, 1, tri, sizeof(Vertex)));
        CHECK("EndScene", IDirect3DDevice9_EndScene(dev));
#ifdef ELISH_PRESENT_ONLY
        field("FRAME_COLOR=", colors[i] & 0xffffff);
#else
        CHECK("GetRenderTargetData", IDirect3DDevice9_GetRenderTargetData(dev, back, sys));
        if (mode.Format != D3DFMT_X8R8G8B8 && mode.Format != D3DFMT_A8R8G8B8) {
            text("FAIL unexpected readback format\r\n"); goto out;
        }
        D3DLOCKED_RECT lock;
        CHECK("LockRect", IDirect3DSurface9_LockRect(sys, &lock, NULL, D3DLOCK_READONLY));
        const BYTE *bits = lock.pBits;
        DWORD corner = *(const DWORD *)(bits + 8 * lock.Pitch + 8 * 4) & 0xffffff;
        DWORD center = *(const DWORD *)(bits + (mode.Height / 2) * lock.Pitch + (mode.Width / 2) * 4) & 0xffffff;
        CHECK("UnlockRect", IDirect3DSurface9_UnlockRect(sys));
        field("FRAME_COLOR=", colors[i] & 0xffffff);
        field("READBACK_CORNER=", corner); field("READBACK_TRIANGLE=", center);
        if (corner != (colors[i] & 0xffffff) || center != 0xffffff) {
            text("FAIL readback color mismatch\r\n"); goto out;
        }
#endif
        const DWORD begin = GetTickCount();
        CHECK("Present", IDirect3DDevice9_Present(dev, NULL, NULL, NULL, NULL));
        field("PRESENT_HR=", (DWORD)hr);
        if (hr != S_OK) goto out;
        field("PRESENT_MS=", GetTickCount() - begin);
        if (!dwell(i == 1 ? 6500 : 4500)) { text("CANCELLED window closed\r\n"); goto out; }
    }
#ifdef ELISH_PRESENT_ONLY
    text("PASS dgVoodoo hardware D3D11: 3 Present S_OK (no readback)\r\n");
#elif defined(ELISH_DGVOODOO)
    text("PASS dgVoodoo hardware D3D11: 3 triangle readbacks and 3 Present S_OK\r\n");
#else
    text("PASS forced hardware D3D9On12: 3 triangle readbacks and 3 Present S_OK\r\n");
#endif
    result = 0;
out:
    for (unsigned n = 0; n < 8; ++n) if (alloc[n]) IDirect3DSurface9_Release(alloc[n]);
    if (sys) IDirect3DSurface9_Release(sys);
    if (back) IDirect3DSurface9_Release(back);
    if (on12) on12->lpVtbl->Release(on12);
    if (dev) IDirect3DDevice9_Release(dev);
    if (hwnd) DestroyWindow(hwnd);
    if (d3d) IDirect3D9_Release(d3d);
    return result;
}

void entry(void)
{
#ifdef ELISH_PRESENT_ONLY
    SetProcessDPIAware();
#endif
    const wchar_t *cmd = GetCommandLineW();
    char plain[1024];
    if (WideCharToMultiByte(CP_UTF8, 0, cmd, -1, plain, sizeof plain, NULL, NULL)) {
        text("COMMAND_LINE="); text(plain); text("\r\n");
    }
    const wchar_t *end = cmd + lstrlenW(cmd);
    while (end > cmd && (end[-1] == L' ' || end[-1] == L'\t' || end[-1] == L'"')) --end;
    const wchar_t *start = end;
    while (start > cmd && start[-1] != L' ' && start[-1] != L'\t' && start[-1] != L'"') --start;
    wchar_t arg[12];
    const unsigned length = (unsigned)(end - start);
    if (length < 12) {
        for (unsigned i = 0; i < length; ++i) arg[i] = start[i];
        arg[length] = 0;
        if (lstrcmpW(arg, L"windowed") == 0) ExitProcess(run(TRUE));
        if (lstrcmpW(arg, L"exclusive") == 0) ExitProcess(run(FALSE));
    }
    text("Usage: d3d9on12-x86.exe windowed|exclusive\r\n");
    ExitProcess(2);
}
