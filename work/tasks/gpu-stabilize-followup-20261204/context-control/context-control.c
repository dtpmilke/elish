#define WIN32_LEAN_AND_MEAN
#define COBJMACROS
#include <windows.h>
#include <initguid.h>
#include <d3d9.h>
#include <d3d9on12.h>

/* Render and readback adapted from gpu-validation-20261125/d3d9on12.c. */
enum { WIDTH = 512, HEIGHT = 384, FRAMES = 60, FRAME_MS = 50 };
typedef struct { float x, y, z, rhw; DWORD color; } Vertex;
typedef struct {
    HWND window;
    IDirect3DDevice9 *device;
    IDirect3DSurface9 *back;
    IDirect3DSurface9 *system;
} Target;

int _fltused = 0x9875;
static Target slots[2];
static int closing;
static const Vertex triangle[] = {
    {128.0f, 288.0f, .5f, 1.0f, 0xffffffff},
    {256.0f,  76.8f, .5f, 1.0f, 0xffffffff},
    {384.0f, 288.0f, .5f, 1.0f, 0xffffffff},
};
static const DWORD colors[] = {0xffff0000, 0xff00ff00, 0xff0000ff};

static void text(const char *s)
{
    DWORD written;
    WriteFile(GetStdHandle(STD_OUTPUT_HANDLE), s, (DWORD)lstrlenA(s), &written, NULL);
}

static void hex(DWORD n)
{
    char s[9];
    for (unsigned i = 0; i < 8; ++i)
        s[7 - i] = "0123456789abcdef"[(n >> (i * 4)) & 15];
    s[8] = 0;
    text(s);
}

static void field(const char *label, DWORD value)
{
    text(label); hex(value); text("\r\n");
}

static void mark(const char *label, unsigned index, unsigned slot)
{
    FILETIME stamp;
    GetSystemTimePreciseAsFileTime(&stamp);
    text(label); text(" frame=0x"); hex(index); text(" slot="); text(slot ? "B" : "A");
    text(" filetime_utc=0x"); hex(stamp.dwHighDateTime); hex(stamp.dwLowDateTime); text("\r\n");
}

static LRESULT CALLBACK wndproc(HWND window, UINT message, WPARAM wparam, LPARAM lparam)
{
    if (message == WM_CLOSE) { closing = 1; return 0; }
    return DefWindowProcW(window, message, wparam, lparam);
}

static int dwell(DWORD start, DWORD length)
{
    do {
        MSG message;
        while (PeekMessageW(&message, NULL, 0, 0, PM_REMOVE))
            DispatchMessageW(&message);
        if (closing) return 0;
        if (GetTickCount() - start >= length) break;
        Sleep(5);
    } while (1);
    return 1;
}

static int register_windows(HINSTANCE instance)
{
    WNDCLASSW wc = {.lpfnWndProc = wndproc, .hInstance = instance, .lpszClassName = L"ElishContextControl"};
    if (RegisterClassW(&wc)) return 1;
    field("FAIL RegisterClass GLE=0x", GetLastError());
    return 0;
}

static int show_target(unsigned slot, HINSTANCE instance)
{
    mark("WINDOW_CREATE_BEGIN", 0, slot);
    HWND window = CreateWindowExW(WS_EX_TOPMOST | WS_EX_NOACTIVATE, L"ElishContextControl",
                  slot ? L"Elish D3D9On12 B" : L"Elish D3D9On12 A", WS_POPUP,
                  16 + (int)slot * (WIDTH + 16), 16, WIDTH, HEIGHT, NULL, NULL, instance, NULL);
    if (!window) { field("FAIL CreateWindow GLE=0x", GetLastError()); return 0; }
    slots[slot].window = window;
    mark("WINDOW_SHOW_BEGIN", 0, slot);
    ShowWindow(window, SW_SHOWNOACTIVATE);
    mark("WINDOW_SHOW_OK", 0, slot);
    return 1;
}

