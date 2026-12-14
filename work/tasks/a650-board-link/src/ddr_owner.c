#include "ddr_owner.h"

#define MAX_DEMAND UINT64_C(1000000000000)
#define MAX_FIELD 0x3fffu
#define APPS_ACV 8u

typedef struct { uint64_t average, peak; } Demand;
static void add(Demand *dst, ElishDdrClient v)
{
    dst->average += v.average;
    if (v.peak > dst->peak) dst->peak = v.peak;
}

static uint64_t div_hold(uint64_t x, uint64_t d)
{
    return x && x < d ? 1 : x / d;
}

static uint32_t cmd(uint64_t x, uint64_t y)
{
    if (x > MAX_FIELD) x = MAX_FIELD;
    if (y > MAX_FIELD) y = MAX_FIELD;
    return 0x40000000u | ((x || y) ? 0x20000000u : 0) | (uint32_t)(x << 14) | (uint32_t)y;
}

static int collect(const ElishDdrClient *v, size_t n, const ElishDdrClient *change,
                   uint32_t other, uint32_t out[3])
{
    Demand ebi = {0}, llcc = {0};
    unsigned seen = 0;
    if (!v || n != ELISH_DDR_MAX || !out || other > MAX_FIELD || (other & APPS_ACV))
        return ELISH_RPMH_INVALID;
    for (size_t i = 0; i < n; ++i) {
        ElishDdrClient row = change && change->id == v[i].id ? *change : v[i];
        if (!row.id || row.id > ELISH_DDR_MAX || row.average > MAX_DEMAND || row.peak > MAX_DEMAND)
            return ELISH_RPMH_INVALID;
        unsigned bit = 1u << (row.id - 1);
        if (seen & bit) return ELISH_RPMH_INVALID;
        seen |= bit;
        if (row.id != ELISH_DDR_OTHER_LLCC) add(&ebi, row);
        if (row.id != ELISH_DDR_OTHER_EBI) add(&llcc, row);
    }
    out[0] = cmd(div_hold(ebi.average, 2700000), div_hold(ebi.peak * 4, 2700000));
    out[1] = cmd(div_hold(llcc.average, 4000000), div_hold(llcc.peak * 4, 4000000));
    out[2] = cmd(0, other | ((ebi.average || ebi.peak) ? APPS_ACV : 0));
    return 0;
}

int elish_ddr_owner_values(const ElishDdrClient *v, size_t n, uint32_t other, uint32_t out[3])
{
    return collect(v, n, NULL, other, out);
}

int elish_ddr_owner_init(ElishDdrOwner *s, const ElishRpmhIo *io, const ElishDdrLock *lock,
                         const ElishDdrClient *v, size_t n, const uint32_t applied[3])
{
    uint32_t values[3];
    if (!s || !io || !io->claim || !io->read || !io->write || !io->finish || !io->order ||
        !io->delay_us || !lock || !lock->enter || !lock->leave || !applied)
        return ELISH_RPMH_INVALID;
    if (s->enabled || s->armed || s->transaction.token || s->service.submit ||
        s->gpu_owner || s->config_owner) return ELISH_RPMH_BUSY;
    uint32_t other = (applied[2] & MAX_FIELD) & ~APPS_ACV;
    if (collect(v, n, NULL, other, values)) return ELISH_RPMH_INVALID;
    for (size_t i = 0; i < 3; ++i)
        if (values[i] != applied[i]) return ELISH_RPMH_INVALID;
    for (size_t i = 0; i < n; ++i) s->clients[i] = v[i];
    s->count = n;
    s->acv_other = other;
    s->io = *io;
    s->lock = *lock;
    s->enabled = 1;
    return 0;
}

int elish_ddr_service_init(ElishDdrOwner *s, const ElishDdrService *service, const ElishDdrLock *lock)
{
    uint64_t key = UINT64_MAX, peak = UINT64_MAX;
    if (!s || !service || !service->context || !service->submit || !service->read_ack ||
        !lock || !lock->enter || !lock->leave || lock->context != service->lock.context ||
        lock->enter != service->lock.enter || lock->leave != service->lock.leave)
        return ELISH_RPMH_INVALID;
    if (s->enabled || s->armed || s->transaction.token || s->gpu_owner || s->config_owner || s->count ||
        service->read_ack(service->context, 1, &key, &peak) || key || peak)
        return ELISH_RPMH_BUSY;
    s->service = *service;
    s->lock = *lock;
    s->clients[0].id = ELISH_DDR_GPU;
    s->count = 1;
    s->enabled = 1;
    return 0;
}

