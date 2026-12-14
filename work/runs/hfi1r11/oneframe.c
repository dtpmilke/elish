#define WIN32_LEAN_AND_MEAN
#define COBJMACROS
#include <windows.h>
#include <initguid.h>
#include <dxgi.h>
#include <d3d11.h>
#include <d3d11_4.h>

static HANDLE output;

static void log_bytes(const char *s, DWORD size)
{
    DWORD written;
    WriteFile(output, s, size, &written, NULL);
}

static void log_text(const char *s)
{
    log_bytes(s, (DWORD)lstrlenA(s));
}

static void log_hex(UINT value)
{
    char hex[] = "0x00000000";
    for (int digit = 9; digit >= 2; --digit) {
        hex[digit] = "0123456789abcdef"[value & 15];
        value >>= 4;
    }
    log_text(hex);
}

static int fail(const char *stage, HRESULT hr, ID3D11Device *device)
{
    log_text("FAIL ");
    log_text(stage);
    log_text(" hr=");
    log_hex((UINT)hr);
    if (device) {
        log_text(" removed_reason=");
        log_hex((UINT)ID3D11Device_GetDeviceRemovedReason(device));
    }
    log_text("\r\n");
    return 1;
}

static BOOL contains_adreno(const WCHAR *name)
{
    const WCHAR token[] = L"Adreno";
    int length = lstrlenW(name);
    for (int i = 0; i <= length - 6; ++i) {
        if (CompareStringOrdinal(name + i, 6, token, 6, TRUE) == CSTR_EQUAL)
            return TRUE;
    }
    return FALSE;
}

static HRESULT select_adapter(IDXGIAdapter1 **selected)
{
    IDXGIFactory1 *factory;
    HRESULT hr = CreateDXGIFactory1(&IID_IDXGIFactory1, (void **)&factory);
    if (FAILED(hr)) return hr;

    *selected = NULL;
    for (UINT i = 0; ; ++i) {
        IDXGIAdapter1 *adapter;
        hr = IDXGIFactory1_EnumAdapters1(factory, i, &adapter);
        if (hr == DXGI_ERROR_NOT_FOUND) {
            IDXGIFactory1_Release(factory);
            return *selected ? S_OK : hr;
        }
        if (FAILED(hr)) return hr;

        DXGI_ADAPTER_DESC1 desc;
        hr = IDXGIAdapter1_GetDesc1(adapter, &desc);
        if (FAILED(hr)) return hr;
        char description[512];
        log_text("adapter ");
        if (WideCharToMultiByte(CP_UTF8, 0, desc.Description, -1, description,
                                sizeof(description), NULL, NULL))
            log_text(description);
        log_text(" vendor=");
        log_hex(desc.VendorId);
        log_text(" device=");
        log_hex(desc.DeviceId);
        log_text(" flags=");
        log_hex(desc.Flags);
        log_text(" luid=");
        log_hex((UINT)desc.AdapterLuid.HighPart);
        log_text("/");
        log_hex(desc.AdapterLuid.LowPart);
        log_text("\r\n");

        BOOL qualcomm = desc.VendorId == 0x5143 || desc.VendorId == 0x17cb;
        if ((qualcomm || contains_adreno(desc.Description)) &&
            !(desc.Flags & (DXGI_ADAPTER_FLAG_SOFTWARE | DXGI_ADAPTER_FLAG_REMOTE))) {
            if (*selected) {
                log_text("Multiple Qualcomm/Adreno hardware adapters\r\n");
                return E_FAIL;
            }
            *selected = adapter;
            log_text("Selected Qualcomm/Adreno candidate\r\n");
        } else {
            IDXGIAdapter1_Release(adapter);
        }
    }
}



static void key64(const char *name, UINT64 value)
{
    char hex[17] = {0};
    for (int i = 15; i >= 0; --i) {
        hex[i] = "0123456789abcdef"[value & 15];
        value >>= 4;
    }
    log_text(name);
    log_text(hex);
}

static void mark(const char *stage, HRESULT hr)
{
    LARGE_INTEGER qpc;
    QueryPerformanceCounter(&qpc);
    log_text(stage);
    key64(" qpc=", (UINT64)qpc.QuadPart);
    log_text(" hr=");
    log_hex((UINT)hr);
    log_text("\r\n");
    if (GetFileType(output) == FILE_TYPE_DISK) FlushFileBuffers(output);
}

