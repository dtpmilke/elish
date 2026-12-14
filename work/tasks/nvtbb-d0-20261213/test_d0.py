from pathlib import Path
import subprocess,sys
s=Path('nvtbb.c').read_text(encoding='utf-8-sig')
def body(start):
    i=s.index(start)
    return s[i:s.index('\n}',i)+2]
gate=body('static LONG\nNvtGateSet')
init=s[s.index('    RegMark(L"Stage", 5);'):s.index('    NvtDiag("after fw");')]
exitfn=body('static NTSTATUS\nEvtD0Exit(')
assert 'if (NvtGateSet' not in exitfn and 'KeWaitForSingleObject(&Ctx->ParkedEvent' in exitfn
code=r'''
#include <assert.h>
#include <stdio.h>
#include <string.h>
#define NVT_FIX_D0
#define TRUE 1
#define FALSE 0
#define KeAcquireSpinLock(a,b) ((void)0)
#define KeReleaseSpinLock(a,b) ((void)0)
#define InterlockedExchange(p,v) (*(p)=(v))
#define InterlockedIncrement(p) (++*(p))
#define KeClearEvent(p) (*(p)=0)
#define KeSetEvent(p,a,b) (*(p)=1)
typedef int LONG,BOOLEAN,KIRQL;
typedef struct {int D0Active,DispOn,GateUp,PauseEvent,ResumeEvent,ParkedEvent;} Dev,*PDEVICE_CONTEXT;
int gMmioOff,gPauseEpoch;
''' + gate + r'''
#define RegMark(...)
#define NvtLog(...)
#define BbSetup()
#define RegReadDword(a,b) 1
#define RTL_NUMBER_OF(a) 2
#define NvtUnpackFw(a) (++allocs==1)
#define ParseHeader(a,b) 1
#define NvtFreeFw() (allocs=0)
#define KeQueryPerformanceCounter(p) 0
#define SleepMs(a)
#define RtlZeroMemory(a,b) memset(a,0,b)
#define NvtReadAt(...) inject(3)
#define NvtCheckChip() (!inject(1))
#define NvtDownloadOnce(a) (!inject(2) && mode!=4)
Dev ctx;
int mode,fired,allocs,fast,stop;
int inject(int step){
 if(mode!=step || fired) return 0;
 fired=1;
 assert(NvtGateSet(&ctx,-1,0)==1);
 assert(NvtGateSet(&ctx,0,-1)==0 && ctx.PauseEvent && !ctx.ParkedEvent && gMmioOff);
 if(fast){NvtGateSet(&ctx,1,1);}
 return 1;
}
int waitTick(Dev *d){
 if(stop && fired)return 0;
 if(d->PauseEvent){
   d->ParkedEvent=1;
   NvtGateSet(d,1,-1);
   assert(!d->GateUp);
   NvtGateSet(d,-1,1);
   assert(d->ParkedEvent);
   NvtGateSet(d,0,-1);
   assert(d->ParkedEvent && !d->ResumeEvent);
   NvtGateSet(d,1,-1);
   d->ParkedEvent=0;
 }
 return d->GateUp;
}
#define NvtWaitTick(c,t) waitTick(c)
int run(Dev *Ctx){
 struct {int QuadPart;} Timeout;
 int Panel,Try,T0,gSlow=0,epoch;
 unsigned char B[40];
''' + init + r'''
 assert(!gMmioOff && epoch==gPauseEpoch && allocs==1);
 return 1;
out: NvtFreeFw();return 0;
}
int main(void){
 for(mode=0;mode<=4;mode++)for(fast=0;fast<2;fast++)for(stop=0;stop<2;stop++){
   ctx=(Dev){1,1,1,0,0,0};fired=gMmioOff=0;
   int ok=run(&ctx);
   assert(fired==(mode>0 && mode<4));
   assert(ok==(mode!=4 && !(stop && fired)));
   if(!ok)assert(!allocs);
 }
 puts("PASS D0: 20 init cases, chip/download/fwinfo pause, rapid resume, stop, real failure");
}
'''
d=Path(sys.argv[1])
(d/'gate.c').write_text(code,encoding='utf-8')
subprocess.run(['clang','-std=c11',d/'gate.c','-o',d/'gate.exe'],check=True)
subprocess.run([d/'gate.exe'],timeout=5,check=True)
