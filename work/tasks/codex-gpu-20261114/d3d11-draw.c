#define WIN32_LEAN_AND_MEAN
#define COBJMACROS
#include <windows.h>
#include <initguid.h>
#include <dxgi.h>
#include <d3d11.h>
#include <d3dcompiler.h>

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

#ifndef ELISH_PRESENT
static const char shaders[] =
    "float4 vs(uint id : SV_VertexID) : SV_Position {"
    "  float2 p = id == 0 ? float2(-1,1) : (id == 1 ? float2(3,1) : float2(-1,-3));"
    "  return float4(p,0,1);"
    "}"
    "cbuffer Params : register(b0) { uint phase; };"
    "float4 ps(float4 p : SV_Position) : SV_Target {"
    "  return (((uint)p.x ^ (uint)p.y ^ phase) & 1)"
    "    ? float4(1,0,0,1) : float4(0,1,0,1);"
    "}";

static HRESULT compile_shader(const char *entry, const char *target, ID3DBlob **code)
{
    ID3DBlob *errors = NULL;
    HRESULT hr = D3DCompile(shaders, sizeof(shaders)-1, "draw.hlsl", NULL, NULL,
                            entry, target, D3DCOMPILE_ENABLE_STRICTNESS, 0, code, &errors);
    if (errors) {
        log_bytes(ID3D10Blob_GetBufferPointer(errors), (DWORD)ID3D10Blob_GetBufferSize(errors));
        ID3D10Blob_Release(errors);
    }
    return hr;
}

#define CHECK(stage, expression) do { \
    HRESULT result = (expression); \
    if (FAILED(result)) return fail(stage, result, device); \
} while (0)

