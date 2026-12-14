#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <d3d11.h>
#include <dxgi.h>
#include <wrl/client.h>

#include <array>
#include <cstdio>
#include <cstring>
#include <cwchar>
#include <fcntl.h>
#include <io.h>

#include "vs_bytecode.h"
#include "ps_bytecode.h"

using Microsoft::WRL::ComPtr;

namespace {

constexpr int kUsage = 2;
constexpr int kAdapterRejected = 3;
constexpr int kApiFailure = 4;
constexpr int kPixelMismatch = 5;
constexpr int kReadbackTimeout = 6;
constexpr ULONGLONG kReadbackBudgetMs = 1500;

struct ApiFailure {
    const wchar_t* operation;
    HRESULT result;
};

void Check(HRESULT result, const wchar_t* operation)
{
    if (FAILED(result)) {
        throw ApiFailure{operation, result};
    }
}

bool ParseHexPart(const wchar_t* text, DWORD& bits)
{
    bits = 0;
    for (int i = 0; i < 8; ++i) {
        wchar_t ch = text[i];
        if (ch >= L'a' && ch <= L'f') {
            ch -= L'a' - L'A';
        }
        unsigned digit;
        if (ch >= L'0' && ch <= L'9') {
            digit = ch - L'0';
        } else if (ch >= L'A' && ch <= L'F') {
            digit = ch - L'A' + 10;
        } else {
            return false;
        }
        bits = (bits << 4) | digit;
    }
    return true;
}

bool ParseLuid(const wchar_t* text, LUID& luid)
{
    DWORD high;
    DWORD low;
    if (std::wcslen(text) != 17 || text[8] != L':' ||
        !ParseHexPart(text, high) || !ParseHexPart(text + 9, low)) {
        return false;
    }
    std::memcpy(&luid.HighPart, &high, sizeof(high));
    luid.LowPart = low;
    return true;
}

bool SameLuid(LUID a, LUID b)
{
    return a.HighPart == b.HighPart && a.LowPart == b.LowPart;
}

bool IsSoftware(const DXGI_ADAPTER_DESC1& desc)
{
    return (desc.Flags & DXGI_ADAPTER_FLAG_SOFTWARE) != 0;
}

bool NameIs(const DXGI_ADAPTER_DESC1& desc, const wchar_t* name)
{
    return CompareStringOrdinal(desc.Description, -1, name, -1, TRUE) == CSTR_EQUAL;
}

bool IsAdreno650(const DXGI_ADAPTER_DESC1& desc)
{
    if (IsSoftware(desc) || (desc.Flags & DXGI_ADAPTER_FLAG_REMOTE) != 0 ||
        desc.VendorId == 0x1414u ||
        NameIs(desc, L"Microsoft Basic Render Driver") ||
        NameIs(desc, L"Microsoft Basic Display Adapter")) {
        return false;
    }

    const bool qualcommVendor = desc.VendorId == 0x5143u || desc.VendorId == 0x17cbu;
    return qualcommVendor &&
        (NameIs(desc, L"Qualcomm(R) Adreno(TM) 650 GPU") ||
         NameIs(desc, L"Qualcomm Adreno 650") ||
         NameIs(desc, L"Adreno 650"));
}

bool SameHardware(const DXGI_ADAPTER_DESC1& expected, const DXGI_ADAPTER_DESC1& actual)
{
    return IsAdreno650(actual) &&
           SameLuid(expected.AdapterLuid, actual.AdapterLuid) &&
           expected.VendorId == actual.VendorId && expected.DeviceId == actual.DeviceId &&
           expected.SubSysId == actual.SubSysId && expected.Revision == actual.Revision;
}

int PolicySelfTest()
{
    DXGI_ADAPTER_DESC1 expected{};
    wcscpy_s(expected.Description, L"Qualcomm(R) Adreno(TM) 650 GPU");
    expected.VendorId = 0x5143u;
    expected.DeviceId = 0x253au;
    expected.AdapterLuid.LowPart = 7u;
    if (!IsAdreno650(expected) || !SameHardware(expected, expected)) return 7;
    DXGI_ADAPTER_DESC1 actual = expected;
    actual.AdapterLuid.LowPart = 8u;
    if (SameHardware(expected, actual)) return 7;
    actual = expected;
    actual.DeviceId ^= 1u;
    if (SameHardware(expected, actual)) return 7;
    actual = expected;
    actual.Flags = DXGI_ADAPTER_FLAG_SOFTWARE;
    if (IsAdreno650(actual)) return 7;
    actual.Flags = DXGI_ADAPTER_FLAG_REMOTE;
    if (IsAdreno650(actual)) return 7;
    actual.Flags = 0;
    wcscpy_s(actual.Description, L"Microsoft Basic Render Driver");
    if (IsAdreno650(actual)) return 7;
    wcscpy_s(actual.Description, L"Microsoft Basic Display Adapter");
    if (IsAdreno650(actual)) return 7;
    actual = expected;
    actual.VendorId = 0x1414u;
    if (IsAdreno650(actual)) return 7;
    actual = expected;
    wcscpy_s(actual.Description, L"Qualcomm(R) Adreno(TM) 640 GPU");
    if (IsAdreno650(actual)) return 7;
    std::wprintf(L"PASS: synthetic policy controls (including Basic Render with Flags=0).\n");
    return 0;
}

void PrintAdapter(const wchar_t* label, const DXGI_ADAPTER_DESC1& desc)
{
    std::wprintf(L"%ls\"%ls\"  LUID=%08lX:%08lX  flags=0x%X vendor=%04X device=%04X sub=%08X rev=%X eligible=%ls\n",
        label, desc.Description, static_cast<unsigned long>(desc.AdapterLuid.HighPart),
        static_cast<unsigned long>(desc.AdapterLuid.LowPart), static_cast<unsigned>(desc.Flags),
        desc.VendorId, desc.DeviceId, desc.SubSysId, desc.Revision, IsAdreno650(desc) ? L"yes" : L"no");
}

struct Selection {
    ComPtr<IDXGIAdapter1> adapter;
    DXGI_ADAPTER_DESC1 desc{};
};

int SelectAdapter(bool list, const wchar_t* description, const LUID* luid, Selection& selected)
{
    ComPtr<IDXGIFactory1> factory;
    Check(CreateDXGIFactory1(IID_PPV_ARGS(factory.GetAddressOf())), L"CreateDXGIFactory1");

    for (UINT index = 0; ; ++index) {
        ComPtr<IDXGIAdapter1> adapter;
        const HRESULT result = factory->EnumAdapters1(index, adapter.GetAddressOf());
        if (result == DXGI_ERROR_NOT_FOUND) {
            break;
        }
        Check(result, L"EnumAdapters1");

        DXGI_ADAPTER_DESC1 desc{};
        Check(adapter->GetDesc1(&desc), L"GetDesc1");
        if (list) {
            PrintAdapter(L"", desc);
            continue;
        }
        const bool matches = luid ? SameLuid(*luid, desc.AdapterLuid) :
            CompareStringOrdinal(description, -1, desc.Description, -1, TRUE) == CSTR_EQUAL;
        if (!matches) {
            continue;
        }
        if (selected.adapter) {
            std::fwprintf(stderr, L"Adapter description is ambiguous. Use --list and select a LUID.\n");
            return kAdapterRejected;
        }
        selected.adapter = adapter;
        selected.desc = desc;
    }

    if (list) {
        return 0;
    }
    if (!selected.adapter) {
        std::fwprintf(stderr, L"No matching DXGI adapter. See --list.\n");
        return kAdapterRejected;
    }
    if (!IsAdreno650(selected.desc)) {
        PrintAdapter(L"Rejected adapter: ", selected.desc);
        std::fwprintf(stderr, L"Refusing an adapter not positively identified as Qualcomm Adreno 650.\n");
        return kAdapterRejected;
    }
    return 0;
}

using Pixel = std::array<BYTE, 4>;

Pixel ReadPixel(const D3D11_MAPPED_SUBRESOURCE& mapped, UINT x, UINT y)
{
    constexpr size_t bytesPerPixel = 4;
    const auto* row = static_cast<const BYTE*>(mapped.pData) + static_cast<size_t>(y) * mapped.RowPitch;
    Pixel pixel{};
    std::memcpy(pixel.data(), row + x * bytesPerPixel, bytesPerPixel);
    return pixel;
}

void PrintPixel(const wchar_t* label, UINT x, UINT y, const Pixel& pixel)
{
    std::wprintf(L"%ls (%u,%u) RGBA=(%u,%u,%u,%u)\n", label, x, y,
        static_cast<unsigned>(pixel[0]), static_cast<unsigned>(pixel[1]),
        static_cast<unsigned>(pixel[2]), static_cast<unsigned>(pixel[3]));
}

int DrawTriangle(const Selection& selected)
{
    PrintAdapter(L"Selected adapter: ", selected.desc);
    std::fflush(stdout);
    ComPtr<ID3D11Device> device;
    ComPtr<ID3D11DeviceContext> context;
    constexpr D3D_FEATURE_LEVEL levels[] = {
        D3D_FEATURE_LEVEL_11_0, D3D_FEATURE_LEVEL_10_1, D3D_FEATURE_LEVEL_10_0
    };
    D3D_FEATURE_LEVEL featureLevel{};
    Check(D3D11CreateDevice(selected.adapter.Get(), D3D_DRIVER_TYPE_UNKNOWN, nullptr, 0,
        levels, ARRAYSIZE(levels), D3D11_SDK_VERSION,
        device.GetAddressOf(), &featureLevel, context.GetAddressOf()),
        L"D3D11CreateDevice");

    ComPtr<IDXGIDevice> dxgiDevice;
    ComPtr<IDXGIAdapter> actualAdapter;
    ComPtr<IDXGIAdapter1> actualAdapter1;
    DXGI_ADAPTER_DESC1 actualDesc{};
    Check(device.As(&dxgiDevice), L"QueryInterface IDXGIDevice");
    Check(dxgiDevice->GetAdapter(actualAdapter.GetAddressOf()), L"IDXGIDevice::GetAdapter");
    Check(actualAdapter.As(&actualAdapter1), L"QueryInterface IDXGIAdapter1");
    Check(actualAdapter1->GetDesc1(&actualDesc), L"GetDesc1 for created device");
    PrintAdapter(L"Device adapter:   ", actualDesc);
    if (!SameHardware(selected.desc, actualDesc)) {
        std::fwprintf(stderr, L"Device adapter failed Qualcomm Adreno 650 identity or LUID check.\n");
        return kAdapterRejected;
    }
    std::wprintf(L"D3D feature level 0x%04X\n", static_cast<unsigned>(featureLevel));
    std::fflush(stdout);

    constexpr UINT size = 64;
    D3D11_TEXTURE2D_DESC textureDesc{};
    textureDesc.Width = size;
    textureDesc.Height = size;
    textureDesc.MipLevels = 1;
    textureDesc.ArraySize = 1;
    textureDesc.Format = DXGI_FORMAT_R8G8B8A8_UNORM;
    textureDesc.SampleDesc.Count = 1;
    textureDesc.Usage = D3D11_USAGE_DEFAULT;
    textureDesc.BindFlags = D3D11_BIND_RENDER_TARGET;

    ComPtr<ID3D11Texture2D> target;
    ComPtr<ID3D11RenderTargetView> view;
    Check(device->CreateTexture2D(&textureDesc, nullptr, target.GetAddressOf()), L"CreateTexture2D (target)");
    Check(device->CreateRenderTargetView(target.Get(), nullptr, view.GetAddressOf()), L"CreateRenderTargetView");

    textureDesc.Usage = D3D11_USAGE_STAGING;
    textureDesc.BindFlags = 0;
    textureDesc.CPUAccessFlags = D3D11_CPU_ACCESS_READ;
    ComPtr<ID3D11Texture2D> staging;
    Check(device->CreateTexture2D(&textureDesc, nullptr, staging.GetAddressOf()), L"CreateTexture2D (staging)");

    ComPtr<ID3D11VertexShader> vs;
    ComPtr<ID3D11PixelShader> ps;
    Check(device->CreateVertexShader(kVertexShader, sizeof(kVertexShader), nullptr, vs.GetAddressOf()),
        L"CreateVertexShader");
    Check(device->CreatePixelShader(kPixelShader, sizeof(kPixelShader), nullptr, ps.GetAddressOf()),
        L"CreatePixelShader");

    D3D11_RASTERIZER_DESC rasterizerDesc{};
    rasterizerDesc.FillMode = D3D11_FILL_SOLID;
    rasterizerDesc.CullMode = D3D11_CULL_NONE;
    rasterizerDesc.DepthClipEnable = TRUE;
    ComPtr<ID3D11RasterizerState> rasterizer;
    Check(device->CreateRasterizerState(&rasterizerDesc, rasterizer.GetAddressOf()), L"CreateRasterizerState");

    const D3D11_VIEWPORT viewport{0.0f, 0.0f, float(size), float(size), 0.0f, 1.0f};
    constexpr float clears[][4] = {{0.0f, 0.0f, 1.0f, 1.0f}, {0.0f, 1.0f, 0.0f, 1.0f}};
    constexpr Pixel corners[] = {{0, 0, 255, 255}, {0, 255, 0, 255}};
    context->RSSetState(rasterizer.Get());
    context->RSSetViewports(1, &viewport);
    context->IASetPrimitiveTopology(D3D11_PRIMITIVE_TOPOLOGY_TRIANGLELIST);
    context->VSSetShader(vs.Get(), nullptr, 0);
    context->PSSetShader(ps.Get(), nullptr, 0);
    for (size_t pass = 0; pass < ARRAYSIZE(clears); ++pass) {
        context->OMSetRenderTargets(1, view.GetAddressOf(), nullptr);
        context->ClearRenderTargetView(view.Get(), clears[pass]);
        context->Draw(3, 0);
        context->OMSetRenderTargets(0, nullptr, nullptr);
        context->CopyResource(staging.Get(), target.Get());
        context->Flush();
        D3D11_MAPPED_SUBRESOURCE mapped{};
        const ULONGLONG started = GetTickCount64();
        for (;;) {
            const HRESULT result = context->Map(staging.Get(), 0, D3D11_MAP_READ,
                D3D11_MAP_FLAG_DO_NOT_WAIT, &mapped);
            if (result == S_OK) break;
            if (result != DXGI_ERROR_WAS_STILL_DRAWING) {
                throw ApiFailure{L"Map staging texture (no wait)", result};
            }
            if (GetTickCount64() - started >= kReadbackBudgetMs) {
                std::fwprintf(stderr, L"FAIL: staging readback timed out.\n");
                return kReadbackTimeout;
            }
            Sleep(10);
        }
        if (!mapped.pData || mapped.RowPitch < size * 4u) {
            context->Unmap(staging.Get(), 0);
            throw ApiFailure{L"Validate staging layout", E_FAIL};
        }
        const Pixel center = ReadPixel(mapped, size / 2, size / 2);
        const Pixel corner = ReadPixel(mapped, 0, 0);
        context->Unmap(staging.Get(), 0);
        Check(device->GetDeviceRemovedReason(), L"GetDeviceRemovedReason");
        PrintPixel(L"Center", size / 2, size / 2, center);
        PrintPixel(L"Corner", 0, 0, corner);
        if (center != Pixel{255, 0, 0, 255} || corner != corners[pass]) {
            std::fwprintf(stderr, L"FAIL: shader/clear pixels did not match for this pass.\n");
            return kPixelMismatch;
        }
    }
    std::wprintf(L"PASS: two D3D11 draw/readbacks on the selected Adreno 650 LUID (PID %lu).\n",
        GetCurrentProcessId());
    return 0;
}

void Usage(FILE* stream)
{
    std::fwprintf(stream,
        L"Usage: triangle.exe --list | --adapter \"DXGI description\" | --luid HHHHHHHH:LLLLLLLL\n"
        L"Use --list to find an exact description (case-insensitive) or a high:low hexadecimal LUID.\n");
}

} // namespace

