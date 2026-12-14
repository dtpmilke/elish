#define WIN32_LEAN_AND_MEAN
#define COBJMACROS
#include <windows.h>
#include <shellapi.h>
#include <evntprov.h>
#include <initguid.h>
#include <dxgi.h>
#include <d3d11.h>
#include <d3d11_4.h>

#ifdef _M_X64
int _fltused = 0;
#endif

static HANDLE output;
static const GUID gap_provider = {0xc907307d, 0x3a84, 0x4f16,
                                  {0xb8, 0x26, 0xe2, 0x74, 0xb2, 0xa1, 0xfc, 0x61}};
static REGHANDLE gap_reg;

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

}



#define EARLY_MS 350
#define BEFORE_TASKMGR 16
#define AFTER_TASKMGR 160

typedef struct {
    UINT frame, target, last_shown;
    const char *stage;
    UINT64 start_qpc, stage_qpc, deadline_qpc;
    BOOL active;
} frame_state;

static CRITICAL_SECTION state_lock;
static frame_state state;
static BOOL gap_claimed;
static UINT64 frequency;
static DWORD main_tid;
static WCHAR gap_tmp[MAX_PATH], gap_path[MAX_PATH], ui_path[MAX_PATH];

static UINT64 now_qpc(void)
{
    LARGE_INTEGER t;
    QueryPerformanceCounter(&t);
    return (UINT64)t.QuadPart;
}

static BOOL join_path(WCHAR *out, const WCHAR *dir, const WCHAR *name)
{
    int n = lstrlenW(dir), m = lstrlenW(name);
    if (!n || n + m + 2 > MAX_PATH) return FALSE;
    for (int i = 0; i < n; ++i) out[i] = dir[i];
    if (out[n-1] != L'\\' && out[n-1] != L'/') out[n++] = L'\\';
    for (int j = 0; j <= m; ++j) out[n+j] = name[j];
    return TRUE;
}

static char *append_text(char *p, const char *s)
{
    while (*s) *p++ = *s++;
    return p;
}

static char *append_number(char *p, UINT64 n)
{
    char digits[20];
    unsigned int len = 0;
    do {
        digits[len++] = (char)('0' + (n % 10));
        n /= 10;
    } while (n);
    while (len) *p++ = digits[--len];
    return p;
}

static char *field(char *p, const char *name, UINT64 value)
{
    return append_number(append_text(p, name), value);
}

static void publish(const frame_state *f, UINT64 detected, const char *reason, HRESULT hr)
{
    char message[512];
    char *p = append_text(message, "reason=");
    p = append_text(p, reason);
    p = append_text(p, " stage=");
    p = append_text(p, f->stage);
    p = field(p, " frame=", f->frame);
    p = field(p, " target=", f->target);
    p = field(p, " last_shown=", f->last_shown);
    p = field(p, " pid=", GetCurrentProcessId());
    p = field(p, " tid=", main_tid);
    p = field(p, " start_qpc=", f->start_qpc);
    p = field(p, " stage_qpc=", f->stage_qpc);
    p = field(p, " detected_qpc=", detected);
    p = field(p, " qpc_frequency=", frequency);
    p = field(p, " threshold_ms=", EARLY_MS);
    p = field(p, " hr_u32=", (UINT)hr);
    if (gap_reg) {
        WCHAR payload[512];
        unsigned int len = (unsigned int)(p - message);
        for (unsigned int i = 0; i < len; ++i) payload[i] = (WCHAR)message[i];
        payload[len] = 0;
        EventWriteString(gap_reg, 4, 1, payload);
    }
    p = append_text(p, "\r\n");
    DWORD written, size = (DWORD)(p - message);
    HANDLE h = CreateFileW(gap_tmp, GENERIC_WRITE, FILE_SHARE_READ, NULL, CREATE_NEW,
                           FILE_ATTRIBUTE_NORMAL, NULL);
    if (h == INVALID_HANDLE_VALUE) ExitProcess(4);
    BOOL ok = WriteFile(h, message, size, &written, NULL) && written == size;
    CloseHandle(h);
    if (!ok || !MoveFileExW(gap_tmp, gap_path, 0)) ExitProcess(4);
    WriteFile(GetStdHandle(STD_OUTPUT_HANDLE), message, size, &written, NULL);
}

