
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
static LONG
NvtGateSet(PDEVICE_CONTEXT Ctx, LONG D0Active, LONG DispOn)
{
    KIRQL   Old;
    LONG    Action = 0;
    BOOLEAN WantUp;

    KeAcquireSpinLock(&Ctx->StateLock, &Old);
    if (D0Active >= 0) {
        Ctx->D0Active = D0Active;
    }

    if (DispOn >= 0) {
        Ctx->DispOn = DispOn;
    }

    WantUp = Ctx->D0Active != 0 && Ctx->DispOn != 0;
    if (WantUp && !Ctx->GateUp) {
        Ctx->GateUp = TRUE;
        InterlockedExchange(&gMmioOff, 0);       /* сначала разрешить MMIO, затем будить */
        KeClearEvent(&Ctx->PauseEvent);
        KeSetEvent(&Ctx->ResumeEvent, IO_NO_INCREMENT, FALSE);
        Action = 2;
    } else if (!WantUp && Ctx->GateUp) {
        Ctx->GateUp = FALSE;
        InterlockedIncrement(&gPauseEpoch);
        InterlockedExchange(&gMmioOff, 1);
        /* Only the worker revokes its park acknowledgement, under this lock. */
        KeClearEvent(&Ctx->ResumeEvent);
        KeSetEvent(&Ctx->PauseEvent, IO_NO_INCREMENT, FALSE);
        Action = 1;
    }

    KeReleaseSpinLock(&Ctx->StateLock, Old);
    return Action;
}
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
    RegMark(L"Stage", 5);
    NvtLog("nvtbb start\r\n");
#ifdef NVT_FIX_D0
restartInit:
    NvtFreeFw();
    Timeout.QuadPart = 0;
    if (!NvtWaitTick(Ctx, &Timeout)) goto out;
    epoch = gPauseEpoch;
    if (gMmioOff) goto restartInit;
#endif
    BbSetup();
    if (!NvtCheckChip()) {
#ifdef NVT_FIX_D0
        if (gMmioOff || epoch != gPauseEpoch) goto restartInit;
#endif
        NvtLog("fast spi: chip not detected, falling back to slow spi\r\n");
        gSlow = TRUE;
        BbSetup();
    }

    if (!NvtCheckChip()) {
#ifdef NVT_FIX_D0
        if (gMmioOff || epoch != gPauseEpoch) goto restartInit;
#endif
        RegMark(L"Stage", 0x50);
        NvtLog("NT36523 not detected\r\n");
        goto out;
    }

    Panel = RegReadDword(L"Panel", 1);
    if (Panel < 1 || Panel > RTL_NUMBER_OF(gNvtFws)) {
        Panel = 1;
    }

#ifdef NVT_FIX_IDLEPOLL
    /* 8 мс — рабочий темп; в простое 60 мс (NVT_IDLE_POLL_MS). Меньше 8 мс нет смысла,
       больше 1 с — заметная задержка первого касания. */
    gIdlePollMs = RegReadDword(L"NvtIdlePollMs", NVT_IDLE_POLL_MS);
    if (gIdlePollMs < 8) {
        gIdlePollMs = 8;
    }

    if (gIdlePollMs > 1000) {
        gIdlePollMs = 1000;
    }
#endif

    NvtLog("panel %u: %s\r\n", Panel, gNvtFws[Panel - 1].Name);
    if (!NvtUnpackFw(Panel - 1) || !ParseHeader(gNvtFw, gNvtFwSize)) {
        goto out;
    }

    T0 = KeQueryPerformanceCounter(&Freq);
    for (Try = 0; Try < 3; Try++) {
#ifdef NVT_FIX_D0
        if (gMmioOff || epoch != gPauseEpoch) goto restartInit;
#endif
        if (NvtDownloadOnce(gNvtFw)) {
            break;
        }
#ifdef NVT_FIX_D0
        if (gMmioOff || epoch != gPauseEpoch) goto restartInit;
#endif

        if (Try == 1 && !gSlow) {
            NvtLog("fast spi: download failed, falling back to slow spi\r\n");
            gSlow = TRUE;
            BbSetup();
        }
    }

    NvtLog("download %s in %u ms (try %u, %s spi)\r\n", Try < 3 ? "ok" : "FAILED",
           (ULONG)((KeQueryPerformanceCounter(NULL).QuadPart - T0.QuadPart) * 1000 / Freq.QuadPart), Try, gSlow ? "slow" : "fast");
    RegMark(L"Download", Try);
#ifdef NVT_FIX_D0
    if (gMmioOff || epoch != gPauseEpoch) goto restartInit;
#endif
    if (Try == 3) {
        goto out;
    }

    RegMark(L"Stage", 6);

    SleepMs(100);
    RtlZeroMemory(B, sizeof(B));
    NvtReadAt(EVENT_BUF_ADDR | EVENT_MAP_FWINFO, B, 38);
#ifdef NVT_FIX_D0
    if (gMmioOff || epoch != gPauseEpoch) goto restartInit;
#endif
    NvtLog("fw ver %02x/%02x x_num %u y_num %u abs %u x %u\r\n", B[0], B[1], B[2], B[3],
           (B[4] << 8) | B[5], (B[6] << 8) | B[7]);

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
