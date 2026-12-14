#pragma once
#include <algorithm>
#include <cstdint>
#include <map>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>

namespace hfibridge {
using U = std::uint64_t;
constexpr U EntryRva=0x1335f0, TimeoutRva=0x2bec5c, Opcode=0x90fff468;
struct Failure: std::runtime_error { long hr; Failure(const std::string& s,long h=0x80004005L):runtime_error(s),hr(h){} };
inline void require(bool b,const char*s) { if(!b) throw Failure(s); }
inline std::string quote(const std::string&s) { std::string o="\""; for(unsigned char c:s) { if(c=='"'||c=='\\') {o+='\\';o+=c;} else if(c<32||c>=127) {const char*h="0123456789abcdef";o+="\\u00";o+=h[c>>4];o+=h[c&15];} else o+=c;}return o+'"'; }
inline bool hex(const std::string&s,std::size_t min,std::size_t max) { return s.size()>=min&&s.size()<=max&&s.find_first_not_of("0123456789abcdef")==std::string::npos; }
inline U number(const std::string&s) { require(hex(s,1,16),"invalid numeric hex"); return std::stoull(s,nullptr,16); }
struct Request {std::string op,req,owner,session,boot,epoch; U base=0,entry=0,timestamp=0,imagesize=0,maxms=0,deadline=0;};
inline Request parse(const char*args) {
  require(args&&std::string(args).size()<=2048,"missing/oversize request");
  std::istringstream in(args); Request r;in>>r.op; require(r.op=="inspect"||r.op=="install"||r.op=="clear","unknown operation");
  std::map<std::string,std::string> m;std::string t;while(in>>t){auto p=t.find('=');require(p!=std::string::npos&&p>0,"invalid token");require(m.emplace(t.substr(0,p),t.substr(p+1)).second,"duplicate token");}
  require(m.size()==12,"exact fixed token set required");for(auto k:{"req","owner","base","entry","timestamp","imagesize","session","boot","maxms","version","deadline","epoch"})require(m.count(k),"missing/unknown token");
  require(m["version"]=="1","unsupported wire version");r.req=m["req"];r.owner=m["owner"];r.session=m["session"];r.boot=m["boot"];
  r.epoch=m["epoch"];require(hex(r.epoch,1,48)&&(r.op=="inspect"||r.epoch!="0"),"native observed epoch required for mutation");
  require(hex(r.req,32,32)&&hex(r.owner,32,32)&&hex(r.session,1,128)&&hex(r.boot,1,128),"invalid proof token");
  r.base=number(m["base"]);r.entry=number(m["entry"]);r.timestamp=number(m["timestamp"]);r.imagesize=number(m["imagesize"]);r.maxms=number(m["maxms"]);r.deadline=number(m["deadline"]);require(r.deadline>0,"absolute deadline required");
  require(r.base>=0xffff800000000000ULL&&r.base<=0xffffffffffc00000ULL&&!(r.base&0xfff),"invalid kernel module base");
  require(r.entry==r.base+EntryRva&&r.timestamp==1730296304&&r.imagesize>TimeoutRva+4&&r.imagesize<=0x400000&&r.maxms>=1&&r.maxms<=5000,"request identity/budget mismatch");return r;
}
struct BP {U id=0,type=0,processor=0,flags=0,size=0,access=0,address=0;std::string command;
 bool operator==(const BP&o)const{return id==o.id&&type==o.type&&processor==o.processor&&flags==o.flags&&size==o.size&&access==o.access&&address==o.address&&command==o.command;}
};
inline std::string marker(const std::string&o){return ".echo [HFI-TIMEOUT-STOP:"+o+"]; r pc";}
inline std::string owner(const BP&b){std::string p=".echo [HFI-TIMEOUT-STOP:";if(b.command.size()==p.size()+32+7&&b.command.substr(0,p.size())==p&&b.command.substr(p.size()+32)=="]; r pc"&&hex(b.command.substr(p.size(),32),32,32))return b.command.substr(p.size(),32);return "";}
inline BP expected(const Request&r,U flags=0x14){return BP{17,1,0xaa64,flags,4,4,r.base+TimeoutRva,marker(r.owner)};}
inline bool confirms_hit(const BP&observed,const BP&owned,U pc,U w23){return observed==owned&&pc==owned.address&&w23==0x102&&!owner(observed).empty();}
struct Facts {U base=0,timestamp=0,size=0,entry=0,machine=0,status=0,cls=0,qualifier=0;std::string module,image;U w23=0;std::string incarnation,hit_owner;bool epoch_verified=false,hit_confirmed=false;
 bool operator==(const Facts&o)const{return base==o.base&&timestamp==o.timestamp&&size==o.size&&entry==o.entry&&machine==o.machine&&status==o.status&&cls==o.cls&&qualifier==o.qualifier&&module==o.module&&image==o.image&&w23==o.w23&&incarnation==o.incarnation&&hit_owner==o.hit_owner&&epoch_verified==o.epoch_verified&&hit_confirmed==o.hit_confirmed;}
};
constexpr U UnreadableOpcode=0x100000000ULL; // outside the DWORD range
struct Snapshot {U pc=0,opcode=0,free=0;std::vector<BP> bps;Facts facts;
 bool operator==(const Snapshot&o)const{return pc==o.pc&&opcode==o.opcode&&free==o.free&&bps==o.bps&&facts==o.facts;}
};
inline const BP* find(const Snapshot&s,U id){for(auto&b:s.bps)if(b.id==id)return &b;return nullptr;}
inline void validate(const Snapshot&s,const Request&r){
 require(s.facts.machine==0xaa64&&s.facts.status==6&&s.facts.cls==1&&s.facts.qualifier==0,"requires stopped live ARM64 kernel");
 require(s.facts.base==r.base&&s.facts.timestamp==r.timestamp&&s.facts.size==r.imagesize&&s.facts.entry==EntryRva&&s.facts.module=="qcdxkm8250","module identity mismatch");
 require(s.facts.epoch_verified&&!s.facts.incarnation.empty()&&(r.epoch=="0"?r.op=="inspect":s.facts.incarnation==r.epoch),"module incarnation unavailable/changed");
 require(s.opcode==Opcode || (s.opcode==UnreadableOpcode && s.pc!=r.base+TimeoutRva && !s.facts.hit_confirmed),"timeout opcode mismatch/unmapped");require(s.free<=2,"invalid slot count");U used=0,last=~U(0);bool first=true;
 for(auto&b:s.bps){require(first||b.id>last,"duplicate/unsorted IDs");first=false;last=b.id;require(b.type<=1&&b.processor==0xaa64&&(b.flags&~U(0x1f))==0&&!(b.flags&2),"unsupported breakpoint facts");
 if(b.type==1){require((b.size==1||b.size==2||b.size==4||b.size==8)&&(b.access==1||b.access==2||b.access==3||b.access==4),"invalid data breakpoint parameters");if((b.flags&4)&&(b.access&4))++used;}}
 require(used<=2&&s.free==2-used,"execution slot inventory contradiction");
}
inline std::vector<BP> foreign(const Snapshot&s){std::vector<BP> b;for(auto&x:s.bps)if(x.id!=17)b.push_back(x);return b;}
struct Engine {virtual ~Engine()=default;virtual Snapshot capture(const Request&)=0;virtual void add_disabled(const Request&)=0;virtual void enable(const Request&)=0;virtual void remove(const Request&)=0;virtual U now()=0;};
struct Result {bool ok=false,have_before=false,have_after=false;std::string mutation="none",error;long hr=0;Snapshot before,after;};
inline Result run(Engine&e,const Request&r){Result o;U start=e.now();auto deadline=[&]{auto n=e.now();require(n>=start&&n-start<r.maxms&&n<r.deadline,"native request deadline exceeded");};
 try {deadline();o.before=e.capture(r);o.have_before=true;validate(o.before,r);deadline();
  if(r.op=="inspect"){o.after=e.capture(r);o.have_after=true;validate(o.after,r);require(o.before==o.after,"inspect changed during invocation");deadline();o.ok=true;return o;}
  if(r.op=="install"){require(o.before.pc==r.entry,"install requires exact entry PC");require(!find(o.before,17),"ID17 collision");require(o.before.free>=1,"no free execution slot");}
  else {auto b=find(o.before,17);require(b&&*b==expected(r),"clear requires exact owned enabled object");}
  auto checked=e.capture(r);validate(checked,r);require(checked==o.before,"state changed before mutation");deadline();
  o.mutation="partial";
  if(r.op=="install") {e.add_disabled(r);auto disabled=e.capture(r);validate(disabled,r);auto b=find(disabled,17);require(b&&*b==expected(r,0x10),"disabled object readback mismatch");require(foreign(disabled)==foreign(o.before),"foreign objects changed before enable");require(disabled.pc==r.entry&&disabled.facts==o.before.facts,"context changed before enable");deadline();e.enable(r);}
  else e.remove(r);
  o.after=e.capture(r);o.have_after=true;validate(o.after,r);require(o.after.facts==o.before.facts&&o.after.pc==o.before.pc,"post-mutation context changed");require(foreign(o.before)==foreign(o.after),"foreign objects changed after mutation");
  if(r.op=="install"){auto b=find(o.after,17);require(b&&*b==expected(r),"enabled object readback mismatch");}else require(!find(o.after,17),"clear did not remove exact object");
  deadline();o.mutation=r.op=="install"?"installed":"cleared";o.ok=true;
 } catch(const Failure&f){o.error=f.what();o.hr=f.hr;if(!o.have_after){try{o.after=e.capture(r);o.have_after=true;}catch(...){}}}catch(const std::exception&f){o.error=f.what();o.hr=0x80004005L;}
 return o;
}
inline std::string bpjson(const BP&b){std::ostringstream o;o<<"{\"id\":"<<b.id<<",\"kind\":"<<quote(b.type==1?"hardware":"software")<<",\"access\":"<<quote(b.type==0||b.access==4?"execute":b.access==1?"read":b.access==2?"write":"readwrite")<<",\"size\":"<<b.size<<",\"address\":"<<b.address<<",\"one_shot\":"<<((b.flags&16)?"true":"false")<<",\"owner\":"<<quote(owner(b))<<",\"engine_type\":"<<b.type<<",\"processor_type\":"<<b.processor<<",\"flags\":"<<b.flags<<",\"data_access\":"<<b.access<<",\"command_string\":"<<quote(b.command)<<"}";return o.str();}
inline std::string snapshotjson(const Snapshot&s){std::ostringstream o;o<<"{\"pc\":"<<s.pc<<",\"timeout_opcode\":"<<(s.opcode==UnreadableOpcode ? "null" : std::to_string(s.opcode))<<",\"free_execution_slots\":"<<s.free<<",\"breakpoints\":[";bool sep=false;for(auto&b:s.bps){if(sep)o<<',';sep=true;o<<bpjson(b);}o<<"],\"consumed\":[]}";return o.str();}
inline std::string factsjson(const Facts&f){std::ostringstream o;o<<"{\"machine\":"<<quote(f.machine==0xaa64?"ARM64":"UNKNOWN")<<",\"module_base\":"<<f.base<<",\"pe_timestamp\":"<<f.timestamp<<",\"image_size\":"<<f.size<<",\"entry_rva\":"<<f.entry<<",\"module_name\":"<<quote(f.module)<<",\"image_name\":"<<quote(f.image)<<",\"w23\":"<<f.w23<<",\"module_incarnation\":"<<quote(f.incarnation)<<",\"module_epoch_verified\":"<<(f.epoch_verified?"true":"false")<<",\"hit_owner\":"<<quote(f.hit_owner)<<",\"hit_confirmed\":"<<(f.hit_confirmed?"true":"false")<<",\"execution_status\":"<<f.status<<",\"debuggee_type\":"<<f.cls<<",\"debuggee_qualifier\":"<<f.qualifier<<"}";return o.str();}
inline std::string json(const Request&r,const Result&v){std::ostringstream o;o<<"{\"schema\":\"hfi-kd-bridge-v1\",\"request_nonce\":"<<quote(r.req)<<",\"operation\":"<<quote(r.op)<<",\"owner\":"<<quote(r.owner)<<",\"session_assertion\":"<<quote(r.session)<<",\"boot_assertion\":"<<quote(r.boot)<<",\"ok\":"<<(v.ok?"true":"false")<<",\"mutation\":"<<quote(v.mutation)<<",\"before\":"<<(v.have_before?snapshotjson(v.before):"null")<<",\"after\":"<<(v.have_after?snapshotjson(v.after):"null")<<",\"facts\":"<<(v.have_after?factsjson(v.after.facts):v.have_before?factsjson(v.before.facts):"null")<<",\"error\":"<<quote(v.error)<<",\"hr\":"<<static_cast<std::uint32_t>(v.hr)<<"}";return o.str();}
}
