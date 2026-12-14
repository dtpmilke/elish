#define COBJMACROS
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <d3d11.h>
#include <dxgi1_2.h>

static const GUID iid_dxgi_device = {0x54ec77fa,0x1377,0x44e6,{0x8c,0x32,0x88,0xfd,0x5f,0x44,0xc8,0x4c}};
static const GUID iid_adapter1 = {0x29038f61,0x3839,0x4626,{0x91,0xfd,0x08,0x68,0x79,0x01,0x1a,0x05}};
static void line(const char *s) { DWORD n; WriteFile(GetStdHandle(STD_OUTPUT_HANDLE),s,(DWORD)lstrlenA(s),&n,NULL); }
static void field(const char *s,DWORD v) {
    char h[]="0x00000000\r\n";
    for (unsigned i=0;i<8;i++) h[9-i]="0123456789ABCDEF"[(v>>(i*4))&15];
    line(s); line(h);
}
static DWORD begin(const char *s) { line("BEGIN "); line(s); line("\r\n"); return GetTickCount(); }
static void end(const char *s,DWORD t,HRESULT hr) {
    line("END "); line(s); field(" HR=",(DWORD)hr); field("MS=",GetTickCount()-t);
}
#define CHECK(label, call) do { DWORD stamp=begin(label); hr=(call); end(label,stamp,hr); if (FAILED(hr)) goto out; } while (0)
#define STEP(label, call) do { DWORD stamp=begin(label); (call); end(label,stamp,S_OK); } while (0)