static int run_windows(void)
{
#ifdef ELISH_DYNAMIC_D3D9
    if (GetModuleHandleW(L"d3d9.dll")) {
        text("FAIL unexpected d3d9.dll in window control\r\n");
        return 1;
    }
#endif
    HINSTANCE instance = GetModuleHandleW(NULL);
    if (!register_windows(instance)) return 1;
    field("PID=0x", GetCurrentProcessId());
    int ok = show_target(0, instance) && show_target(1, instance) && dwell(GetTickCount(), 4000);
    mark("WINDOW_CONTROL_END", 0, 0);
    for (unsigned slot = 0; slot < 2; ++slot) {
        if (slots[slot].window) DestroyWindow(slots[slot].window);
    }
    if (ok) text("PASS window visibility control\r\n");
    return ok ? 0 : 1;
}

#ifdef ELISH_DYNAMIC_D3D9
typedef IDirect3D9 *(WINAPI *D3D9Factory)(UINT, D3D9ON12_ARGS *, UINT);

static HMODULE open_d3d9(void)
{
    mark("D3D9_MODULE_BEGIN", 0, 0);
    HMODULE module = LoadLibraryExW(L"d3d9.dll", NULL, LOAD_LIBRARY_SEARCH_SYSTEM32);
    if (!module) { field("FAIL LoadLibraryExW GLE=0x", GetLastError()); return NULL; }
    mark("D3D9_MODULE_OK", 0, 0);
    return module;
}

static int run_loader(void)
{
    field("PID=0x", GetCurrentProcessId());
    if (GetModuleHandleW(L"d3d9.dll")) {
        text("FAIL unexpected d3d9.dll before loader control\r\n");
        return 1;
    }
    HMODULE module = open_d3d9();
    if (!module) return 1;
    int ok = dwell(GetTickCount(), 4000);
    FreeLibrary(module);
    mark("LOADER_CONTROL_END", 0, 0);
    if (ok) text("PASS d3d9 load-only control\r\n");
    return ok ? 0 : 1;
}
#endif

#define REQUIRE_OK(label, expression) do { \
    HRESULT status = (expression); \
    if (status != S_OK) { field("FAIL " label " HR=0x", (DWORD)status); return 0; } \
} while (0)

static int prepare_target(IDirect3D9 *api, Target *target, D3DFORMAT format)
{
    D3DPRESENT_PARAMETERS pp = {
        .BackBufferWidth = WIDTH, .BackBufferHeight = HEIGHT, .BackBufferFormat = format,
        .BackBufferCount = 1, .SwapEffect = D3DSWAPEFFECT_DISCARD,
        .hDeviceWindow = target->window, .Windowed = TRUE,
        .PresentationInterval = D3DPRESENT_INTERVAL_ONE,
    };
    REQUIRE_OK("CreateDevice HAL", IDirect3D9_CreateDevice(api, 0, D3DDEVTYPE_HAL, target->window,
               D3DCREATE_HARDWARE_VERTEXPROCESSING, &pp, &target->device));
    IDirect3DDevice9On12 *interop = NULL;
    REQUIRE_OK("IDirect3DDevice9On12", IDirect3DDevice9_QueryInterface(target->device,
               &IID_IDirect3DDevice9On12, (void **)&interop));
    IDirect3DDevice9On12_Release(interop);
    REQUIRE_OK("GetBackBuffer", IDirect3DDevice9_GetBackBuffer(target->device, 0, 0,
               D3DBACKBUFFER_TYPE_MONO, &target->back));
    REQUIRE_OK("readback surface", IDirect3DDevice9_CreateOffscreenPlainSurface(target->device,
               WIDTH, HEIGHT, format, D3DPOOL_SYSTEMMEM, &target->system, NULL));
    REQUIRE_OK("SetFVF", IDirect3DDevice9_SetFVF(target->device, D3DFVF_XYZRHW | D3DFVF_DIFFUSE));
    REQUIRE_OK("disable culling", IDirect3DDevice9_SetRenderState(target->device, D3DRS_CULLMODE, D3DCULL_NONE));
    REQUIRE_OK("disable sRGB write", IDirect3DDevice9_SetRenderState(target->device, D3DRS_SRGBWRITEENABLE, FALSE));
    return 1;
}