int wmain(int argc, wchar_t** argv)
{
    _setmode(_fileno(stdout), _O_U8TEXT);
    _setmode(_fileno(stderr), _O_U8TEXT);
    if (argc == 2 && std::wcscmp(argv[1], L"--help") == 0) {
        Usage(stdout);
        return 0;
    }
    if (argc == 2 && std::wcscmp(argv[1], L"--self-test") == 0) return PolicySelfTest();
    const bool list = argc == 2 && std::wcscmp(argv[1], L"--list") == 0;
    const wchar_t* description = nullptr;
    LUID luid{};
    const LUID* luidFilter = nullptr;
    if (argc == 3 && std::wcscmp(argv[1], L"--adapter") == 0 && argv[2][0] != L'\0') {
        description = argv[2];
    } else if (argc == 3 && std::wcscmp(argv[1], L"--luid") == 0 && ParseLuid(argv[2], luid)) {
        luidFilter = &luid;
    } else if (!list) {
        Usage(stderr);
        return kUsage;
    }

    try {
        Selection selected;
        const int result = SelectAdapter(list, description, luidFilter, selected);
        if (result != 0 || list) {
            return result;
        }
        return DrawTriangle(selected);
    } catch (const ApiFailure& error) {
        std::fwprintf(stderr, L"%ls failed (HRESULT 0x%08lX).\n",
            error.operation, static_cast<unsigned long>(error.result));
        return kApiFailure;
    }
}