// Call under state_lock. Each run publishes exactly one immutable marker.
static void check_gap(UINT64 now, const char *reason, HRESULT hr)
{
    if (!state.active || gap_claimed || (!reason && now < state.deadline_qpc)) return;
    gap_claimed = TRUE;
    publish(&state, now, reason ? reason : "deadline", hr);
}

static DWORD WINAPI monitor(void *unused)
{
    (void)unused;
    for (;;) {
        EnterCriticalSection(&state_lock);
        check_gap(now_qpc(), NULL, S_OK);
        BOOL done = gap_claimed;
        LeaveCriticalSection(&state_lock);
        if (done) return 0;
        Sleep(5);
    }
}

static void start_frame(UINT frame, UINT target, UINT last_shown, const char *stage)
{
    EnterCriticalSection(&state_lock);
    UINT64 t = now_qpc();
    state = (frame_state){frame, target, last_shown, stage, t, t,
                          t + frequency * EARLY_MS / 1000, TRUE};
    LeaveCriticalSection(&state_lock);
    key64("frame=", frame); key64(" expected=", target); mark(" begin", S_OK);
}

static BOOL transition(const char *next, HRESULT hr)
{
    EnterCriticalSection(&state_lock);
    UINT64 t = now_qpc();
    check_gap(t, hr == S_OK ? NULL : "api_status", hr);
    BOOL ok = !gap_claimed;
    if (next) { state.stage = next; state.stage_qpc = t; }
    else state.active = FALSE;
    LeaveCriticalSection(&state_lock);
    return ok;
}

static BOOL WINAPI find_taskmgr(HWND window, LPARAM ctx)
{
    if (!IsWindowVisible(window)) return TRUE;
    DWORD pid = 0;
    GetWindowThreadProcessId(window, &pid);
    HANDLE process = OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, FALSE, pid);
    if (!process) return TRUE;
    WCHAR path[MAX_PATH];
    DWORD n = MAX_PATH;
    BOOL ok = QueryFullProcessImageNameW(process, 0, path, &n);
    CloseHandle(process);
    const WCHAR suffix[] = L"\\Taskmgr.exe";
    int len = (int)(sizeof(suffix)/sizeof(suffix[0])) - 1;
    if (ok && n >= (DWORD)len && CompareStringOrdinal(path+n-len, len, suffix, len, TRUE) == CSTR_EQUAL) {
        *(DWORD *)ctx = pid;
        return FALSE;
    }
    return TRUE;
}

static DWORD taskmgr_window(void)
{
    DWORD pid = 0;
    EnumWindows(find_taskmgr, (LPARAM)&pid);
    return pid;
}

static void ui_record(HANDLE h, const char *event, DWORD value)
{
    char line[160];
    char *p = append_text(line, event);
    p = field(p, " value=", value);
    p = field(p, " qpc=", now_qpc());
    p = append_text(p, "\r\n");
    DWORD written;
    WriteFile(h, line, (DWORD)(p-line), &written, NULL);
}