static int readback(ID3D11Device *d, ID3D11DeviceContext *c, DXGI_FORMAT fmt)
{
    enum { W=1280,H=800 };
    HRESULT hr;
    int rc=1;
    ID3D11Texture2D *render=NULL,*stage=NULL;
    ID3D11RenderTargetView *view=NULL;
    ID3D11Query *event=NULL;
    UINT support=0;
    const UINT need=D3D11_FORMAT_SUPPORT_TEXTURE2D|D3D11_FORMAT_SUPPORT_RENDER_TARGET;
    const FLOAT color[]={224.0f/255.0f,32.0f/255.0f,64.0f/255.0f,1};
    D3D11_TEXTURE2D_DESC desc={.Width=W,.Height=H,.MipLevels=1,.ArraySize=1,.Format=fmt,
        .SampleDesc={1,0},.Usage=D3D11_USAGE_DEFAULT,.BindFlags=D3D11_BIND_RENDER_TARGET};
    D3D11_QUERY_DESC query={D3D11_QUERY_EVENT,0};
    field("FORMAT=",fmt);
    CHECK("CheckFormatSupport",ID3D11Device_CheckFormatSupport(d,fmt,&support));
    field("FORMAT_SUPPORT=",support);
    if ((support&need)!=need) { line("FORMAT_NOT_RENDERABLE\r\n"); rc=2; goto out; }
    CHECK("CreateTexture2D RT",ID3D11Device_CreateTexture2D(d,&desc,NULL,&render));
    CHECK("CreateRenderTargetView",ID3D11Device_CreateRenderTargetView(d,(ID3D11Resource*)render,NULL,&view));
    desc.BindFlags=0; desc.Usage=D3D11_USAGE_STAGING; desc.CPUAccessFlags=D3D11_CPU_ACCESS_READ;
    CHECK("CreateTexture2D staging",ID3D11Device_CreateTexture2D(d,&desc,NULL,&stage));
    CHECK("CreateQuery",ID3D11Device_CreateQuery(d,&query,&event));
    STEP("Clear",ID3D11DeviceContext_ClearRenderTargetView(c,view,color));
    STEP("CopyResource submit",ID3D11DeviceContext_CopyResource(c,(ID3D11Resource*)stage,(ID3D11Resource*)render));
    STEP("End fence",ID3D11DeviceContext_End(c,(ID3D11Asynchronous*)event));
    STEP("Flush",ID3D11DeviceContext_Flush(c));
    DWORD t=begin("GPU event wait");
    BOOL done=FALSE;
    do {
        hr=ID3D11DeviceContext_GetData(c,(ID3D11Asynchronous*)event,&done,sizeof done,D3D11_ASYNC_GETDATA_DONOTFLUSH);
        if (hr!=S_FALSE) break;
        Sleep(5);
    } while (GetTickCount()-t < 13000);
    end("GPU event wait",t,hr);
    if (hr!=S_OK || !done) goto out;
    D3D11_MAPPED_SUBRESOURCE m;
    CHECK("Map READ DO_NOT_WAIT",ID3D11DeviceContext_Map(c,(ID3D11Resource*)stage,0,D3D11_MAP_READ,D3D11_MAP_FLAG_DO_NOT_WAIT,&m));
    UINT bad=0, first=0;
    if (!m.pData || m.RowPitch<W*4) bad=~0u;
    else {
        const BYTE *bits=m.pData;
        for(UINT y=0;y<H;y++) {
            const DWORD *row=(const DWORD*)(bits+y*m.RowPitch);
            for(UINT x=0;x<W;x++) {
                DWORD rgb=row[x]&0xffffff;
                if (rgb!=0xe02040 && !bad++) first=rgb;
            }
        }
    }
    STEP("Unmap",ID3D11DeviceContext_Unmap(c,(ID3D11Resource*)stage,0));
    field("PIXEL_MISMATCHES=",bad);
    if (bad) field("FIRST_BAD_RGB=",first);
    CHECK("GetDeviceRemovedReason",ID3D11Device_GetDeviceRemovedReason(d));
    if (!bad) { line("READBACK_OK 1024000 pixels\r\n"); rc=0; }
out:
    if (rc==1) field("REMOVED_REASON=",(DWORD)ID3D11Device_GetDeviceRemovedReason(d));
    if (event) STEP("Release query",ID3D11Query_Release(event));
    if (view) STEP("Release RTV",ID3D11RenderTargetView_Release(view));
    if (stage) STEP("Release staging",ID3D11Texture2D_Release(stage));
    if (render) STEP("Release RT",ID3D11Texture2D_Release(render));
    return rc;
}
static int run(BOOL warp)
{
    ID3D11Device *d=NULL;
    ID3D11DeviceContext *c=NULL;
    IDXGIDevice *xd=NULL;
    IDXGIAdapter *a=NULL;
    IDXGIAdapter1 *a1=NULL;
    HRESULT hr;
    int rc=1;
    D3D_FEATURE_LEVEL asked=D3D_FEATURE_LEVEL_11_0,actual;
    field("WARP_REQUESTED=",warp);
    CHECK("D3D11CreateDevice",D3D11CreateDevice(NULL,warp?D3D_DRIVER_TYPE_WARP:D3D_DRIVER_TYPE_HARDWARE,
        NULL,D3D11_CREATE_DEVICE_BGRA_SUPPORT,&asked,1,D3D11_SDK_VERSION,&d,&actual,&c));
    field("FEATURE_LEVEL=",actual);
    CHECK("Query DXGI device",ID3D11Device_QueryInterface(d,&iid_dxgi_device,(void**)&xd));
    CHECK("GetAdapter",IDXGIDevice_GetAdapter(xd,&a));
    CHECK("Query Adapter1",IDXGIAdapter_QueryInterface(a,&iid_adapter1,(void**)&a1));
    DXGI_ADAPTER_DESC1 ad;
    CHECK("GetDesc1",IDXGIAdapter1_GetDesc1(a1,&ad));
    field("ADAPTER_LUID_HIGH=",ad.AdapterLuid.HighPart); field("ADAPTER_LUID_LOW=",ad.AdapterLuid.LowPart);
    field("ADAPTER_FLAGS=",ad.Flags); field("ADAPTER_VENDOR=",ad.VendorId);
    BOOL q=GetModuleHandleW(L"qcdx11x86um8250.dll")!=NULL,w=GetModuleHandleW(L"d3d10warp.dll")!=NULL;
    field("QCDX_LOADED=",q); field("WARP_LOADED=",w);
    if (warp ? (!w || q || !(ad.Flags&DXGI_ADAPTER_FLAG_SOFTWARE)) :
        (!q || w || (ad.Flags&DXGI_ADAPTER_FLAG_SOFTWARE))) goto out;
    int x=readback(d,c,DXGI_FORMAT_B8G8R8X8_UNORM);
    if (x==1) goto out;
    int y=readback(d,c,DXGI_FORMAT_B8G8R8A8_UNORM);
    if (y==0) rc=x;
out:
    if (a1) IDXGIAdapter1_Release(a1);
    if (a) IDXGIAdapter_Release(a);
    if (xd) IDXGIDevice_Release(xd);
    if (c) STEP("Release context",ID3D11DeviceContext_Release(c));
    if (d) STEP("Release device",ID3D11Device_Release(d));
    return rc;
}
void entry(void)
{
    const wchar_t *s=GetCommandLineW();
    const wchar_t *e=s+lstrlenW(s);
    while(e>s && (e[-1]==' ' || e[-1]=='"')) --e;
    BOOL warp=e-s>=4 && e[-4]=='w' && e[-3]=='a' && e[-2]=='r' && e[-1]=='p';
    int rc=run(warp);
    line(rc==0?"DIRECT_BOTH_FORMATS_OK\r\n":rc==2?"DIRECT_BGRA_ONLY_OK\r\n":"DIRECT_INCOMPLETE\r\n");
    ExitProcess(rc);
}