static int service_vote(ElishDdrOwner *s, uint64_t key, uint64_t peak)
{
    if (!s->enabled || s->count != 1 || key <= s->last_token || peak > MAX_DEMAND ||
        (peak && key == UINT64_MAX)) return ELISH_RPMH_INVALID;
    if (s->armed || s->transaction.token) return ELISH_RPMH_BUSY;
    int result = s->service.submit(s->service.context, key, peak);
    if (result == ELISH_RPMH_BUSY) return result;
    s->pending = (ElishDdrClient){ELISH_DDR_GPU, 0, peak};
    s->last_token = s->transaction.token = key;
    s->armed = 1;
    return ELISH_DDR_PENDING;
}

static int set_locked(ElishDdrOwner *s, uint64_t key, uint32_t id,
                               uint64_t average, uint64_t peak, uint32_t other_acv)
{
    const ElishDdrClient req = {id, average, peak};
    uint32_t values[3];
    if (!s || !s->enabled || !key || key <= s->last_token || !id || id > ELISH_DDR_MAX ||
        collect(s->clients, s->count, &req, other_acv, values))
        return ELISH_RPMH_INVALID;
    if (s->armed || s->transaction.token) return ELISH_RPMH_BUSY;
    for (size_t i = 0; i < s->count; ++i) {
        if (s->clients[i].id != id) continue;
        if (s->clients[i].average == average && s->clients[i].peak == peak && s->acv_other == other_acv) {
            s->last_token = key;
            if (id == ELISH_DDR_GPU) s->gpu_confirmed = key;
            return 0;
        }
        s->pending = req;
        s->pending_other = other_acv;
        s->changed = i;
        s->armed = 1;
        int result = elish_rpmh_ddr_start(&s->transaction, &s->io, key, values);
        if (result && !s->transaction.token) s->armed = 0;
        else s->last_token = key;
        return result ? result : ELISH_DDR_PENDING;
    }
    return ELISH_RPMH_INVALID;
}

static int gpu_idle(const ElishDdrOwner *s)
{
    if (!s || !s->enabled || s->count != (s->service.submit ? 1u : ELISH_DDR_MAX) || s->armed ||
        s->transaction.token || s->transaction.state != ELISH_RPMH_IDLE) return 0;
    for (size_t i = 0; i < s->count; ++i)
        if (s->clients[i].id == ELISH_DDR_GPU)
            return !s->clients[i].average && !s->clients[i].peak;
    return 0;
}

int elish_ddr_claim_gpu_locked(ElishDdrOwner *s, const void *owner)
{
    if (!owner || !gpu_idle(s) || s->gpu_owner || s->config_owner || s->last_token >= UINT64_MAX-1)
        return ELISH_RPMH_BUSY;
    s->gpu_owner = owner;
    return 0;
}

int elish_ddr_release_gpu_locked(ElishDdrOwner *s, const void *owner)
{
    if (!owner || !gpu_idle(s) || s->gpu_owner != owner || s->config_owner) return ELISH_RPMH_BUSY;
    s->gpu_owner = NULL;
    return 0;
}

int elish_ddr_gpu_locked(ElishDdrOwner *s, const void *owner, uint64_t key, uint64_t peak)
{
    if (!s || !owner || s->gpu_owner != owner) return ELISH_RPMH_BUSY;
    if (peak && s->gpu_admit && !s->gpu_admit(s->admission)) return ELISH_RPMH_BUSY;
    /* A nonzero vote must always leave a larger key for the final release. */
    if (peak && key == UINT64_MAX) return ELISH_RPMH_INVALID;
    if (s->service.submit) return service_vote(s, key, peak);
    return set_locked(s, key, ELISH_DDR_GPU, 0, peak, s->acv_other);
}

int elish_ddr_owner_set_locked(ElishDdrOwner *s, uint64_t key, uint32_t id,
                               uint64_t average, uint64_t peak, uint32_t other_acv)
{
    if (id == ELISH_DDR_GPU || (s && s->service.submit)) return ELISH_RPMH_INVALID;
    /* Preserve a final token for releasing a live GPU vote. */
    if (s && s->gpu_owner && key == UINT64_MAX) return ELISH_RPMH_BUSY;
    return set_locked(s, key, id, average, peak, other_acv);
}

int elish_ddr_owner_poll_locked(ElishDdrOwner *s, unsigned polls)
{
    if (!s || !s->enabled || !s->armed) return ELISH_RPMH_INVALID;
    if (s->service.submit) {
        uint64_t key = 0, peak = UINT64_MAX;
        if (!polls || polls > 1000 || s->service.read_ack(s->service.context, polls, &key, &peak) ||
            !key || key != s->transaction.token || key != s->last_token || peak != s->pending.peak)
            return ELISH_RPMH_TIMEOUT;
        s->clients[0] = s->pending;
        s->gpu_confirmed = key;
        s->transaction.token = 0;
        s->armed = 0;
        return 0;
    }
    int result = elish_rpmh_ddr_poll(&s->transaction, polls);
    if (result) return result;
    s->clients[s->changed] = s->pending;
    s->acv_other = s->pending_other;
    if (s->pending.id == ELISH_DDR_GPU) s->gpu_confirmed = s->last_token;
    s->armed = 0;
    return 0;
}