static DWORD WINAPI taskmgr_thread(void *unused)
{
    (void)unused;
    HANDLE h = CreateFileW(ui_path, GENERIC_WRITE, FILE_SHARE_READ, NULL, CREATE_NEW, FILE_ATTRIBUTE_NORMAL, NULL);
    if (h == INVALID_HANDLE_VALUE) return 1;
    WCHAR dir[MAX_PATH], path[MAX_PATH];
    UINT n = GetSystemDirectoryW(dir, MAX_PATH);
    DWORD rc = 1;
    if (n && n < MAX_PATH && join_path(path, dir, L"Taskmgr.exe")) {
        STARTUPINFOW si = { .cb = sizeof(si) };
        PROCESS_INFORMATION pi;
        ui_record(h, "launch_begin", 0);
        if (CreateProcessW(path, NULL, NULL, NULL, FALSE, 0, NULL, NULL, &si, &pi)) {
            ui_record(h, "launch_pid", pi.dwProcessId);
            CloseHandle(pi.hThread); CloseHandle(pi.hProcess);
            for (UINT i = 0; i < 100; ++i) {
                DWORD pid = taskmgr_window();
                if (pid) {
                    ui_record(h, "visible_pid", pid);
                    rc = 0;
                    break;
                }
                Sleep(150);
            }
        } else ui_record(h, "launch_error", GetLastError());
    }
    CloseHandle(h);
    return rc;
}
#define TRY(label, expr) do { hr = (expr); mark(label, hr); \
    if (FAILED(hr)) return fail(label, hr, device); } while (0)