static int run(void)
{
    ID3D11Device *device = NULL;
    ID3DBlob *vs_code, *ps_code;
    CHECK("compile vs_5_0", compile_shader("vs", "vs_5_0", &vs_code));
    CHECK("compile ps_5_0", compile_shader("ps", "ps_5_0", &ps_code));
    log_text("Shaders compiled\r\n");

    IDXGIAdapter1 *adapter;
    CHECK("select Qualcomm/Adreno", select_adapter(&adapter));
    ID3D11DeviceContext *ctx;
    D3D_FEATURE_LEVEL actual, requested = D3D_FEATURE_LEVEL_11_0;
    log_text("Creating D3D11 device\r\n");
    CHECK("D3D11CreateDevice",
          D3D11CreateDevice((IDXGIAdapter *)adapter, D3D_DRIVER_TYPE_UNKNOWN, NULL, 0,
                            &requested, 1, D3D11_SDK_VERSION, &device, &actual, &ctx));
    log_text("feature_level=");
    log_hex(actual);
    log_text("\r\n");

    ID3D11VertexShader *vs;
    ID3D11PixelShader *ps;
    CHECK("CreateVertexShader",
          ID3D11Device_CreateVertexShader(device, ID3D10Blob_GetBufferPointer(vs_code),
                                         ID3D10Blob_GetBufferSize(vs_code), NULL, &vs));
    CHECK("CreatePixelShader",
          ID3D11Device_CreatePixelShader(device, ID3D10Blob_GetBufferPointer(ps_code),
                                        ID3D10Blob_GetBufferSize(ps_code), NULL, &ps));

    enum { width = 64, height = 64, frames = 8 };
    D3D11_TEXTURE2D_DESC texture = {0};
    texture.Width = width;
    texture.Height = height;
    texture.MipLevels = texture.ArraySize = texture.SampleDesc.Count = 1;
    texture.Format = DXGI_FORMAT_R8G8B8A8_UNORM;
    texture.BindFlags = D3D11_BIND_RENDER_TARGET;
    ID3D11Texture2D *target, *staging;
    CHECK("CreateTexture2D target", ID3D11Device_CreateTexture2D(device, &texture, NULL, &target));
    ID3D11RenderTargetView *rtv;
    CHECK("CreateRenderTargetView",
          ID3D11Device_CreateRenderTargetView(device, (ID3D11Resource *)target, NULL, &rtv));
    texture.Usage = D3D11_USAGE_STAGING;
    texture.BindFlags = 0;
    texture.CPUAccessFlags = D3D11_CPU_ACCESS_READ;
    CHECK("CreateTexture2D staging", ID3D11Device_CreateTexture2D(device, &texture, NULL, &staging));

    D3D11_BUFFER_DESC cb_desc = {0};
    cb_desc.ByteWidth = 16;
    cb_desc.BindFlags = D3D11_BIND_CONSTANT_BUFFER;
    ID3D11Buffer *cb;
    CHECK("CreateBuffer", ID3D11Device_CreateBuffer(device, &cb_desc, NULL, &cb));
    D3D11_RASTERIZER_DESC raster = {0};
    raster.FillMode = D3D11_FILL_SOLID;
    raster.CullMode = D3D11_CULL_NONE;
    raster.DepthClipEnable = TRUE;
    ID3D11RasterizerState *raster_state;
    CHECK("CreateRasterizerState",
          ID3D11Device_CreateRasterizerState(device, &raster, &raster_state));
    D3D11_VIEWPORT vp = {0, 0, width, height, 0, 1};
    ID3D11DeviceContext_RSSetState(ctx, raster_state);
    ID3D11DeviceContext_RSSetViewports(ctx, 1, &vp);
    ID3D11DeviceContext_IASetPrimitiveTopology(ctx, D3D11_PRIMITIVE_TOPOLOGY_TRIANGLELIST);
    ID3D11DeviceContext_VSSetShader(ctx, vs, NULL, 0);
    ID3D11DeviceContext_PSSetShader(ctx, ps, NULL, 0);
    ID3D11DeviceContext_PSSetConstantBuffers(ctx, 0, 1, &cb);

    const FLOAT clear[] = {0, 0, 1, 1};
    for (UINT frame = 0; frame < frames; ++frame) {
        UINT params[4] = {frame & 1, 0, 0, 0};
        log_text("Draw frame=");
        log_hex(frame + 1);
        log_text("\r\n");
        ID3D11DeviceContext_UpdateSubresource(ctx, (ID3D11Resource *)cb, 0, NULL, params, 0, 0);
        ID3D11DeviceContext_OMSetRenderTargets(ctx, 1, &rtv, NULL);
        ID3D11DeviceContext_ClearRenderTargetView(ctx, rtv, clear);
        ID3D11DeviceContext_Draw(ctx, 3, 0);
        ID3D11DeviceContext_OMSetRenderTargets(ctx, 0, NULL, NULL);
        ID3D11DeviceContext_CopyResource(ctx, (ID3D11Resource *)staging, (ID3D11Resource *)target);
        ID3D11DeviceContext_Flush(ctx);

        D3D11_MAPPED_SUBRESOURCE mapped;
        ULONGLONG start = GetTickCount64();
        HRESULT hr;
        do {
            hr = ID3D11DeviceContext_Map(ctx, (ID3D11Resource *)staging, 0, D3D11_MAP_READ,
                                         D3D11_MAP_FLAG_DO_NOT_WAIT, &mapped);
            if (hr != DXGI_ERROR_WAS_STILL_DRAWING) break;
            Sleep(10);
        } while (GetTickCount64() - start < 5000);
        if (FAILED(hr)) return fail("staging Map", hr, device);

        for (UINT y = 0; y < height; ++y) {
            const BYTE *row = (const BYTE *)mapped.pData + y * mapped.RowPitch;
            for (UINT x = 0; x < width; ++x) {
                const BYTE *p = row + x * 4;
                BOOL red = (x ^ y ^ frame) & 1;
                if (p[0] == (red ? 255 : 0) && p[1] == (red ? 0 : 255) &&
                    p[2] == 0 && p[3] == 255) continue;
                log_text("FAIL pixel x=");
                log_hex(x);
                log_text(" y=");
                log_hex(y);
                log_text(" actual_rgba=");
                log_hex(((UINT)p[0] << 24) | ((UINT)p[1] << 16) | ((UINT)p[2] << 8) | p[3]);
                log_text("\r\n");
                ID3D11DeviceContext_Unmap(ctx, (ID3D11Resource *)staging, 0);
                return 1;
            }
        }
        ID3D11DeviceContext_Unmap(ctx, (ID3D11Resource *)staging, 0);
        CHECK("GetDeviceRemovedReason", ID3D11Device_GetDeviceRemovedReason(device));
        log_text("Readback OK (4096 pixels)\r\n");
        if (frame + 1 < frames) Sleep(1000);
    }
    log_text("PASS D3D11 draw + readback (8 frames, 4096 pixels each)\r\n");
    return 0;
}

#else
static LRESULT CALLBACK window_proc(HWND hwnd, UINT msg, WPARAM wparam, LPARAM lparam)
{
    if (msg == WM_DESTROY) {
        PostQuitMessage(0);
        return 0;
    }
    return DefWindowProcW(hwnd, msg, wparam, lparam);
}

