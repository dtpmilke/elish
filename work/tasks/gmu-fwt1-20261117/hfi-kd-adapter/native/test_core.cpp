#include "hfi_core.hpp"
#include <functional>
#include <iostream>
using namespace hfibridge;
Request request(std::string op="install") {Request r;r.op=op;r.req=std::string(32,'1');r.owner=std::string(32,'a');r.session="abcd";r.boot="ef01";r.epoch=std::string(48,'2');r.base=0xfffff80010000000ULL;r.entry=r.base+EntryRva;r.timestamp=1730296304;r.imagesize=0x35b000;r.maxms=5000;r.deadline=6000;return r;}
Snapshot snapshot(const Request&r){Snapshot s;s.pc=r.entry;s.opcode=Opcode;s.free=2;s.facts.base=r.base;s.facts.timestamp=r.timestamp;s.facts.size=r.imagesize;s.facts.entry=EntryRva;s.facts.machine=0xaa64;s.facts.status=6;s.facts.cls=1;s.facts.module="qcdxkm8250";s.facts.image="qcdxkm8250.sys";s.facts.incarnation=r.epoch;s.facts.epoch_verified=true;return s;}
struct Fake final:Engine {Snapshot s;U time=1000;unsigned captures=0,adds=0,enables=0,removes=0;bool fail_add=false,fail_enable=false;std::function<void(Fake&)> hook;
 explicit Fake(const Request&r):s(snapshot(r)){}U now()override{return time;}Snapshot capture(const Request&)override{++captures;if(hook)hook(*this);return s;}
 void add_disabled(const Request&r)override{++adds;s.bps.push_back(expected(r,16));if(fail_add)throw Failure("set failure");}
 void enable(const Request&)override{++enables;if(fail_enable)throw Failure("enable failure");s.bps.back().flags=20;--s.free;}
 void remove(const Request&)override{++removes;s.bps.erase(std::remove_if(s.bps.begin(),s.bps.end(),[](const BP&b){return b.id==17;}),s.bps.end());++s.free;}
};
unsigned passed=0;void test(const char*name,const std::function<void()>&f){try{f();++passed;std::cout<<"PASS "<<name<<'\n';}catch(const std::exception&e){std::cerr<<"FAIL "<<name<<": "<<e.what()<<'\n';std::exit(1);}}
void check(bool b){if(!b)throw std::runtime_error("assertion failed");}
int main(){
 test("install exact enabled fields after disabled stage",[]{auto r=request();Fake f(r);auto v=run(f,r);check(v.ok&&v.mutation=="installed"&&f.adds==1&&f.enables==1&&f.removes==0&&v.before.free==2&&v.after.free==1&&*find(v.after,17)==expected(r));});
 test("clear only owned17",[]{auto r=request("clear");Fake f(r);f.s.bps={expected(r)};f.s.free=1;auto v=run(f,r);check(v.ok&&f.removes==1&&!find(v.after,17));});
 test("inspect read only with bootstrap epoch",[]{auto r=request("inspect");Fake f(r);r.epoch="0";auto v=run(f,r);check(v.ok&&f.adds+f.removes+f.enables==0&&v.before==v.after);});
 test("expired queue refuses before capture",[]{auto r=request();Fake f(r);f.time=r.deadline;auto v=run(f,r);check(!v.ok&&f.adds==0&&f.enables==0);});
 test("deadline during configuration never enables",[]{auto r=request();Fake f(r);f.hook=[&](Fake&x){if(x.captures==3)x.time=r.deadline;};auto v=run(f,r);check(!v.ok&&f.adds==1&&f.enables==0&&f.removes==0&&find(f.s,17)->flags==16);});
 test("maxms budget before mutation",[]{auto r=request();Fake f(r);f.hook=[&](Fake&x){if(x.captures==2)x.time=1000+r.maxms;};auto v=run(f,r);check(!v.ok&&f.adds==0);});
 test("wrong entry pc",[]{auto r=request();Fake f(r);f.s.pc+=4;check(!run(f,r).ok&&f.adds==0);});
 test("opcode unmapped represented refusal",[]{auto r=request();Fake f(r);f.s.opcode=0;check(!run(f,r).ok&&f.adds==0);});
 test("HFI1r2 entry read fault: install and preserve unknown opcode",[]{auto r=request();Fake f(r);f.s.opcode=UnreadableOpcode;auto v=run(f,r);check(v.ok&&f.enables==1&&snapshotjson(v.before).find("\"timeout_opcode\":null")!=std::string::npos);});
 test("hit requires readable opcode",[]{auto r=request("inspect");Fake f(r);f.s.pc=r.base+TimeoutRva;f.s.opcode=UnreadableOpcode;check(!run(f,r).ok);});
 test("ID17 collision",[]{auto r=request();Fake f(r);auto b=expected(r);b.command="foreign";f.s.bps={b};f.s.free=1;check(!run(f,r).ok&&f.adds==0&&f.removes==0);});
 test("no free execution slot",[]{auto r=request();Fake f(r);auto a=expected(r),b=a;a.id=1;b.id=2;f.s.bps={a,b};f.s.free=0;check(!run(f,r).ok&&f.adds==0);});
 test("slot contradiction",[]{auto r=request();Fake f(r);f.s.bps={expected(r)};check(!run(f,r).ok&&f.adds==0);});
 test("foreign owner cannot clear",[]{auto r=request("clear");Fake f(r);auto b=expected(r);b.command=marker(std::string(32,'b'));f.s.bps={b};f.s.free=1;check(!run(f,r).ok&&f.removes==0);});
 test("disabled partial object remains HOLD",[]{auto r=request("clear");Fake f(r);f.s.bps={expected(r,16)};check(!run(f,r).ok&&f.removes==0);});
 test("new foreign before mutation",[]{auto r=request();Fake f(r);f.hook=[&](Fake&x){if(x.captures==2){auto b=expected(r,16);b.id=2;x.s.bps={b};}};check(!run(f,r).ok&&f.adds==0);});
 test("foreign change after mutation HOLD",[]{auto r=request();Fake f(r);f.hook=[&](Fake&x){if(x.captures==4){auto b=expected(r,16);b.id=22;x.s.bps.push_back(b);}};auto v=run(f,r);check(!v.ok&&v.mutation=="partial"&&f.enables==1&&f.removes==0);});
 test("configuration failure no blind removal",[]{auto r=request();Fake f(r);f.fail_add=true;auto v=run(f,r);check(!v.ok&&v.mutation=="partial"&&f.enables==0&&f.removes==0);});
 test("enable failure no automatic clear",[]{auto r=request();Fake f(r);f.fail_enable=true;auto v=run(f,r);check(!v.ok&&f.removes==0&&find(f.s,17)->flags==16);});
 test("module incarnation mismatch",[]{auto r=request();Fake f(r);f.s.facts.incarnation="different";check(!run(f,r).ok&&f.adds==0);});
 test("unverified module observation",[]{auto r=request();Fake f(r);f.s.facts.epoch_verified=false;check(!run(f,r).ok&&f.adds==0);});
 test("module event between checks",[]{auto r=request();Fake f(r);f.hook=[](Fake&x){if(x.captures==2)x.s.facts.incarnation="changed";};check(!run(f,r).ok&&f.adds==0);});
 test("module event before enable",[]{auto r=request();Fake f(r);f.hook=[](Fake&x){if(x.captures==3)x.s.facts.incarnation="changed";};check(!run(f,r).ok&&f.adds==1&&f.enables==0);});
 test("requires stopped remote ARM64 kernel",[]{for(unsigned n=0;n<4;++n){auto r=request();Fake f(r);if(n==0)f.s.facts.status=1;if(n==1)f.s.facts.machine=0x8664;if(n==2)f.s.facts.cls=2;if(n==3)f.s.facts.qualifier=1;check(!run(f,r).ok&&f.adds==0);}});
 test("unknown inventory type flags data",[]{for(unsigned n=0;n<4;++n){auto r=request();Fake f(r);auto b=expected(r,16);b.id=1;if(n==0)b.type=2;if(n==1)b.flags=0x100;if(n==2)b.size=0;if(n==3)b.access=0;f.s.bps={b};check(!run(f,r).ok&&f.adds==0);}});
 test("stop marker no continue and owner parses exact",[]{auto r=request();auto b=expected(r);check(owner(b)==r.owner&&b.command==".echo [HFI-TIMEOUT-STOP:"+r.owner+"]; r pc");b.command+="; g";check(owner(b).empty());});
 test("owned callback hex STATUS_TIMEOUT confirms",[]{auto b=expected(request());check(confirms_hit(b,b,b.address,0x102));});
 test("decimal102 is not STATUS_TIMEOUT",[]{auto b=expected(request());check(!confirms_hit(b,b,b.address,102));});
 test("callback wrong PC fields owner reject",[]{auto b=expected(request());check(!confirms_hit(b,b,b.address+4,0x102));for(unsigned n=0;n<4;++n){auto changed=b;if(n==0)changed.flags=16;if(n==1)changed.size=1;if(n==2)changed.command=marker(std::string(32,'b'));if(n==3)changed.id=18;check(!confirms_hit(changed,b,b.address,0x102));}});
 const std::string wire="inspect req="+std::string(32,'1')+" owner="+std::string(32,'a')+" base=fffff80010000000 entry=fffff800101335f0 timestamp=672239f0 imagesize=35b000 session=abcd boot=ef01 maxms=1388 version=1 deadline=1770 epoch=0";
 test("strict fixed wire",[&]{check(parse(wire.c_str()).base==request().base);});
 test("wire rejects arbitrary and duplicate commands",[&]{for(auto suffix:{" g"," extra=1"," req=aa"," ;g"}){bool refused=false;try{parse((wire+suffix).c_str());}catch(...){refused=true;}check(refused);}});
 test("mutation cannot bootstrap epoch",[&]{auto bad=wire;bad.replace(0,7,"install");bool refused=false;try{parse(bad.c_str());}catch(...){refused=true;}check(refused);});
 std::cout<<"TOTAL "<<passed<<" native core cases\n";auto r=request("inspect");Fake f(r);std::cout<<"HFI_BRIDGE_JSON:"<<json(r,run(f,r))<<'\n';
}
