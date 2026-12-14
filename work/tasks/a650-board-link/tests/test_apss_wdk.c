#include "../src/elish_native_power.h"
#include "../src/elish_apss_wdk.h"
#include <assert.h>
#include <stdio.h>
#include <threads.h>
static volatile ULONG registers[2 * 672 / sizeof(ULONG)];
static unsigned reads, writes, triggers, barriers, pins, unpins, fail;
static unsigned cleanupWrites, failAfter, failedRead, clears;
static __declspec(thread) unsigned lock_depth;
static volatile LONG pin_entered, pin_continue;
static void HostLock(PKSPIN_LOCK spin)
{
    while (InterlockedCompareExchange64((volatile LONG64 *)spin, 1, 0)) thrd_yield();
    ++lock_depth;
}
static void HostUnlock(PKSPIN_LOCK spin)
{
    assert(lock_depth == 1);
    --lock_depth;
    InterlockedExchange64((volatile LONG64 *)spin, 0);
}
static ElishApssWdk transport;
static ElishRpmhIo test_io;
static ULONG sample(volatile ULONG *p)
{
    assert(lock_depth == 1 && p >= registers && p < registers + RTL_NUMBER_OF(registers));
    ++reads;
    if (failAfter && cleanupWrites == failAfter && !failedRead) {
        ++failedRead;
        return MAXULONG;
    }
    return *p;
}
static void store(volatile ULONG *p, ULONG v)
{
    assert(lock_depth == 1 && p >= registers && p < registers + RTL_NUMBER_OF(registers));
    ++writes;
    if (failAfter) ++cleanupWrites;
    if (p == registers + 8 / 4) ++clears;
    if (p == registers + 8 / 4) registers[4 / 4] &= ~v;
    else *p = v;
    if (v == 0x1010000) ++triggers;
}
#undef READ_REGISTER_ULONG
#undef WRITE_REGISTER_ULONG
#undef KeInitializeSpinLock
#undef KeAcquireSpinLock
#undef KeReleaseSpinLock
#undef KeMemoryBarrier
#define READ_REGISTER_ULONG(p) sample(p)
#define WRITE_REGISTER_ULONG(p,v) store(p,v)
#define KeInitializeSpinLock(p) (*(p)=0)
#define KeAcquireSpinLock(p,i) (*(i)=0, HostLock(p))
#define KeReleaseSpinLock(p,i) (assert(!(i)), HostUnlock(p))
#define KeMemoryBarrier() (++barriers)
static unsigned pollDelays, injectAt, injectFirst, injectMode;
static void MockPollDelay(unsigned us)
{
    assert(!lock_depth && (us==1 || us==10));
    if (us!=10 || !injectAt || ++pollDelays!=injectAt) return;
    for(unsigned j=0;j<3;++j) registers[injectFirst+j*5]=0x10100;
    if(injectMode==1) registers[injectFirst+5]=MAXULONG;
    if(injectMode==2) registers[1]&=~(1u<<(injectFirst*4/672));
    if(injectMode==3) registers[injectFirst+5]=0x100;
}
#define KeStallExecutionProcessor(us) MockPollDelay(us)
#undef KeGetCurrentIrql
static KIRQL testIrql;
#define KeGetCurrentIrql() testIrql
#include "../src/elish_apss_wdk.c"

