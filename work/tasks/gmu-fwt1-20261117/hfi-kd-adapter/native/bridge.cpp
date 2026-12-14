// Real DbgEng extension. There is deliberately no Execute/SetExecutionStatus,
// attach, connect, process launch, event continuation, or background sender.
#define WIN32_LEAN_AND_MEAN
#define INITGUID
#include <windows.h>
#include <dbgeng.h>
#include "hfi_core.hpp"
#include <cstring>
#include "event_tracker.hpp"

namespace {
EventTracker*tracker=nullptr;
void ensure_tracker(PDEBUG_CLIENT4 client,const hfibridge::Request&q){
 if(!tracker){HMODULE pinned=nullptr;hfibridge::require(GetModuleHandleExA(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS|GET_MODULE_HANDLE_EX_FLAG_PIN,reinterpret_cast<LPCSTR>(&ensure_tracker),&pinned)!=0,"cannot pin extension callback code");tracker=new EventTracker;tracker->initialize(client,q,pinned);}
 tracker->verify(q);
}
void checked(HRESULT hr,const char*what){if(hr!=S_OK)throw hfibridge::Failure(what,hr);}
template<class T>struct Interface {T*p=nullptr;~Interface(){if(p)p->Release();}T*operator->(){return p;}};
class DbgEngine final:public hfibridge::Engine {
 Interface<IDebugControl> c;Interface<IDebugDataSpaces> d;Interface<IDebugRegisters> r;Interface<IDebugSymbols> s;
 void check_read(HRESULT hr, hfibridge::U address, ULONG wanted, ULONG got){
  if(hr==S_OK && got==wanted)return;
  std::ostringstream error;
  error<<"ReadVirtual address=0x"<<std::hex<<address<<" requested="<<std::dec<<wanted<<" read="<<got;
  throw hfibridge::Failure(error.str(),hr==S_OK ? E_FAIL : hr);
 }
 void read(hfibridge::U address,void*buffer,ULONG size){
  ULONG got=0;
  const HRESULT hr=d->ReadVirtual(address,buffer,size,&got);
  check_read(hr,address,size,got);
 }
 hfibridge::BP breakpoint(IDebugBreakpoint*p){hfibridge::BP b;ULONG id=0,type=0,proc=0,flags=0,size=0,access=0;ULONG64 offset=0;
  checked(p->GetId(&id),"GetId failed");checked(p->GetType(&type,&proc),"GetType failed");checked(p->GetFlags(&flags),"GetFlags failed");checked(p->GetOffset(&offset),"GetOffset failed");
  hfibridge::require(type==DEBUG_BREAKPOINT_CODE||type==DEBUG_BREAKPOINT_DATA,"unknown breakpoint type");
  if(type==DEBUG_BREAKPOINT_DATA)checked(p->GetDataParameters(&size,&access),"GetDataParameters failed");
  char command[2049]={};ULONG got=0;checked(p->GetCommand(command,sizeof(command),&got),"GetCommand failed/truncated");hfibridge::require(got>0&&got<=sizeof(command)&&command[got-1]==0,"missing command facts");
  b={id,type,proc,flags,size,access,offset,command};return b;
 }
 IDebugBreakpoint* exact(const hfibridge::Request&q,ULONG flags){IDebugBreakpoint*p=nullptr;checked(c->GetBreakpointById(17,&p),"owned ID17 missing");hfibridge::require(p&&breakpoint(p)==hfibridge::expected(q,flags),"ID17 exact ownership mismatch");return p;}
public:
 explicit DbgEngine(PDEBUG_CLIENT4 client){
  checked(client->QueryInterface(IID_IDebugControl,reinterpret_cast<void**>(&c.p)),"IDebugControl unavailable");
  checked(client->QueryInterface(IID_IDebugDataSpaces,reinterpret_cast<void**>(&d.p)),"IDebugDataSpaces unavailable");
  checked(client->QueryInterface(IID_IDebugRegisters,reinterpret_cast<void**>(&r.p)),"IDebugRegisters unavailable");
  checked(client->QueryInterface(IID_IDebugSymbols,reinterpret_cast<void**>(&s.p)),"IDebugSymbols unavailable");
 }
 hfibridge::U now()override{return GetTickCount64();}
 hfibridge::Snapshot capture(const hfibridge::Request&q)override{
  hfibridge::Snapshot out;ULONG status=0,actual=0,effective=0,cls=0,qualifier=0;ULONG64 pc=0;
  checked(c->GetExecutionStatus(&status),"GetExecutionStatus failed");checked(c->GetActualProcessorType(&actual),"GetActualProcessorType failed");checked(c->GetEffectiveProcessorType(&effective),"GetEffectiveProcessorType failed");checked(c->GetDebuggeeType(&cls,&qualifier),"GetDebuggeeType failed");
  hfibridge::require(status==DEBUG_STATUS_BREAK&&actual==IMAGE_FILE_MACHINE_ARM64&&effective==actual&&cls==DEBUG_CLASS_KERNEL&&qualifier==DEBUG_KERNEL_CONNECTION,"requires stopped live ARM64 kernel");
  checked(r->GetInstructionOffset(&pc),"GetInstructionOffset failed");out.pc=pc;
  ULONG index=0;ULONG64 modbase=0;checked(s->GetModuleByOffset(q.base,0,&index,&modbase),"current module missing");hfibridge::require(modbase==q.base,"current module base mismatch");
  DEBUG_MODULE_PARAMETERS params{};checked(s->GetModuleParameters(1,&modbase,0,&params),"GetModuleParameters failed");
  hfibridge::require(params.Base==q.base&&params.TimeDateStamp==q.timestamp&&params.Size==q.imagesize&&!(params.Flags&DEBUG_MODULE_UNLOADED),"current module metadata mismatch");
  char image[1024]={},name[128]={},loaded[1024]={};ULONG ni=0,nn=0,nl=0;
  checked(s->GetModuleNames(index,q.base,image,sizeof(image),&ni,name,sizeof(name),&nn,loaded,sizeof(loaded),&nl),"GetModuleNames failed/truncated");
  hfibridge::require(ni>0&&ni<=sizeof(image)&&nn>0&&nn<=sizeof(name)&&nl<=sizeof(loaded),"missing module names");
  std::string module(name),path(image);std::transform(module.begin(),module.end(),module.begin(),[](unsigned char ch){return static_cast<char>(std::tolower(ch));});
  std::string leaf=path.substr(path.find_last_of("/\\")==std::string::npos?0:path.find_last_of("/\\")+1);std::transform(leaf.begin(),leaf.end(),leaf.begin(),[](unsigned char ch){return static_cast<char>(std::tolower(ch));});
  hfibridge::require(module=="qcdxkm8250"&&leaf=="qcdxkm8250.sys","current image name mismatch");
  IMAGE_DOS_HEADER dos{};read(q.base,&dos,sizeof(dos));hfibridge::require(dos.e_magic==IMAGE_DOS_SIGNATURE&&dos.e_lfanew>=static_cast<LONG>(sizeof(dos))&&dos.e_lfanew<0x1000,"target DOS header invalid");
  IMAGE_NT_HEADERS64 nt{};read(q.base+dos.e_lfanew,&nt,sizeof(nt));hfibridge::require(nt.Signature==IMAGE_NT_SIGNATURE&&nt.FileHeader.Machine==IMAGE_FILE_MACHINE_ARM64&&nt.FileHeader.TimeDateStamp==q.timestamp&&nt.FileHeader.SizeOfOptionalHeader==sizeof(IMAGE_OPTIONAL_HEADER64)&&nt.OptionalHeader.Magic==IMAGE_NT_OPTIONAL_HDR64_MAGIC&&nt.OptionalHeader.SizeOfImage==q.imagesize&&nt.OptionalHeader.AddressOfEntryPoint==hfibridge::EntryRva,"target PE header identity mismatch");
  ULONG opcode=0, got=0;
  const HRESULT opcodeHr=d->ReadVirtual(q.base+hfibridge::TimeoutRva,&opcode,sizeof(opcode),&got);
  if(opcodeHr==HRESULT_FROM_WIN32(ERROR_READ_FAULT) && got==0){
   out.opcode=hfibridge::UnreadableOpcode;
   if(pc==q.entry){
    ULONG entryWord=0;read(pc,&entryWord,sizeof(entryWord));
    hfibridge::require(entryWord==0xd503237f,"live entry fingerprint mismatch");
   }
  }else{
   check_read(opcodeHr,q.base+hfibridge::TimeoutRva,sizeof(opcode),got);
   out.opcode=opcode;
  }
  out.facts.base=q.base;out.facts.timestamp=params.TimeDateStamp;out.facts.size=params.Size;out.facts.entry=nt.OptionalHeader.AddressOfEntryPoint;out.facts.machine=actual;out.facts.status=status;out.facts.cls=cls;out.facts.qualifier=qualifier;out.facts.module=module;out.facts.image=path;
  ULONG x23index=0;DEBUG_VALUE x23{};checked(r->GetIndexByName("x23",&x23index),"x23 register index unavailable");checked(r->GetValue(x23index,&x23),"x23 register value unavailable");hfibridge::require(x23.Type==DEBUG_VALUE_INT64,"x23 register type is not INT64");out.facts.w23=static_cast<ULONG>(x23.I64);
  ULONG count=0;checked(c->GetNumberBreakpoints(&count),"GetNumberBreakpoints failed");hfibridge::require(count<=256,"inventory exceeds safe bound");hfibridge::U used=0;
  for(ULONG i=0;i<count;++i){IDebugBreakpoint*p=nullptr;checked(c->GetBreakpointByIndex(i,&p),"GetBreakpointByIndex failed");hfibridge::require(p,"null breakpoint");auto b=breakpoint(p);if(b.type==1&&(b.flags&4)&&(b.access&4))++used;out.bps.push_back(b);}
  hfibridge::require(used<=2,"more than two execution breakpoints");out.free=2-used;std::sort(out.bps.begin(),out.bps.end(),[](const hfibridge::BP&a,const hfibridge::BP&b){return a.id<b.id;});tracker->facts(out.facts,q);return out;
 }
 void add_disabled(const hfibridge::Request&q)override{
  hfibridge::require(now()<q.deadline,"absolute deadline before AddBreakpoint");
  IDebugBreakpoint*p=nullptr;checked(c->AddBreakpoint(DEBUG_BREAKPOINT_DATA,17,&p),"AddBreakpoint failed (partial outcome possible)");hfibridge::require(p,"AddBreakpoint returned null");
  // New objects must be disabled before any field write. Never auto-remove a
  // partially configured object; uncertain ownership is a HOLD for the host.
  ULONG id=0,flags=0,type=0,proc=0;checked(p->GetId(&id),"new GetId failed");checked(p->GetFlags(&flags),"new GetFlags failed");checked(p->GetType(&type,&proc),"new GetType failed");
  hfibridge::require(id==17&&!(flags&DEBUG_BREAKPOINT_ENABLED)&&type==DEBUG_BREAKPOINT_DATA&&proc==IMAGE_FILE_MACHINE_ARM64,"new object not disabled expected ID/type");
  checked(p->SetFlags(DEBUG_BREAKPOINT_ONE_SHOT),"SetFlags one-shot failed");checked(p->SetOffset(q.base+hfibridge::TimeoutRva),"SetOffset failed");checked(p->SetDataParameters(4,DEBUG_BREAK_EXECUTE),"SetDataParameters Size4 execute failed");checked(p->SetCommand(hfibridge::marker(q.owner).c_str()),"SetCommand stop marker failed");
 }
 void enable(const hfibridge::Request&q)override{auto p=exact(q,DEBUG_BREAKPOINT_ONE_SHOT);tracker->arm(q);hfibridge::require(now()<q.deadline,"absolute deadline before enable LAST");checked(p->AddFlags(DEBUG_BREAKPOINT_ENABLED),"enable LAST failed");}
 void remove(const hfibridge::Request&q)override{auto p=exact(q,DEBUG_BREAKPOINT_ONE_SHOT|DEBUG_BREAKPOINT_ENABLED);tracker->verify(q);hfibridge::require(tracker->epoch()==q.epoch,"module event before clear");hfibridge::require(now()<q.deadline,"absolute deadline before RemoveBreakpoint");checked(c->RemoveBreakpoint(p),"RemoveBreakpoint failed");tracker->clear_arm();/* Removed BP storage is invalid: never Release it. */}
};
}