int elish_ddr_confirm_locked(const ElishDdrOwner *s, const void *owner, uint64_t key, uint64_t peak)
{
    if (!s || !owner || !key || !peak || !s->enabled || s->gpu_owner != owner ||
        s->gpu_confirmed != key || s->count != (s->service.submit ? 1u : ELISH_DDR_MAX) ||
        (s->armed && s->pending.id == ELISH_DDR_GPU)) return ELISH_RPMH_INVALID;
    size_t i = 0;
    while (i < s->count && s->clients[i].id != ELISH_DDR_GPU) ++i;
    if (i == s->count || s->clients[i].average || s->clients[i].peak != peak)
        return ELISH_RPMH_INVALID;
    if (s->service.submit) {
        uint64_t got = 0, value = 0;
        if (s->armed || s->transaction.token || !s->service.read_ack ||
            s->service.read_ack(s->service.context, 1, &got, &value) ||
            got != key || value != peak) return ELISH_RPMH_TIMEOUT;
    }
    return 0;
}

static int bridge_submit(void *context, uint64_t key, uint64_t peak)
{
    ElishDdrBridge *b = context;
    ElishDdrOwner *s = b->ledger;
    if (!s || s->gpu_owner != b || s->armed || s->transaction.token ||
        key <= b->client_key || s->last_token == UINT64_MAX ||
        (peak && s->last_token == UINT64_MAX - 1)) return ELISH_RPMH_BUSY;
    uint64_t next = s->last_token + 1;
    int result = elish_ddr_gpu_locked(s, b, next, peak);
    /* A transport error can still leave a live transaction. Never reissue it. */
    if (result && (!s->armed || s->transaction.token != next)) return ELISH_RPMH_BUSY;
    b->client_key = key;
    b->ledger_key = next;
    b->peak = peak;
    return 0;
}

static int bridge_ack(void *context, unsigned polls, uint64_t *key, uint64_t *peak)
{
    ElishDdrBridge *b = context;
    ElishDdrOwner *s = b->ledger;
    if (!s || s->gpu_owner != b || !key || !peak) return ELISH_RPMH_INVALID;
    if (b->client_key && s->gpu_confirmed != b->ledger_key &&
        (!s->armed || s->pending.id != ELISH_DDR_GPU || s->transaction.token != b->ledger_key ||
         elish_ddr_owner_poll_locked(s, polls) || s->gpu_confirmed != b->ledger_key))
        return ELISH_RPMH_TIMEOUT;
    if (b->peak && elish_ddr_confirm_locked(s, b, b->ledger_key, b->peak))
        return ELISH_RPMH_INVALID;
    /* Never manufacture an idle receipt from cached client state. */
    if (!b->peak && s->service.submit) {
        uint64_t issued=0, demand=UINT64_MAX;
        if (s->armed || !polls || polls>1000 ||
            s->service.read_ack(s->service.context,polls,&issued,&demand) ||
            issued!=s->gpu_confirmed || demand) return ELISH_RPMH_TIMEOUT;
    }
    *key = b->client_key;
    *peak = b->peak;
    return 0;
}

int elish_ddr_open_locked(ElishDdrBridge *b, ElishDdrOwner *s, ElishDdrService *service)
{
    if (!b || !s || !service || b->ledger || service == &s->service ||
        (s->service.submit && (s->service.submit==bridge_submit || !s->service.read_ack ||
         s->service.read_ack==bridge_ack || s->io.claim || !s->service.context)))
        return ELISH_RPMH_INVALID;
    if (elish_ddr_claim_gpu_locked(s, b)) return ELISH_RPMH_BUSY;
    *b = (ElishDdrBridge){s, 0, 0, 0};
    *service = (ElishDdrService){b, bridge_submit, bridge_ack, s->lock};
    return 0;
}

int elish_ddr_close_locked(ElishDdrBridge *b)
{
    if (!b || !b->ledger) return ELISH_RPMH_INVALID;
    if (b->ledger->service.submit) {
        uint64_t issued=0, demand=UINT64_MAX;
        if (b->ledger->gpu_owner!=b || b->ledger->armed || b->peak ||
            bridge_ack(b,1,&issued,&demand) || demand) return ELISH_RPMH_BUSY;
    }
    if (elish_ddr_release_gpu_locked(b->ledger, b)) return ELISH_RPMH_BUSY;
    b->ledger = NULL;
    return 0;
}