static NTSTATUS Pin(PVOID owner, ULONG slot, uint64_t token, ElishApssGrant *g)
{
    assert(owner == &transport && token && !lock_depth);
    assert(ElishRetireApssWdk(&transport) == STATUS_DEVICE_BUSY);
    unsigned unused = 9;
    assert(test_io.claim(test_io.context, 99, &unused) && unused == 9);
    ++pins;
    g->cookie = owner;
    g->slot = slot;
    g->window = registers;
    g->bytes = slot * 672 + 104;
    g->drv_id = 2;
    g->tcs_physical = 0x18220d00u;
    g->token = token;
    switch (fail) {
    case 1: return STATUS_TIMEOUT;
    case 2: g->slot ^= 1; break;
    case 3: g->bytes -= 1; break;
    case 4: g->window = (volatile ULONG *)((ULONG_PTR)registers + 1); break;
    case 5: g->cookie = NULL; break;
    case 6: g->window = (volatile ULONG *)(MAXULONG_PTR - 3); break;
    case 7: g->window = NULL; break;
    case 9: g->drv_id = 9; break;
    case 10: g->tcs_physical = 0x0af21c00u; break;
    case 11: g->tcs_physical = 0x18220000u; break;
    case 12: g->tcs_physical += 4; break;
    case 13: g->token = token - 1; break;
    case 14: g->token = 0; break;
    case 15: g->bytes = 0xf301; break;
    case 16: g->tcs_physical += UINT64_C(0x100000000); break;
    case 17: g->drv_id = 9; g->tcs_physical = 0x0af21c00u; break;
    case 8:
        InterlockedExchange(&pin_entered, 1);
        while (!InterlockedCompareExchange(&pin_continue, 0, 0)) thrd_yield();
        break;
    }
    return STATUS_SUCCESS;
}
static VOID Unpin(PVOID owner, PVOID cookie)
{
    assert(!lock_depth && owner == &transport && cookie == owner);
    unsigned unused = 9;
    assert(test_io.claim(test_io.context, 99, &unused) && unused == 9);
    assert(ElishRetireApssWdk(&transport) == STATUS_DEVICE_BUSY);
    ++unpins;
}

