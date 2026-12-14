// OFFLINE ONLY: one new unconnected engine and repository-generated dump.
#define INITGUID
#include <windows.h>
#include <dbgeng.h>
#include <cstdio>
#include "hfi_core.hpp"
#include "event_tracker.hpp"
struct Events final:DebugBaseEventCallbacks {
 ULONG load=0,session=0,exception=0;DWORD thread=GetCurrentThreadId();bool same=true;
 STDMETHOD_(ULONG,AddRef)(){return 1;}STDMETHOD_(ULONG,Release)(){return 1;}
 STDMETHOD(GetInterestMask)(PULONG m){*m=DEBUG_EVENT_LOAD_MODULE|DEBUG_EVENT_SESSION_STATUS|DEBUG_EVENT_EXCEPTION;return S_OK;}
 STDMETHOD(LoadModule)(ULONG64,ULONG64 base,ULONG,PCSTR,PCSTR,ULONG,ULONG){++load;same&=thread==GetCurrentThreadId();std::printf("private_load %llx\n",static_cast<unsigned long long>(base));return DEBUG_STATUS_NO_CHANGE;}
 STDMETHOD(SessionStatus)(ULONG status){++session;same&=thread==GetCurrentThreadId();std::printf("private_session %lu\n",status);return DEBUG_STATUS_NO_CHANGE;}
 STDMETHOD(Exception)(PEXCEPTION_RECORD64,ULONG){++exception;same&=thread==GetCurrentThreadId();std::printf("private_exception\n");return DEBUG_STATUS_NO_CHANGE;}
};
int main(int argc,char**argv){if(argc!=3)return 2;SetDllDirectoryA(argv[1]);char path[2048];std::snprintf(path,sizeof(path),"%s\\dbgeng.dll",argv[1]);HMODULE mod=LoadLibraryA(path);if(!mod)return 3;
 auto create=reinterpret_cast<HRESULT(WINAPI*)(REFIID,void**)>(GetProcAddress(mod,"DebugCreate"));IDebugClient*root=nullptr,*priv=nullptr;IDebugControl*control=nullptr;Events events;
 HRESULT hr=create(IID_IDebugClient,reinterpret_cast<void**>(&root));std::printf("create %08lx\n",static_cast<unsigned long>(hr));if(hr!=S_OK)return 4;
 hr=root->CreateClient(&priv);std::printf("private %08lx\n",static_cast<unsigned long>(hr));if(hr!=S_OK)return 5;
 hr=priv->SetEventCallbacks(&events);std::printf("register %08lx\n",static_cast<unsigned long>(hr));if(hr!=S_OK)return 6;
 IDebugClient4*source=nullptr;root->QueryInterface(IID_IDebugClient4,reinterpret_cast<void**>(&source));hfibridge::Request request;request.base=0x100000;request.session="abcd";request.boot="ef01";EventTracker tracker;tracker.initialize(source,request,GetModuleHandleA(nullptr));
 root->QueryInterface(IID_IDebugControl,reinterpret_cast<void**>(&control));hr=root->OpenDumpFile(argv[2]);std::printf("open %08lx\n",static_cast<unsigned long>(hr));if(hr!=S_OK)return 7;
 hr=control->WaitForEvent(0,1000);std::printf("wait %08lx\n",static_cast<unsigned long>(hr));std::printf("load=%lu session=%lu exception=%lu same_thread=%u\n",events.load,events.session,events.exception,events.same);
 bool ok=hr==S_OK&&events.exception>0&&events.session>0&&events.same;
 auto initial=tracker.epoch();tracker.LoadModule(0,request.base,4096,"qcdxkm8250","qcdxkm8250.sys",0,0);bool load_changed=initial!=tracker.epoch();initial=tracker.epoch();tracker.UnloadModule("qcdxkm8250",request.base);bool unload_changed=initial!=tracker.epoch();initial=tracker.epoch();tracker.SessionStatus(DEBUG_SESSION_REBOOT);bool reboot_changed=initial!=tracker.epoch();
 initial=tracker.epoch();tracker.LoadModule(0,0x400000,4096,"other","other.sys",0,0);bool foreign_unchanged=initial==tracker.epoch();tracker.verify(request);
 std::printf("direct_handler_load=%u unload=%u reboot=%u foreign_unchanged=%u\n",load_changed,unload_changed,reboot_changed,foreign_unchanged);ok=ok&&load_changed&&unload_changed&&reboot_changed&&foreign_unchanged;
 tracker.shutdown();source->Release();priv->SetEventCallbacks(nullptr);root->EndSession(DEBUG_END_PASSIVE);control->Release();priv->Release();root->Release();return ok?0:8;
}
