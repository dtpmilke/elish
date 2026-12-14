#pragma once
// Included after windows.h/dbgeng.h and hfi_core.hpp. This callback object and
// its PRIVATE client live on the existing CLI thread; no worker/attach/session
// connection is created, and original client callback registrations are untouched.
#include <iomanip>
class EventTracker final:public DebugBaseEventCallbacks {
 IDebugClient*client_=nullptr;DWORD thread_=0;hfibridge::U base_=0,seq_=1;std::string source_,session_,boot_;bool valid_=false,armed_=false;hfibridge::BP owned_;std::string hit_;
 void invalidate(){if(GetCurrentThreadId()!=thread_||seq_==~hfibridge::U(0)){valid_=false;return;}++seq_;armed_=false;hit_.clear();}
 static std::string hx(hfibridge::U v,unsigned width){std::ostringstream o;o<<std::hex<<std::setfill('0')<<std::setw(width)<<v;return o.str();}
 bool target(ULONG64 base,PCSTR name){return base==base_||(name&&std::string(name).find("qcdxkm8250")!=std::string::npos);}
public:
 // Reference-count independent process-lifetime object; its DLL is pinned.
 STDMETHOD_(ULONG,AddRef)(){return 1;}STDMETHOD_(ULONG,Release)(){return 1;}
 STDMETHOD(GetInterestMask)(PULONG mask){if(!mask)return E_INVALIDARG;*mask=DEBUG_EVENT_BREAKPOINT|DEBUG_EVENT_LOAD_MODULE|DEBUG_EVENT_UNLOAD_MODULE|DEBUG_EVENT_SESSION_STATUS;return S_OK;}
 void initialize(PDEBUG_CLIENT4 source,const hfibridge::Request&r,HMODULE pinned){
  hfibridge::require(pinned!=nullptr,"extension not pinned");thread_=GetCurrentThreadId();base_=r.base;session_=r.session;boot_=r.boot;LARGE_INTEGER tick{};hfibridge::require(QueryPerformanceCounter(&tick)!=0,"QPC unavailable");source_=hx(tick.QuadPart,16)+hx(GetCurrentProcessId(),8)+hx(thread_,8);
  HRESULT hr=source->CreateClient(&client_);if(hr!=S_OK)throw hfibridge::Failure("private callback client unavailable",hr);
  hr=client_->SetEventCallbacks(this);if(hr!=S_OK)throw hfibridge::Failure("private callback registration failed",hr);valid_=true;
 }
 void verify(const hfibridge::Request&r){hfibridge::require(valid_&&thread_==GetCurrentThreadId()&&base_==r.base&&session_==r.session&&boot_==r.boot,"event observer thread/session/base invalidated");
  IDebugEventCallbacks*cb=nullptr;HRESULT hr=client_->GetEventCallbacks(&cb);bool matches=hr==S_OK&&cb==static_cast<IDebugEventCallbacks*>(this);if(cb)cb->Release();hfibridge::require(matches,"private callback registration lost");
 }
 std::string epoch()const{return source_+hx(seq_,16);}
 void facts(hfibridge::Facts&f,const hfibridge::Request&r){verify(r);f.incarnation=epoch();f.epoch_verified=valid_;f.hit_owner=hit_;f.hit_confirmed=!hit_.empty();}
 void arm(const hfibridge::Request&r){verify(r);hfibridge::require(epoch()==r.epoch,"module event before arming");owned_=hfibridge::expected(r);armed_=true;hit_.clear();}
 void clear_arm(){armed_=false;hit_.clear();}
 void shutdown(){valid_=false;armed_=false;hit_.clear();if(client_&&thread_==GetCurrentThreadId()){client_->SetEventCallbacks(nullptr);client_->Release();client_=nullptr;}}
 STDMETHOD(LoadModule)(ULONG64,ULONG64 base,ULONG,PCSTR name,PCSTR image,ULONG,ULONG){try{if(target(base,name)||target(base,image))invalidate();}catch(...){valid_=false;}return DEBUG_STATUS_NO_CHANGE;}
 STDMETHOD(UnloadModule)(PCSTR name,ULONG64 base){try{if(target(base,name))invalidate();}catch(...){valid_=false;}return DEBUG_STATUS_NO_CHANGE;}
 STDMETHOD(SessionStatus)(ULONG){try{invalidate();}catch(...){valid_=false;}return DEBUG_STATUS_NO_CHANGE;}
 STDMETHOD(Breakpoint)(PDEBUG_BREAKPOINT p){try{
  if(!valid_||!armed_||thread_!=GetCurrentThreadId()||!p)return DEBUG_STATUS_NO_CHANGE;
  ULONG id=0,type=0,proc=0,flags=0,size=0,access=0,got=0;ULONG64 offset=0;char command[2049]={};
  if(p->GetId(&id)!=S_OK||id!=17||p->GetType(&type,&proc)!=S_OK||p->GetFlags(&flags)!=S_OK||p->GetOffset(&offset)!=S_OK||p->GetDataParameters(&size,&access)!=S_OK||p->GetCommand(command,sizeof(command),&got)!=S_OK||got==0||got>sizeof(command)||command[got-1])return DEBUG_STATUS_NO_CHANGE;
  hfibridge::BP observed{id,type,proc,flags,size,access,offset,command};if(!(observed==owned_))return DEBUG_STATUS_NO_CHANGE;
  IDebugRegisters*regs=nullptr;HRESULT hr=client_->QueryInterface(IID_IDebugRegisters,reinterpret_cast<void**>(&regs));if(hr!=S_OK)return DEBUG_STATUS_NO_CHANGE;
  ULONG64 pc=0;ULONG ix=0;DEBUG_VALUE value{};bool exact=regs->GetInstructionOffset(&pc)==S_OK&&regs->GetIndexByName("x23",&ix)==S_OK&&regs->GetValue(ix,&value)==S_OK&&value.Type==DEBUG_VALUE_INT64&&hfibridge::confirms_hit(observed,owned_,pc,static_cast<ULONG>(value.I64));regs->Release();
  if(exact){hit_=hfibridge::owner(observed);armed_=false;}
 }catch(...){valid_=false;}return DEBUG_STATUS_NO_CHANGE;}
};