static int ClaimWorker(void *arg)
{
    return test_io.claim(test_io.context, 21, arg);
}
static unsigned ownerLockHeld;
static int EnterOwner(void *context)
{
    assert(context == &transport && !lock_depth);
    if (ownerLockHeld) return -1;
    ownerLockHeld = 1;
    return 0;
}
static void LeaveOwner(void *context)
{
    assert(context == &transport && !lock_depth && ownerLockHeld);
    ownerLockHeld = 0;
}
static void CheckNotice(unsigned s)
{
    ElishDdrOwner ledger = {0};
    ElishDdrClient clients[ELISH_DDR_MAX] = {0};
    for (unsigned i=0;i<ELISH_DDR_MAX;++i) clients[i].id = i+1;
    const uint32_t applied[3] = {0x40000000,0x40000000,0x40000000};
    const ElishDdrLock lock = {&transport,EnterOwner,LeaveOwner};
    const uint64_t token = UINT64_C(0x100000001);
    ElishApssCompletion ok={0}, other={0}, third={0};
    assert(!EnterOwner(&transport));
    assert(!elish_ddr_owner_init(&ledger,&test_io,&lock,clients,ELISH_DDR_MAX,applied));
    assert(!elish_ddr_claim_gpu_locked(&ledger,&ledger));
    ledger.config_owner=&transport;
    assert(elish_ddr_release_gpu_locked(&ledger,&ledger)==ELISH_RPMH_BUSY);
    assert(ledger.gpu_owner==&ledger);
    ledger.config_owner=NULL;
    assert(elish_ddr_gpu_locked(&ledger,&ledger,token,1171875000)==ELISH_DDR_PENDING);
    assert(ElishCaptureApssLocked(&transport,&ledger,1,ELISH_DDR_GPU,&ok)==STATUS_INVALID_DEVICE_STATE);
    assert(ElishCaptureApssLocked(&transport,&ledger,token,ELISH_DDR_USB,&ok)==STATUS_INVALID_DEVICE_STATE);
    assert(ElishCaptureApssLocked(&transport,&ledger,token,ELISH_DDR_GPU,&ok)==STATUS_SUCCESS);
    assert(ok.cookie==&transport && ok.token==token && ok.slot==s && ok.drv_id==2);
    assert(ElishCaptureApssLocked(&transport,&ledger,token,ELISH_DDR_GPU,&other)==STATUS_SUCCESS);
    assert(ElishCaptureApssLocked(&transport,&ledger,token,ELISH_DDR_GPU,&third)==STATUS_DEVICE_BUSY);
    assert(!third.cookie && !third.token);
    assert(ElishReleaseApssNotice(&transport,&other)==STATUS_SUCCESS);
    assert(ElishReleaseApssNotice(&transport,&other)==STATUS_INVALID_DEVICE_STATE);
    assert(ElishCompleteApssDdr(&transport,&ledger,&ok)==STATUS_DEVICE_BUSY);
    LeaveOwner(&transport);
    unsigned before = reads+writes, sent = triggers, cleared = clears;
    assert(ElishCompleteApssDdr(&transport,&ledger,&other)==STATUS_INVALID_DEVICE_STATE);
    assert(reads+writes==before);
    for (unsigned i=0;i<6;++i) {
        ElishApssCompletion n = ok;
        if (i==0) n.cookie=&ledger;
        if (i==1) n.token=1;
        if (i==2) n.slot^=1;
        if (i==3) n.drv_id=9;
        if (i==4) n.client=ELISH_DDR_USB;
        if (i==5) testIrql=DISPATCH_LEVEL;
        assert(ElishCompleteApssDdr(&transport,&ledger,&n)!=STATUS_SUCCESS);
        assert(!ownerLockHeld && reads+writes==before && !ledger.gpu_confirmed && ledger.armed);
        testIrql=PASSIVE_LEVEL;
    }
    assert(ElishCompleteApssDdr(&transport,&ledger,&ok)==STATUS_DEVICE_BUSY);
    registers[1] |= 1u<<s;
    const unsigned addr[3]={0x50000,0x50004,0x5007c};
    unsigned first=(s*672+0x3c)/4;
    for(unsigned j=0;j<3;++j) {
        assert(registers[first+j*5-3]==0x10108);
        assert(registers[first+j*5-2]==addr[j]);
    }
    for(unsigned mask=1;mask<8;++mask) {
        for(unsigned j=0;j<3;++j)
            registers[first+j*5]=(mask&(1u<<j)) ? (j==0?0:j==1?0x100:0x10000) : 0x10100;
        assert(ElishCompleteApssDdr(&transport,&ledger,&ok)==STATUS_DEVICE_BUSY);
        assert(ledger.transaction.incomplete_mask==mask);
        assert(!ledger.gpu_confirmed && ledger.armed && clears==cleared && triggers==sent);
        registers[first+10]=MAXULONG;
        assert(ElishCompleteApssDdr(&transport,&ledger,&ok)==STATUS_IO_DEVICE_ERROR);
        assert(!ledger.transaction.incomplete_mask && ledger.armed && clears==cleared);
    }
    registers[first+10]=0x80;
    assert(ElishCompleteApssDdr(&transport,&ledger,&ok)==STATUS_IO_DEVICE_ERROR);
    assert(!ledger.transaction.incomplete_mask && ledger.armed && clears==cleared);
    for(unsigned j=0;j<3;++j) registers[first+j*5]=0x10100;
    for(unsigned j=0;j<3;++j) {
        for(unsigned bit=0; bit<32; ++bit) {
            uint32_t extra=UINT32_C(1)<<bit;
            if(extra & 0x10100u) continue;
            registers[first+j*5]=0x10100u | extra;
            assert(ElishCompleteApssDdr(&transport,&ledger,&ok)==STATUS_IO_DEVICE_ERROR);
            assert(!ledger.transaction.incomplete_mask && ledger.transaction.token==token);
            assert(!ledger.gpu_confirmed && ledger.armed && clears==cleared && triggers==sent);
            assert(registers[1] & (1u<<s));
        }
        registers[first+j*5]=0x10100;
    }
    /* Fail one read at each successive cleanup boundary on the same vote. */
    const unsigned returned = unpins;
    cleanupWrites = 0;
    for (unsigned step=1; step<=5; ++step) {
        failAfter = step;
        failedRead = 0;
        assert(ElishCompleteApssDdr(&transport,&ledger,&ok)==STATUS_DEVICE_BUSY);
        assert(failedRead && cleanupWrites==step && unpins==returned);
        assert(ledger.armed && !ledger.gpu_confirmed && ledger.transaction.token==token);
        assert(ledger.transaction.state==ELISH_RPMH_VERIFY_TRIGGER_OFF+step-1);
        assert(triggers==sent && clears==cleared+(step==5));
        const unsigned frozen=reads+writes;
        assert(!EnterOwner(&transport));
        assert(ElishCaptureApssLocked(&transport,&ledger,token,ELISH_DDR_GPU,&third)==STATUS_INVALID_DEVICE_STATE);
        LeaveOwner(&transport);
        assert(ElishCompleteApssDdr(&transport,&ledger,&other)==STATUS_INVALID_DEVICE_STATE);
        assert(reads+writes==frozen && !third.cookie);
    }
    assert(ElishCompleteApssDdr(&transport,&ledger,&ok)==STATUS_SUCCESS);
    assert(cleanupWrites==5 && unpins==returned+1);
    failAfter=0;
    assert(ledger.gpu_confirmed==token && !ledger.armed && !ownerLockHeld);
    assert(ElishCompleteApssDdr(&transport,&ledger,&ok)==STATUS_INVALID_DEVICE_STATE);
    assert(clears==cleared+1 && triggers==sent && registers[1]==(1u<<(s^1)));
    assert(!EnterOwner(&transport));
    assert(elish_ddr_gpu_locked(&ledger,&ledger,UINT64_MAX,1171875000)==ELISH_RPMH_INVALID);
    assert(elish_ddr_gpu_locked(&ledger,&ledger,UINT64_MAX,1)==ELISH_RPMH_INVALID);
    assert(!ledger.armed && ledger.last_token==token && triggers==sent);
    assert(!elish_ddr_gpu_locked(&ledger,&ledger,UINT64_MAX-1,1171875000));
    assert(elish_ddr_gpu_locked(&ledger,&ledger,UINT64_MAX,0)==ELISH_DDR_PENDING);
    registers[1] |= 1u<<s;
    assert(!elish_ddr_owner_poll_locked(&ledger,1));
    assert(!elish_ddr_release_gpu_locked(&ledger,&ledger));
    assert(ElishRetireApssWdk(&transport)==STATUS_DEVICE_BUSY);
    assert(ElishReleaseApssNotice(&transport,&ok)==STATUS_SUCCESS);
    LeaveOwner(&transport);
}
static void CheckSlot(unsigned s)
{
    unsigned slot, off = 672 * s, peer = 1u << (s ^ 1), ours = 1u << s;
    uint32_t result = 0;
    memset(&transport, 0, sizeof(transport));
    memset((PVOID)registers, 0, sizeof(registers));
    ElishApssReservation r = {&transport, s, Pin, Unpin};
    assert(ElishInitApssWdk(&transport, &r, &test_io) == STATUS_SUCCESS);
    assert(ElishInitApssWdk(&transport, &r, &test_io) == STATUS_INVALID_DEVICE_STATE);
    assert(test_io.claim(test_io.context, 0, &slot));
    assert(test_io.read(test_io.context, 4, &result));
    for (fail=1; fail<=17; ++fail) {
        if (fail == 8) continue; /* blocking pin exercised separately */
        unsigned before = unpins, accesses = reads + writes;
        assert(test_io.claim(test_io.context, 11, &slot));
        assert(unpins == before + (fail != 5) && accesses == reads + writes);
    }
    fail = 0;
    thrd_t worker;
    unsigned granted = 9;
    int worker_status = -1;
    fail = 8;
    InterlockedExchange(&pin_entered, 0);
    InterlockedExchange(&pin_continue, 0);
    assert(thrd_create(&worker, ClaimWorker, &granted) == thrd_success);
    while (!InterlockedCompareExchange(&pin_entered, 0, 0)) thrd_yield();
    assert(test_io.claim(test_io.context, 22, &slot));
    assert(ElishRetireApssWdk(&transport) == STATUS_DEVICE_BUSY);
    InterlockedExchange(&pin_continue, 1);
    assert(thrd_join(worker, &worker_status) == thrd_success && !worker_status && granted == s);
    test_io.finish(test_io.context, 21, s);
    fail = 0;
    assert(!test_io.claim(test_io.context, 11, &slot) && slot == s);
    assert(test_io.claim(test_io.context, 12, &slot));
    test_io.finish(test_io.context, 12, s);
    test_io.finish(test_io.context, 11, s ^ 1);
    assert(ElishRetireApssWdk(&transport) == STATUS_DEVICE_BUSY);
    unsigned accesses = reads + writes;
    assert(test_io.write(test_io.context, 8, peer | ours));
    assert(test_io.read(test_io.context, (s ^ 1) * 672 + 0x14, &result));
    assert(test_io.write(test_io.context, off + 0x34, 0x50004));
    assert(test_io.write(test_io.context, off + 0x30, 0x10109));
    assert(test_io.write(test_io.context, off + 0x10, 8));
    assert(test_io.write(test_io.context, off + 0x14, 1));
    assert(test_io.write(test_io.context, off + 0x38, 0xffffffff));
    assert(test_io.write(test_io.context, off + 0x3c, 0));
    assert(test_io.read(test_io.context, off + 0x50 + 20 * 2, &result));
    assert(test_io.read(test_io.context, MAXULONG - 3, &result));
    assert(test_io.read(test_io.context, off + 0x11, &result));
    assert(reads + writes == accesses);
    test_io.finish(test_io.context, 11, s);
    ElishRpmhTx tx = {0};
    const uint32_t values[3] = {0x60000004, 0x60000001, 0x40000000};
    registers[1] = MAXULONG;
    assert(elish_rpmh_ddr_start(&tx, &test_io, 12, values) == ELISH_RPMH_IO && !tx.token);
    registers[1] = peer;
    unsigned before = triggers;
    assert(elish_rpmh_ddr_start(&tx, &test_io, 13, values) == ELISH_RPMH_OK && tx.token == 13);
    assert(ElishRetireApssWdk(&transport) == STATUS_DEVICE_BUSY);
    assert(elish_rpmh_ddr_poll(&tx, 2) == ELISH_RPMH_TIMEOUT && tx.token == 13);
    registers[1] |= ours;
    assert(elish_rpmh_ddr_poll(&tx, 1) == ELISH_RPMH_IO && tx.token == 13);
    for (unsigned j=0; j<3; ++j) registers[(off + 0x3c + j*20)/4] = 0x10100;
    assert(elish_rpmh_ddr_poll(&tx, 1) == ELISH_RPMH_OK && !tx.token);
    assert(triggers == before+1 && registers[1] == peer);
    for (unsigned step = 1; step <= 5; ++step) {
        unsigned sent = triggers, cleared = clears, returned = unpins;
        assert(!elish_rpmh_ddr_start(&tx, &test_io, 20 + step, values));
        registers[1] |= ours;
        cleanupWrites = failedRead = 0;
        failAfter = step;
        assert(elish_rpmh_ddr_poll(&tx, 1) == ELISH_RPMH_IO && failedRead == 1);
        assert(tx.token == 20 + step && unpins == returned && cleanupWrites == step);
        assert(ElishRetireApssWdk(&transport) == STATUS_DEVICE_BUSY);
        assert(elish_rpmh_ddr_start(&tx, &test_io, 99, values) == ELISH_RPMH_BUSY);
        assert(elish_rpmh_ddr_poll(&tx, 1) == ELISH_RPMH_OK && !tx.token);
        assert(cleanupWrites == 5 && unpins == returned + 1 && registers[1] == peer);
        assert(triggers == sent + 1 && clears == cleared + 1);
        failAfter = 0;
    }
    injectFirst=(off+0x3c)/4;
    for(unsigned mask=1;mask<=7;++mask) {
        unsigned sent=triggers, cleared=clears;
        assert(!elish_rpmh_ddr_start(&tx,&test_io,40+mask,values));
        registers[1]|=ours;
        for(unsigned j=0;j<3;++j)
            registers[injectFirst+j*5]=(mask&(1u<<j)) ? 0x100 : 0x10100;
        pollDelays=0;
        injectAt=3;
        assert(elish_rpmh_ddr_poll(&tx,3)==ELISH_RPMH_IO && tx.incomplete_mask==mask);
        assert(pollDelays==2 && tx.token==40+mask && clears==cleared);
        for(unsigned mode=1;mode<=3;++mode) {
            pollDelays=0;
            injectAt=1;
            injectMode=mode;
            registers[1]=ours|peer;
            registers[injectFirst]=0;
            registers[injectFirst+5]=0x10100;
            assert(elish_rpmh_ddr_poll(&tx,2)==(mode==2 ? ELISH_RPMH_TIMEOUT : ELISH_RPMH_IO));
            assert(tx.incomplete_mask==(mode==3 ? 2u : 0u) && clears==cleared && tx.token==40+mask);
            assert(registers[1] & peer);
        }
        registers[1]=ours|peer;
        for(unsigned j=0;j<3;++j)
            registers[injectFirst+j*5]=(mask&(1u<<j)) ? 0x10000 : 0x10100;
        injectMode=pollDelays=0;
        injectAt=2;
        assert(elish_rpmh_ddr_poll(&tx,3)==ELISH_RPMH_OK && !tx.token && !tx.incomplete_mask);
        assert(pollDelays==2 && triggers==sent+1 && clears==cleared+1 && registers[1]==peer);
        injectAt=0;
    }
    CheckNotice(s);
    assert(ElishRetireApssWdk(&transport) == STATUS_SUCCESS);
    assert(ElishRetireApssWdk(&transport) == STATUS_SUCCESS);
    assert(test_io.claim(test_io.context, 14, &slot));
}
#include "native_power_test.h"
int main(void)
{
    CheckSlot(0);
    CheckSlot(1);
    puts("PASS last DDR key reserved for GPU release on both slots including unchanged demand");
    puts("PASS captured grant lifetime, two retained notices, full queue, release and blocked retirement on both slots");
    assert(pins == unpins + 2 && barriers && !lock_depth);
    NativeTest(0);
    NativeTest(1);
    puts("PASS native APSS PnP, shared SN11/CN0 and DDR, late ACK, peer floor and STOP on both slots");
    puts("PASS deferred completion on both slots, 64-bit token, wrong cookie/slot/DRV/client/IRQL, busy, partial, duplicate");
    puts("PASS DDR messages and addresses, 7 partial masks per slot, read failure after partial, unknown status, late full ACK");
    puts("PASS bounded polling: 14 partial ACK masks, exhausted budget, bad read, lost IRQ, no mixing samples, last-sample success");
    puts("PASS 180 full ACKs with extra status bits rejected across MC0 SH0 ACV and both slots, clean retry without resend");
    puts("PASS same APSS notice resumes five successive verification failures per slot, no recapture, duplicate store or early receipt");
    puts("PASS 10 post-ACK read failures on both slots, no duplicate trigger, cleanup write or IRQ clear");
    puts("PASS both ACTIVE slots, concurrent pin/retire, 32 bad grants incl display, wrong DRV, offset, stale token, no foreign accesses");
    return 0;
}