static int draw(Target *target, DWORD color, BOOL check_pixels)
{
    IDirect3DDevice9 *device = target->device;
    REQUIRE_OK("Clear", IDirect3DDevice9_Clear(device, 0, NULL, D3DCLEAR_TARGET, color, 1.0f, 0));
    REQUIRE_OK("BeginScene", IDirect3DDevice9_BeginScene(device));
    HRESULT draw_status = IDirect3DDevice9_DrawPrimitiveUP(device, D3DPT_TRIANGLELIST, 1,
                                                           triangle, sizeof(Vertex));
    HRESULT end_status = IDirect3DDevice9_EndScene(device);
    REQUIRE_OK("DrawPrimitiveUP", draw_status);
    REQUIRE_OK("EndScene", end_status);
    if (check_pixels) {
        D3DLOCKED_RECT lock;
        REQUIRE_OK("GetRenderTargetData", IDirect3DDevice9_GetRenderTargetData(device, target->back, target->system));
        REQUIRE_OK("LockRect", IDirect3DSurface9_LockRect(target->system, &lock, NULL, D3DLOCK_READONLY));
        const BYTE *bits = lock.pBits;
        DWORD corner = *(const DWORD *)(bits + 8 * lock.Pitch + 8 * 4) & 0xffffff;
        DWORD center = *(const DWORD *)(bits + (HEIGHT / 2) * lock.Pitch + (WIDTH / 2) * 4) & 0xffffff;
        REQUIRE_OK("UnlockRect", IDirect3DSurface9_UnlockRect(target->system));
        if (corner != (color & 0xffffff) || center != 0xffffff) {
            field("FAIL corner=0x", corner);
            field("FAIL center=0x", center);
            return 0;
        }
    }
    REQUIRE_OK("Present", IDirect3DDevice9_Present(device, NULL, NULL, NULL, NULL));
    return 1;
}