static int run(void)
{
    HRESULT hr;
    ID3D11Device *device = NULL;
    ID3D11DeviceContext *ctx;
    ID3D11DeviceContext4 *ctx4;
    ID3D11Device5 *dev5;
    ID3D11Fence *fence;
    DWORD session;
    if (!ProcessIdToSessionId(GetCurrentProcessId(), &session) || !session)
        return fail("interactive desktop required", E_ACCESSDENIED, NULL);
    if (taskmgr_window()) return fail("taskmgr already visible", E_UNEXPECTED, NULL);

    IDXGIAdapter1 *adapter;
    TRY("select Adreno", select_adapter(&adapter));
    D3D_FEATURE_LEVEL level;
    TRY("D3D11CreateDevice", D3D11CreateDevice((IDXGIAdapter *)adapter, D3D_DRIVER_TYPE_UNKNOWN,
        NULL, 0, NULL, 0, D3D11_SDK_VERSION, &device, &level, &ctx));
    IDXGIFactory2 *factory;
    TRY("GetFactory2", IDXGIAdapter1_GetParent(adapter, &IID_IDXGIFactory2, (void **)&factory));
    HINSTANCE instance = GetModuleHandleW(NULL);
    WNDCLASSW wc = { .lpfnWndProc = DefWindowProcW, .hInstance = instance,
                      .lpszClassName = L"ElishFrameSeries" };
    if (!RegisterClassW(&wc)) return fail("RegisterClass", HRESULT_FROM_WIN32(GetLastError()), device);
    HWND hwnd = CreateWindowExW(WS_EX_TOPMOST, wc.lpszClassName, L"r13 frame series",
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


    TRY("query device5", ID3D11Device_QueryInterface(device, &IID_ID3D11Device5, (void **)&dev5));
    TRY("query context4", ID3D11DeviceContext_QueryInterface(ctx, &IID_ID3D11DeviceContext4, (void **)&ctx4));
    TRY("create application fence", ID3D11Device5_CreateFence(dev5, 0, D3D11_FENCE_FLAG_NONE,
                                                             &IID_ID3D11Fence, (void **)&fence));
    UINT last_shown;
    TRY("GetLastPresentCount baseline", IDXGISwapChain1_GetLastPresentCount(swap, &last_shown));
    HANDLE taskmgr = NULL;
    for (UINT frame = 1; frame <= BEFORE_TASKMGR + AFTER_TASKMGR; ++frame) {
        UINT target = last_shown + 1u;
        start_frame(frame, target, last_shown, "window_dispatch");
        if (frame == BEFORE_TASKMGR + 1) {
            mark("taskmgr launch requested", S_OK);
            taskmgr = CreateThread(NULL, 0, taskmgr_thread, NULL, 0, NULL);
            if (!taskmgr) return fail("start taskmgr launcher", HRESULT_FROM_WIN32(GetLastError()), device);
        }
        MSG msg;
        while (PeekMessageW(&msg, NULL, 0, 0, PM_REMOVE)) DispatchMessageW(&msg);
        if (!transition("clear", S_OK)) break;
        FLOAT color[4] = {(FLOAT)(frame % 13)/13, (FLOAT)(frame % 3)/3,
                          (FLOAT)(frame % 7)/7, 1.0f};
        ID3D11DeviceContext_ClearRenderTargetView(ctx, view, color);
        if (!transition("signal", S_OK)) break;
        hr = ID3D11DeviceContext4_Signal(ctx4, fence, frame);
        if (!transition("flush", hr)) break;
        ID3D11DeviceContext_Flush(ctx);
        if (!transition("fence", S_OK)) break;
        UINT64 value;
        do {
            value = ID3D11Fence_GetCompletedValue(fence);
            if (value >= frame) break;
            Sleep(2);
            EnterCriticalSection(&state_lock);
            BOOL stop = gap_claimed;
            LeaveCriticalSection(&state_lock);
            if (stop) goto gap;
        } while (TRUE);
        key64("frame=", frame); key64(" fence_value=", value); mark(" fence returned", S_OK);
        if (!transition("present", value == ~(UINT64)0 ? DXGI_ERROR_DEVICE_REMOVED : S_OK)) break;
        key64("frame=", frame); mark(" present begin", S_OK);
        hr = IDXGISwapChain1_Present(swap, 1, 0);
        key64("frame=", frame); mark(" present returned", hr);
        if (!transition("present_count", hr)) break;
        UINT accepted;
        hr = IDXGISwapChain1_GetLastPresentCount(swap, &accepted);
        if (hr == S_OK) { key64("frame=", frame); key64(" accepted=", accepted); log_text("\r\n"); }
        if (!transition("statistics", hr != S_OK ? hr : accepted == target ? S_OK : E_UNEXPECTED)) break;
        DXGI_FRAME_STATISTICS stats;
        for (;;) {
            hr = IDXGISwapChain1_GetFrameStatistics(swap, &stats);
            if (hr == S_OK && stats.PresentCount == target) break;
            if (FAILED(hr) && hr != DXGI_ERROR_FRAME_STATISTICS_DISJOINT && hr != DXGI_ERROR_WAS_STILL_DRAWING) {
                transition(NULL, hr);
                goto gap;
            }
            EnterCriticalSection(&state_lock);
            BOOL stop = gap_claimed;
            LeaveCriticalSection(&state_lock);
            if (stop) goto gap;
            Sleep(2);
        }
        BOOL on_time = transition(NULL, S_OK);
        key64("frame=", frame); key64(" statistics_present=", stats.PresentCount);
        key64(" refresh=", stats.PresentRefreshCount); key64(" sync_qpc=", (UINT64)stats.SyncQPCTime.QuadPart);
        mark(" shown", S_OK);
        if (!on_time) break;
        last_shown = target;
        if (frame == BEFORE_TASKMGR + AFTER_TASKMGR) {
            DestroyWindow(hwnd);
            DWORD ui_exit;
            if (WaitForSingleObject(taskmgr, 0) != WAIT_OBJECT_0 ||
                !GetExitCodeThread(taskmgr, &ui_exit) || ui_exit)
                return fail("taskmgr window unobserved", E_FAIL, device);
            CloseHandle(taskmgr);
            mark("series complete", S_OK);
            return 0;
        }
        Sleep(75);
    }
gap:
    mark("series stopped at first gap", S_OK);
    FlushFileBuffers(output);
    // Keep outstanding GPU resources and the client alive for the host's KD snapshot.
    Sleep(12000);
    return 2;
}

static int write_resumed(const WCHAR *run_id)
{
    WCHAR text[] = L"kd_resumed run=00000000000000000000000000000000";
    const int prefix = (int)(sizeof(text)/sizeof(text[0])) - 33;
    if (lstrlenW(run_id) != 32) return 1;
    for (int i = 0; i < 32; ++i) {
        WCHAR c = run_id[i];
        if (!((c >= L'0' && c <= L'9') || (c >= L'a' && c <= L'f'))) return 1;
        text[prefix+i] = c;
    }
    REGHANDLE provider;
    if (EventRegister(&gap_provider, NULL, NULL, &provider) != ERROR_SUCCESS) return 5;
    BOOL sent = EventProviderEnabled(provider, 4, 1) &&
                EventWriteString(provider, 4, 1, text) == ERROR_SUCCESS;
    EventUnregister(provider);
    return sent ? 0 : 5;
}

void entry(void)
{
    int argc = 0;
    WCHAR **argv = CommandLineToArgvW(GetCommandLineW(), &argc);
    if (!argv || (argc != 2 && argc != 3)) ExitProcess(1);
    if (CompareStringOrdinal(argv[1], -1, L"--resume-etw", -1, FALSE) == CSTR_EQUAL) {
        int code = argc == 3 ? write_resumed(argv[2]) : 1;
        LocalFree(argv);
        ExitProcess((UINT)code);
    }
    BOOL self_test = argc == 3;
    BOOL simulate_delay = self_test && CompareStringOrdinal(argv[2], -1, L"--self-test", -1, FALSE) == CSTR_EQUAL;
    BOOL simulate_api = self_test && CompareStringOrdinal(argv[2], -1, L"--self-test-api", -1, FALSE) == CSTR_EQUAL;
    BOOL simulate_ok = self_test && CompareStringOrdinal(argv[2], -1, L"--self-test-ok", -1, FALSE) == CSTR_EQUAL;
    if (self_test && !(simulate_delay || simulate_api || simulate_ok)) ExitProcess(1);
    WCHAR path[MAX_PATH];
    if (!join_path(path, argv[1], L"series.log") || !join_path(gap_tmp, argv[1], L".first-gap.tmp") ||
        !join_path(gap_path, argv[1], L"first-gap.txt") || !join_path(ui_path, argv[1], L"taskmgr.log")) ExitProcess(1);
    LocalFree(argv);
    output = CreateFileW(path, GENERIC_WRITE, FILE_SHARE_READ, NULL, CREATE_NEW, FILE_ATTRIBUTE_NORMAL, NULL);
    if (output == INVALID_HANDLE_VALUE) ExitProcess(1);
    LARGE_INTEGER qpf;
    if (!QueryPerformanceFrequency(&qpf)) ExitProcess(1);
    frequency = (UINT64)qpf.QuadPart;
    main_tid = GetCurrentThreadId();
    key64("pid=", GetCurrentProcessId()); key64(" tid=", main_tid);
    key64(" qpc_frequency=", frequency); mark(" started", S_OK);
    ULONG etw_status = EventRegister(&gap_provider, NULL, NULL, &gap_reg);
    key64("etw_register_status=", etw_status); log_text("\r\n");
    InitializeCriticalSection(&state_lock);
    HANDLE worker = CreateThread(NULL, 0, monitor, NULL, 0, NULL);
    if (!worker) ExitProcess(1);
    int rc;
    if (self_test) {
        start_frame(1, 17, 16, "clear");
        if (!transition(NULL, S_OK)) ExitProcess(1);
        start_frame(2, 18, 17, "clear");
        if (!transition("present", S_OK)) ExitProcess(1);
        if (simulate_api) transition(NULL, DXGI_ERROR_DEVICE_REMOVED);
        if (simulate_ok) {
            if (!transition(NULL, S_OK)) ExitProcess(1);
            Sleep(EARLY_MS + 75);
            rc = gap_claimed ? 1 : 0;
        } else {
            rc = WaitForSingleObject(worker, 2000) == WAIT_OBJECT_0 && gap_claimed ? 2 : 1;
        }
    } else {
        rc = run();
    }
    CloseHandle(worker);
    if (gap_reg) EventUnregister(gap_reg);
    FlushFileBuffers(output);
    CloseHandle(output);
    ExitProcess((UINT)rc);
}