static int run(void)
{
    DWORD session;
    if (!ProcessIdToSessionId(GetCurrentProcessId(), &session))
        return fail("ProcessIdToSessionId", HRESULT_FROM_WIN32(GetLastError()), NULL);
    log_text("Session=");
    log_hex(session);
    log_text("\r\n");
    if (!session) return fail("interactive session required", E_ACCESSDENIED, NULL);

    IDXGIAdapter1 *adapter;
    HRESULT hr = select_adapter(&adapter);
    if (FAILED(hr)) return fail("select Adreno", hr, NULL);
    IDXGIFactory *factory;
    hr = IDXGIAdapter1_GetParent(adapter, &IID_IDXGIFactory, (void **)&factory);
    if (FAILED(hr)) return fail("adapter GetParent", hr, NULL);
    ID3D11Device *device = NULL;
    ID3D11DeviceContext *context;
    D3D_FEATURE_LEVEL level;
    hr = D3D11CreateDevice((IDXGIAdapter *)adapter, D3D_DRIVER_TYPE_UNKNOWN, NULL, 0,
                           NULL, 0, D3D11_SDK_VERSION, &device, &level, &context);
    if (FAILED(hr)) return fail("D3D11CreateDevice", hr, NULL);

    HINSTANCE instance = GetModuleHandleW(NULL);
    WNDCLASSW wc = { .lpfnWndProc = window_proc, .hInstance = instance,
                      .lpszClassName = L"ElishPresentTest" };
    if (!RegisterClassW(&wc))
        return fail("RegisterClass", HRESULT_FROM_WIN32(GetLastError()), device);
    HWND hwnd = CreateWindowExW(WS_EX_TOPMOST, wc.lpszClassName, L"Elish Adreno: red, green, blue",
                                WS_OVERLAPPED | WS_CAPTION | WS_SYSMENU,
                                80, 80, 640, 480, NULL, NULL, instance, NULL);
    if (!hwnd) return fail("CreateWindow", HRESULT_FROM_WIN32(GetLastError()), device);
    ShowWindow(hwnd, SW_SHOWNORMAL);

    DXGI_SWAP_CHAIN_DESC desc = {
        .BufferDesc.Format = DXGI_FORMAT_R8G8B8A8_UNORM,
        .SampleDesc.Count = 1, .BufferUsage = DXGI_USAGE_RENDER_TARGET_OUTPUT,
        .BufferCount = 2, .OutputWindow = hwnd, .Windowed = TRUE,
        .SwapEffect = DXGI_SWAP_EFFECT_DISCARD
    };
    IDXGISwapChain *swap;
    hr = IDXGIFactory_CreateSwapChain(factory, (IUnknown *)device, &desc, &swap);
    if (hr != S_OK) return fail("CreateSwapChain", hr, device);
    ID3D11Texture2D *buffer;
    hr = IDXGISwapChain_GetBuffer(swap, 0, &IID_ID3D11Texture2D, (void **)&buffer);
    if (FAILED(hr)) return fail("GetBuffer", hr, device);
    ID3D11RenderTargetView *view;
    hr = ID3D11Device_CreateRenderTargetView(device, (ID3D11Resource *)buffer, NULL, &view);
    if (FAILED(hr)) return fail("CreateRenderTargetView", hr, device);

    static const FLOAT colors[][4] = { {1,0,0,1}, {0,1,0,1}, {0,0,1,1} };
    static const char *const names[] = { "red", "green", "blue" };
    for (UINT i = 0; i < 6; ++i) {
        ID3D11DeviceContext_ClearRenderTargetView(context, view, colors[i % 3]);
        log_text("Present ");
        log_text(names[i % 3]);
        log_text("\r\n");
        hr = IDXGISwapChain_Present(swap, 1, 0);
        if (hr != S_OK) return fail("Present", hr, device);
        log_text("Present S_OK\r\n");
        ULONGLONG end = GetTickCount64() + 2500;
        while (GetTickCount64() < end) {
            MSG message;
            while (PeekMessageW(&message, NULL, 0, 0, PM_REMOVE)) {
                if (message.message == WM_QUIT) {
                    log_text("INCOMPLETE: window closed\r\n");
                    return 2;
                }
                DispatchMessageW(&message);
            }
            Sleep(10);
        }
    }
    DestroyWindow(hwnd);
    log_text("PASS Present (6 frames); confirm colors on the physical panel\r\n");
    return 0;
}
#endif

void entry(void)
{
    output = GetStdHandle(STD_OUTPUT_HANDLE);
    ExitProcess(run());
}