static int run(BOOL alternate, unsigned frames)
{
    IDirect3D9 *api = NULL;
#ifdef ELISH_DYNAMIC_D3D9
    HMODULE module = NULL;
#endif
    int result = 1;
    HINSTANCE instance = GetModuleHandleW(NULL);
    D3D9ON12_ARGS force = {.Enable9On12 = TRUE};
    D3DADAPTER_IDENTIFIER9 id;
    D3DDISPLAYMODE mode;
    if (GetSystemMetrics(SM_CXSCREEN) < 2 * WIDTH + 64 || GetSystemMetrics(SM_CYSCREEN) < HEIGHT + 64) {
        text("FAIL insufficient space for identical non-overlapping windows\r\n");
        return result;
    }
#ifdef ELISH_DYNAMIC_D3D9
    module = open_d3d9();
    if (!module) goto out;
    D3D9Factory factory = (D3D9Factory)GetProcAddress(module, "Direct3DCreate9On12");
    if (!factory) { field("FAIL GetProcAddress GLE=0x", GetLastError()); goto out; }
    mark("D3D_FACTORY_BEGIN", 0, 0);
    api = factory(D3D_SDK_VERSION, &force, 1);
#else
    mark("D3D_FACTORY_BEGIN", 0, 0);
    api = Direct3DCreate9On12(D3D_SDK_VERSION, &force, 1);
#endif
    if (!api) { text("FAIL Direct3DCreate9On12 returned NULL\r\n"); goto out; }
    mark("D3D_FACTORY_OK", 0, 0);
    HRESULT hr = IDirect3D9_GetAdapterIdentifier(api, 0, 0, &id);
    if (FAILED(hr)) { field("FAIL GetAdapterIdentifier HR=0x", (DWORD)hr); goto out; }
    text("ADAPTER="); text(id.Description); text("\r\n");
    field("VENDOR=0x", id.VendorId); field("DEVICE=0x", id.DeviceId);
    if (id.VendorId != 0x4d4f4351 && id.VendorId != 0x5143 && id.VendorId != 0x17cb) {
        text("FAIL default adapter is not Qualcomm\r\n"); goto out;
    }
    hr = IDirect3D9_GetAdapterDisplayMode(api, 0, &mode);
    if (FAILED(hr)) { field("FAIL GetAdapterDisplayMode HR=0x", (DWORD)hr); goto out; }
    if (mode.Format != D3DFMT_X8R8G8B8 && mode.Format != D3DFMT_A8R8G8B8) {
        text("FAIL unexpected display format\r\n"); goto out;
    }
    if (!register_windows(instance)) goto out;
    for (unsigned slot = 0; slot < 2; ++slot) {
        Target *target = &slots[slot];
        if (!show_target(slot, instance)) goto out;
        mark("DEVICE_PREPARE_BEGIN", 0, slot);
        if (!prepare_target(api, target, mode.Format)) goto out;
        mark("DEVICE_PREPARE_OK", 0, slot);
    }
    for (unsigned slot = 0; slot < 2; ++slot) {
        mark("WARMUP_BEGIN", 0, slot);
        if (!draw(&slots[slot], colors[0], TRUE)) goto out;
        mark("WARMUP_OK", 0, slot);
    }
    if (!GetModuleHandleW(L"d3d9on12.dll") || !GetModuleHandleW(L"qcdx12x86um8250.dll")) {
        text("FAIL expected D3D9On12 and Qualcomm x86 UMD modules\r\n"); goto out;
    }
    text("I9ON12=YES QCDX_X86_UMD=YES\r\n");
    if (!dwell(GetTickCount(), 250)) goto out;
    text(alternate ? "MODE=alternate\r\n" : "MODE=single\r\n");
    field("PID=0x", GetCurrentProcessId());
    for (unsigned index = 0; index < frames; ++index) {
        unsigned slot = alternate ? index & 1 : 0;
        DWORD start = GetTickCount();
        mark("FRAME_BEGIN", index, slot);
        if (!draw(&slots[slot], colors[index % 3], FALSE)) goto out;
        mark("FRAME_OK", index, slot);
        if (!dwell(start, FRAME_MS)) goto out;
    }
    text(frames == FRAMES ? "PASS 60 measured Present calls\r\n" : "PASS 1200 measured Present calls\r\n");
    result = 0;
out:
    for (unsigned slot = 0; slot < 2; ++slot) {
        Target *target = &slots[slot];
        if (target->system) IDirect3DSurface9_Release(target->system);
        if (target->back) IDirect3DSurface9_Release(target->back);
        if (target->device) IDirect3DDevice9_Release(target->device);
        if (target->window) DestroyWindow(target->window);
    }
    if (api) IDirect3D9_Release(api);
#ifdef ELISH_DYNAMIC_D3D9
    if (module) FreeLibrary(module);
#endif
    return result;
}

void entry(void)
{
    const wchar_t *arg = GetCommandLineW();
    if (*arg == L'"') {
        ++arg;
        while (*arg && *arg != L'"') ++arg;
        if (*arg) ++arg;
    } else {
        while (*arg && *arg != L' ' && *arg != L'\t') ++arg;
    }
    while (*arg == L' ' || *arg == L'\t') ++arg;
    if (lstrcmpW(arg, L"single") == 0) ExitProcess(run(FALSE, FRAMES));
    if (lstrcmpW(arg, L"alternate") == 0) ExitProcess(run(TRUE, FRAMES));
    if (lstrcmpW(arg, L"single60") == 0) ExitProcess(run(FALSE, 1200));
    if (lstrcmpW(arg, L"windows") == 0) ExitProcess(run_windows());
#ifdef ELISH_DYNAMIC_D3D9
    if (lstrcmpW(arg, L"loader") == 0) ExitProcess(run_loader());
    text("Usage: context-control-x86.exe single|alternate|single60|windows|loader\r\n");
#else
    text("Usage: context-control-x86.exe single|alternate|single60|windows\r\n");
#endif
    ExitProcess(2);
}
