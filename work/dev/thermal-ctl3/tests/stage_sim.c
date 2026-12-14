
typedef unsigned int ULONG;
typedef int LONG;
typedef void VOID;
#define T_MINFREQ 110000L
#define T_HYST 5000L

static ULONG old_StageRaw(LONG T, LONG T1, LONG T2)
{
    if (T >= T_MINFREQ) return 3;
    if (T >= T2) return 2;
    if (T >= T1) return 1;
    return 0;
}
static VOID old_StageUpdate(ULONG *St, ULONG *Pend, LONG T, LONG T1, LONG T2)
{
    ULONG raw = old_StageRaw(T, T1, T2);
    if (raw > *St) {
        if (raw >= 2) {              /* быстрый нагрев: сразу на нужную ступень */
            *St = raw;
            *Pend = 0;
        } else if (*Pend == 1) {     /* второй проход подряд — подтверждено */
            *St = 1;
            *Pend = 0;
        } else {
            *Pend = 1;               /* первый проход — ждём подтверждения */
        }
        return;
    }
    *Pend = 0;                       /* вверх не идём — цепочка подтверждения сброшена */
    switch (*St) {
    case 1:
        if (T < T1 - T_HYST) *St = 0;
        break;
    case 2:
        if (T < T2 - T_HYST) *St = 1;
        break;
    default:   /* 3: минимальная частота */
        if (T < T_MINFREQ - T_HYST) *St = 2;
        break;
    }
}
static ULONG new_StageRaw(LONG T, LONG T1, LONG T2)
{
    if (T >= T_MINFREQ) return 3;
    if (T >= T2) return 2;
    if (T >= T1) return 1;
    return 0;
}
static ULONG new_StageUpdate(ULONG *St, ULONG *Pend, LONG T, LONG T1, LONG T2)
{
    ULONG raw = new_StageRaw(T, T1, T2);
    if (raw > *St) {
        if (raw >= 2) {              /* быстрый нагрев: сразу на нужную ступень */
            *St = raw;
            *Pend = 0;
        } else if (*Pend == 1) {     /* второй проход подряд — подтверждено */
            *St = 1;
            *Pend = 0;
        } else {
            *Pend = 1;               /* первый проход — ждём подтверждения */
        }
        return raw;
    }
    *Pend = 0;                       /* вверх не идём — цепочка подтверждения сброшена */
    switch (*St) {
    case 0:
        /* thermal-ctl3: ступени нет — снижать нечего. Без этого case 0 попадал
           в default (ветку 3→2) и на холодном CPU ставил *St=2: ложный Cap=2
           при 36-48 °C, далее 2→1→0 и повтор — цикл ~6 с. */
        break;
    case 1:
        if (T < T1 - T_HYST) *St = 0;
        break;
    case 2:
        if (T < T2 - T_HYST) *St = 1;
        break;
    case 3:   /* минимальная частота */
        if (T < T_MINFREQ - T_HYST) *St = 2;
        break;
    default:  /* вне 0..3 — состояние не трогаем */
        break;
    }
    return raw;
}

__declspec(dllexport)
unsigned sim_old(unsigned st0, int T, int T1, int T2, unsigned n, unsigned *seq)
{
    ULONG st = st0, pend = 0;
    unsigned i;
    for (i = 0; i < n; i++) {
        old_StageUpdate(&st, &pend, (LONG)T, (LONG)T1, (LONG)T2);
        if (seq) seq[i] = st;
    }
    return st;
}

__declspec(dllexport)
unsigned sim_new(unsigned st0, int T, int T1, int T2, unsigned n, unsigned *seq)
{
    ULONG st = st0, pend = 0;
    unsigned i;
    for (i = 0; i < n; i++) {
        new_StageUpdate(&st, &pend, (LONG)T, (LONG)T1, (LONG)T2);
        if (seq) seq[i] = st;
    }
    return st;
}

__declspec(dllexport)
unsigned step_old(unsigned st0, unsigned pend0, int T, int T1, int T2,
                  unsigned *outSt, unsigned *outPend)
{
    ULONG st = st0, pend = pend0;
    old_StageUpdate(&st, &pend, (LONG)T, (LONG)T1, (LONG)T2);
    *outSt = st; *outPend = pend;
    return 0;
}

__declspec(dllexport)
unsigned step_new(unsigned st0, unsigned pend0, int T, int T1, int T2,
                  unsigned *outSt, unsigned *outPend)
{
    ULONG st = st0, pend = pend0;
    ULONG raw = new_StageUpdate(&st, &pend, (LONG)T, (LONG)T1, (LONG)T2);
    *outSt = st; *outPend = pend;
    return raw;
}

__declspec(dllexport)
unsigned raw_old(int T, int T1, int T2) { return old_StageRaw((LONG)T, (LONG)T1, (LONG)T2); }
__declspec(dllexport)
unsigned raw_new(int T, int T1, int T2) { return new_StageRaw((LONG)T, (LONG)T1, (LONG)T2); }
