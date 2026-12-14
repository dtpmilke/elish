/* Real board lifecycle and config state machine. Mock only hardware,
   independent DDR service and the unrelated GMU mapping preflight. */
#include "../src/elish_bw.h"
static int route,locked;
static uint64_t sequence;
static unsigned received;
static int EnterVote(void *ctx){if (ctx!=&route || locked) ++bad; locked=1; return 0;}
static void LeaveVote(void *ctx){if(ctx!=&route || !locked) ++bad; locked=0;}
static int DdrSubmit(void *c,uint64_t n,uint64_t peak)
{ (void)c;(void)n;(void)peak; ++bad;return -1; }
static int DdrAck(void *c,unsigned polls,uint64_t *n,uint64_t *peak)
{ (void)c;(void)polls;(void)n;(void)peak; ++bad;return -1; }
static int SubmitVote(PVOID c,uint64_t n,BOOLEAN enable)
{
    if (!locked || c!=&route || route!=2 || n!=sequence+1) ++bad;
    received=enable ? 3 : 0;
    sequence=n;
    return 0;
}
static int ReadVote(PVOID c,unsigned polls,uint64_t *n,unsigned *mask)
{
    if (c!=&route || !polls) ++bad;
    *mask=received;
    *n=sequence;
    return route==0;
}
static NTSTATUS BeginVote(PVOID c,BOOLEAN enable,uint64_t *n,uint32_t words[2])
{
    if (!locked || c!=&route || route!=1) ++bad;
    words[0]=words[1]=enable?0x20000000u:0;
    *n=++sequence;
    return STATUS_SUCCESS;
}
static VOID FinishVote(PVOID c,uint64_t n,BOOLEAN done)
{ if (!locked || c!=&route || n!=sequence || !done) ++bad; }
static NTSTATUS FakePin(PVOID c,PDEVICE_OBJECT d,ULONG id,ULONG bank)
{ (void)c;(void)d;(void)id;(void)bank;++bad;return STATUS_NOT_SUPPORTED; }
static NTSTATUS FakeUnpin(PVOID c)
{ (void)c;++bad;return STATUS_NOT_SUPPORTED; }
static NTSTATUS FakeSync(PVOID c,PVOID v,BOOLEAN *out)
{ (void)c;(void)v;(void)out;++bad;return STATUS_NOT_SUPPORTED; }
static NTSTATUS FakeUnmap(PVOID c,PVOID v,PVOID t,BOOLEAN *out)
{ (void)t;return FakeSync(c,v,out); }
static int FakeStart(ElishRpmhTx *tx,uint64_t n)
{ tx->token=n;return 0; }
static int FakePoll(ElishRpmhTx *tx,unsigned polls)
{
    if (!locked || !polls || !tx->token || tx->token!=sequence) return ELISH_RPMH_INVALID;
    /* rpmh_boot.c finish() retires the transaction, not the active vote. */
    tx->token=0;
    return ELISH_RPMH_OK;
}
#define ElishBandwidthDb(db,sz) ((db)!=NULL && (sz)!=0)
#define ElishValidateGmuRequest(ops,h,l) ((ops)->stream_id==5)
#define ElishInitConfigApss(a,b) ((a)->initialized ? STATUS_SUCCESS : STATUS_INVALID_PARAMETER)
#define ElishDropConfigApss(a) ((a)->initialized ? STATUS_SUCCESS : STATUS_INVALID_PARAMETER)
#define elish_rpmh_cfg_start(t,i,n,w) FakeStart(t,n)
#define elish_rpmh_cfg_poll(t,n) FakePoll(t,n)
#define elish_rpmh_cfg_cancel_unsubmitted(t) ((t)->token ? -1 : 0)
#include "../src/elish_board_source.c"