extern "C" __declspec(dllexport) HRESULT CALLBACK DebugExtensionInitialize(PULONG version,PULONG flags){if(!version||!flags)return E_INVALIDARG;*version=DEBUG_EXTENSION_VERSION(1,0);*flags=0;return S_OK;}
extern "C" __declspec(dllexport) void CALLBACK DebugExtensionUninitialize(){if(tracker)tracker->shutdown();}
extern "C" __declspec(dllexport) HRESULT CALLBACK hfi(PDEBUG_CLIENT4 client,PCSTR args){
 if(!client)return E_INVALIDARG;
 Interface<IDebugControl> output;HRESULT hr=client->QueryInterface(IID_IDebugControl,reinterpret_cast<void**>(&output.p));if(hr!=S_OK)return hr;
 hfibridge::Request q;hfibridge::Result v;
 try{q=hfibridge::parse(args);ensure_tracker(client,q);DbgEngine engine(client);v=hfibridge::run(engine,q);}catch(const hfibridge::Failure&f){v.error=f.what();v.hr=f.hr;}catch(const std::exception&f){v.error=f.what();v.hr=E_FAIL;}
 std::string line="HFI_BRIDGE_JSON:"+hfibridge::json(q,v);hr=output->Output(DEBUG_OUTPUT_NORMAL,"%s\n",line.c_str());return hr==S_OK?S_OK:hr;
}
