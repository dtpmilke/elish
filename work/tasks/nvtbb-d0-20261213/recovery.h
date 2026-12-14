#ifndef NVT_RECOVERY_H
#define NVT_RECOVERY_H
/* Single polling thread. Keep only contacts actually delivered to HID. */
typedef struct {
    TOUCH_REPORT held, retry;
    unsigned failures, pending, resets;
    long long due;
} NvtRecovery;

static void NvtCommit(NvtRecovery *s, const TOUCH_REPORT *r, int accepted)
{
    unsigned i;
    if (!accepted) {
        /* Never let a new press overtake an undelivered lift. */
        TOUCH_REPORT retry = s->held;
        retry.ReportId = REPORT_ID_TOUCH;
        int lift = 0;
        for (i = 0; i < r->Count; ++i) {
            if (r->C[i].Tip) continue;
            for (unsigned j = 0; j < retry.Count; ++j) {
                if (retry.C[j].Id == r->C[i].Id) {
                    retry.C[j].Tip = 0;
                    lift = 1;
                }
            }
        }
        if (lift) s->retry = retry;
        return;
    }
    s->held.Count = 0;
    s->held.ReportId = REPORT_ID_TOUCH;
    for (i = 0; i < r->Count; ++i)
        if (r->C[i].Tip)
            s->held.C[s->held.Count++] = r->C[i];
    s->retry.Count = 0;
}

static void NvtLiftAll(NvtRecovery *s)
{
    TOUCH_REPORT release = {0};
    release.ReportId = REPORT_ID_TOUCH;
    release.Count = s->held.Count;
    for (unsigned i = 0; i < release.Count; ++i) {
        release.C[i] = s->held.C[i];
        release.C[i].Tip = 0;
    }
    s->retry = release;
}

static unsigned NvtMakeReport(const NvtRecovery *s, TOUCH_REPORT *r,
                              const unsigned char *now, const unsigned short *x,
                              const unsigned short *y)
{
    TOUCH_REPORT next = {0};
    next.ReportId = REPORT_ID_TOUCH;
    for (unsigned i = 0; i < MAX_FINGERS; ++i) {
        if (now[i]) {
            HID_CONTACT c = {1, (unsigned char)i, x[i], y[i]};
            next.C[next.Count++] = c;
        } else {
            for (unsigned j = 0; j < s->held.Count; ++j) {
                if (s->held.C[j].Id != i) continue;
                next.C[next.Count] = s->held.C[j];
                next.C[next.Count++].Tip = 0;
                break;
            }
        }
    }
    *r = next;
    return r->Count;
}

static unsigned NvtWatch(unsigned run, const unsigned char *p)
{
    for (unsigned i = 0; i < 6; ++i)
        if (p[i] != 0xfd && p[i] != 0xfe) return 0;
    return run + 1;
}

static void NvtBeginReset(NvtRecovery *s)
{
    NvtLiftAll(s);
    ++s->resets;
    s->pending = 1;
    s->due = 0;
}

static int NvtCanReload(const NvtRecovery *s, long long now, int off)
{
    return s->pending && !off && now >= s->due;
}

static int NvtReloadDone(NvtRecovery *s, long long now, int loaded, int interrupted,
                         const unsigned char *info)
{
    if (!interrupted && loaded && (info[0] ^ info[1]) == 255 &&
        info[4] == 6 && info[5] == 64 && info[6] == 10 && info[7] == 0) {
        s->pending = s->failures = 0;
        s->due = 0;
        return 1;
    }
    s->pending = 1;
    if (!interrupted) {
        if (s->failures < 6) ++s->failures;
        s->due = now + (s->failures == 6 ? 30000 : 1000 << (s->failures - 1));
    }
    return 0;
}
#endif
