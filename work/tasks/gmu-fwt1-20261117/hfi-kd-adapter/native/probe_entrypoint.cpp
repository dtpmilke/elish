// OFFLINE ONLY: invokes real DLL export against a fresh invented dump engine.
// The production live-kernel precondition must refuse it without any BP write.
#define INITGUID
#include <windows.h>
#include <dbgeng.h>
#include <cstdio>
#include <string>
#include <sstream>
struct Capture final:IDebugOutputCallbacks {
 std::string text;unsigned tags=0;
 STDMETHOD(QueryInterface)(REFIID iid,void**p){if(!p)return E_INVALIDARG;*p=nullptr;if(IsEqualIID(iid,IID_IUnknown)||IsEqualIID(iid,IID_IDebugOutputCallbacks)){*p=this;return S_OK;}return E_NOINTERFACE;}
 STDMETHOD_(ULONG,AddRef)(){return 1;}STDMETHOD_(ULONG,Release)(){return 1;}
 STDMETHOD(Output)(ULONG,PCSTR s){if(s){text+=s;if(std::string(s).find("HFI_BRIDGE_JSON:")!=std::string::npos)++tags;}return S_OK;}
};
int main(int argc,char**argv){if(argc!=4)return 2;SetDllDirectoryA(argv[1]);std::string path=std::string(argv[1])+"/dbgeng.dll";HMODULE engine=LoadLibraryA(path.c_str());if(!engine)return 3;
 auto create=reinterpret_cast<HRESULT(WINAPI*)(REFIID,void**)>(GetProcAddress(engine,"DebugCreate"));IDebugClient4*client=nullptr;if(create(IID_IDebugClient4,reinterpret_cast<void**>(&client))!=S_OK)return 4;
 IDebugControl*control=nullptr;client->QueryInterface(IID_IDebugControl,reinterpret_cast<void**>(&control));if(client->OpenDumpFile(argv[2])!=S_OK||control->WaitForEvent(0,1000)!=S_OK)return 5;
 Capture output;client->SetOutputCallbacks(&output);HMODULE extension=LoadLibraryA(argv[3]);if(!extension){std::printf("extension_load_error=%lu\n",GetLastError());return 6;}
 auto invoke=reinterpret_cast<HRESULT(CALLBACK*)(PDEBUG_CLIENT4,PCSTR)>(GetProcAddress(extension,"hfi"));if(!invoke)return 7;
 std::ostringstream args;args<<"inspect version=1 req="<<std::string(32,'b')<<" owner="<<std::string(32,'a')<<" base=fffff80010000000 entry=fffff800101335f0 timestamp=672239f0 imagesize=35b000 session=abcd boot=ef01 maxms=1388 epoch=0 deadline="<<std::hex<<(GetTickCount64()+5000);
 ULONG before=99,after=99;control->GetNumberBreakpoints(&before);HRESULT hr=invoke(client,args.str().c_str());control->GetNumberBreakpoints(&after);std::printf("invoke_hr=%08lx before=%lu after=%lu tags=%u\n",static_cast<unsigned long>(hr),before,after,output.tags);std::printf("%s",output.text.c_str());
 bool ok=hr==S_OK&&before==0&&after==0&&output.tags==1&&output.text.find("\"ok\":false")!=std::string::npos&&output.text.find("requires stopped live ARM64 kernel")!=std::string::npos;
 auto uninit=reinterpret_cast<void(CALLBACK*)()>(GetProcAddress(extension,"DebugExtensionUninitialize"));if(uninit)uninit();client->SetOutputCallbacks(nullptr);client->EndSession(DEBUG_END_PASSIVE);control->Release();client->Release();return ok?0:8;
}