static DWORD WINAPI deadline_thread(void *unused)
{
    (void)unused;
    Sleep(45000);
    log_text("oneframe watchdog: 45s elapsed; last returned stage is in log\r\n");
    if (GetFileType(output) == FILE_TYPE_DISK) FlushFileBuffers(output);
    ExitProcess(3);
    return 0;
}

static BOOL unavailable(HRESULT hr)
{
    return hr == E_NOINTERFACE || hr == E_NOTIMPL || hr == DXGI_ERROR_UNSUPPORTED;
}

#define TRY(label, expr) do { hr = (expr); mark(label, hr); \
    if (FAILED(hr)) return fail(label, hr, device); } while (0)

static int run(void)
{
    HRESULT hr;
    ID3D11Device *device = NULL;
    ID3D11DeviceContext *ctx;
    ID3D11DeviceContext4 *ctx4 = NULL;
    ID3D11Device5 *dev5 = NULL;
    ID3D11Fence *fence = NULL;
    ID3D11Query *query = NULL;
    DWORD session;
    if (!ProcessIdToSessionId(GetCurrentProcessId(), &session) || !session)
        return fail("interactive desktop required", E_ACCESSDENIED, NULL);
    HANDLE watchdog = CreateThread(NULL, 0, deadline_thread, NULL, 0, NULL);
    if (!watchdog) return fail("watchdog", HRESULT_FROM_WIN32(GetLastError()), NULL);
    CloseHandle(watchdog);
    LARGE_INTEGER frequency;
    QueryPerformanceFrequency(&frequency);
    key64("pid=", GetCurrentProcessId());
    key64(" qpc_frequency=", (UINT64)frequency.QuadPart);
    log_text("\r\n");

    IDXGIAdapter1 *adapter;
    TRY("select Adreno", select_adapter(&adapter));
    D3D_FEATURE_LEVEL level;
    TRY("D3D11CreateDevice", D3D11CreateDevice((IDXGIAdapter *)adapter, D3D_DRIVER_TYPE_UNKNOWN,
        NULL, 0, NULL, 0, D3D11_SDK_VERSION, &device, &level, &ctx));
    IDXGIFactory2 *factory;
    TRY("GetFactory2", IDXGIAdapter1_GetParent(adapter, &IID_IDXGIFactory2, (void **)&factory));
    HINSTANCE instance = GetModuleHandleW(NULL);
    WNDCLASSW wc = { .lpfnWndProc = DefWindowProcW, .hInstance = instance,
                      .lpszClassName = L"ElishOneFrame" };
    if (!RegisterClassW(&wc)) return fail("RegisterClass", HRESULT_FROM_WIN32(GetLastError()), device);
    HWND hwnd = CreateWindowExW(WS_EX_TOPMOST, wc.lpszClassName, L"r11 one frame",
                                WS_OVERLAPPEDWINDOW, 60, 60, 640, 480, NULL, NULL, instance, NULL);
    if (!hwnd) return fail("CreateWindow", HRESULT_FROM_WIN32(GetLastError()), device);
    ShowWindow(hwnd, SW_SHOWNORMAL);
    DXGI_SWAP_CHAIN_DESC1 desc = { .Format = DXGI_FORMAT_R8G8B8A8_UNORM, .SampleDesc.Count = 1,
        .BufferUsage = DXGI_USAGE_RENDER_TARGET_OUTPUT, .BufferCount = 2,
        .SwapEffect = DXGI_SWAP_EFFECT_FLIP_DISCARD };
    IDXGISwapChain1 *swap;
    TRY("CreateSwapChainForHwnd", IDXGIFactory2_CreateSwapChainForHwnd(factory, (IUnknown *)device,
        hwnd, &desc, NULL, NULL, &swap));
    key64("swap=", (UINT_PTR)swap); key64(" hwnd=", (UINT_PTR)hwnd); log_text("\r\n");
    ID3D11Texture2D *buffer;
    ID3D11RenderTargetView *view;
    TRY("GetBuffer", IDXGISwapChain1_GetBuffer(swap, 0, &IID_ID3D11Texture2D, (void **)&buffer));
    TRY("CreateRTV", ID3D11Device_CreateRenderTargetView(device, (ID3D11Resource *)buffer, NULL, &view));

    hr = ID3D11Device_QueryInterface(device, &IID_ID3D11Device5, (void **)&dev5);
    mark("query device5", hr);
    if (SUCCEEDED(hr)) {
        hr = ID3D11DeviceContext_QueryInterface(ctx, &IID_ID3D11DeviceContext4, (void **)&ctx4);
        mark("query context4", hr);
    }
    if (SUCCEEDED(hr)) {
        hr = ID3D11Device5_CreateFence(dev5, 0, D3D11_FENCE_FLAG_NONE, &IID_ID3D11Fence, (void **)&fence);
        mark("create application fence initially 0", hr);
    }
    if (FAILED(hr)) {
        if (!unavailable(hr)) return fail("create application fence", hr, device);
        D3D11_QUERY_DESC q = { .Query = D3D11_QUERY_EVENT };
        TRY("fallback D3D11_QUERY_EVENT", ID3D11Device_CreateQuery(device, &q, &query));
    }

    UINT before, target;
    TRY("GetLastPresentCount baseline", IDXGISwapChain1_GetLastPresentCount(swap, &before));
    const FLOAT green[4] = {0.08f, 0.84f, 0.28f, 1.0f};
    mark("clear begin", S_OK);
    ID3D11DeviceContext_ClearRenderTargetView(ctx, view, green);
    mark("clear returned", S_OK);
    if (fence) {
        TRY("signal application fence value 1", ID3D11DeviceContext4_Signal(ctx4, fence, 1));
    } else {
        ID3D11DeviceContext_End(ctx, (ID3D11Asynchronous *)query);
        mark("event query queued", S_OK);
    }
    ID3D11DeviceContext_Flush(ctx);
    mark("flush returned", S_OK);
    BOOL completed = FALSE;
    ULONGLONG deadline = GetTickCount64() + 5000;
    do {
        if (fence) {
            UINT64 value = ID3D11Fence_GetCompletedValue(fence);
            if (value == ~(UINT64)0) return fail("fence device removed", DXGI_ERROR_DEVICE_REMOVED, device);
            completed = value == 1;
        } else {
            BOOL ready = FALSE;
            hr = ID3D11DeviceContext_GetData(ctx, (ID3D11Asynchronous *)query, &ready, sizeof(ready),
                                             D3D11_ASYNC_GETDATA_DONOTFLUSH);
            if (FAILED(hr)) return fail("GetData EVENT", hr, device);
            completed = hr == S_OK && ready;
        }
        if (!completed) Sleep(5);
    } while (!completed && GetTickCount64() < deadline);
    mark(fence ? "pre-present fence 1" : "pre-present query", completed ? S_OK : HRESULT_FROM_WIN32(WAIT_TIMEOUT));

    mark("only Present begin", S_OK);
    hr = IDXGISwapChain1_Present(swap, 1, 0);
    mark("only Present returned", hr);
    if (hr != S_OK) return fail("Present not accepted", hr, device);
    TRY("GetLastPresentCount accepted", IDXGISwapChain1_GetLastPresentCount(swap, &target));
    key64("baseline=", before); key64(" accepted=", target); log_text("\r\n");
    if (target != before + 1u) return fail("present count discontinuity", E_UNEXPECTED, device);

    BOOL displayed = FALSE;
    deadline = GetTickCount64() + 8000;
    HRESULT previous = E_PENDING;
    UINT previous_count = ~0u;
    do {
        MSG message;
        while (PeekMessageW(&message, NULL, 0, 0, PM_REMOVE)) DispatchMessageW(&message);
        DXGI_FRAME_STATISTICS stats;
        hr = IDXGISwapChain1_GetFrameStatistics(swap, &stats);
        if (previous != hr || (hr == S_OK && stats.PresentCount != previous_count)) {
            mark("GetFrameStatistics", hr);
            if (hr == S_OK) {
                key64("statistics_present=", stats.PresentCount);
                key64(" refresh=", stats.PresentRefreshCount);
                key64(" sync_qpc=", (UINT64)stats.SyncQPCTime.QuadPart);
                log_text("\r\n");
                previous_count = stats.PresentCount;
            }
            previous = hr;
        }
        if (hr == S_OK && stats.PresentCount == target) { displayed = TRUE; break; }
        if (FAILED(hr) && hr != DXGI_ERROR_FRAME_STATISTICS_DISJOINT && hr != DXGI_ERROR_WAS_STILL_DRAWING)
            return fail("statistics unavailable", hr, device);
        Sleep(10);
    } while (GetTickCount64() < deadline);
    mark("matching DXGI present statistics", displayed ? S_OK : HRESULT_FROM_WIN32(WAIT_TIMEOUT));
    DestroyWindow(hwnd);
    return completed && displayed ? 0 : 2;
}

void entry(void)
{
    output = GetStdHandle(STD_OUTPUT_HANDLE);
    ExitProcess(run());
}
