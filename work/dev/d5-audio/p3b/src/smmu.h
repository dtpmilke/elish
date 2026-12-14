/*
 * smmu.h — правило APPS SMMU (0x15000000) для потока ADSP-аудио SID 0x1801 (DT: msm-audio-ion iommus).
 * Как для PCIe0 в elishpcie (SmmuBypassPcie, гипервизор запись из EL1 принимает):
 *   SMR[последний свободный] = valid | mask 0 | 0x1801 -> S2CR = CB, CB: SCTLR.M=0 (без S1-трансляции), CBAR как у банков UEFI.
 * Без правила: sCR0.USFCFG=1 -> первый DMA ADSP по нашему буферу = fault (у PCIe это был сброс SoC).
 * Возврат: индекс SMR (>= 0) или код ошибки 0xEEEE02xx.
 */
#define SMMU_PHYS      0x15000000ull
#define SMMU_SIZE      0x100000
#define AUD_SMMU_SID   0x1801

static ULONG SmmuAdspRule(PELISHAUD_CTX c)
{
    PHYSICAL_ADDRESS pa;
    PUCHAR s;
    ULONG id0, id1, n, ncb, pg, cbBase, i, freeSmr = 0xFFFFFFFF, cb = 0xFFFFFFFF, ref = 0, r = 0xEEEE0200;
    pa.QuadPart = SMMU_PHYS;
    s = (PUCHAR)MmMapIoSpaceEx(pa, SMMU_SIZE, PAGE_READWRITE | PAGE_NOCACHE);
    if (!s) return 0xEEEE0201;
#define SRD(o)    READ_REGISTER_ULONG((PULONG)(s + (o)))
#define SWR(o, v) WRITE_REGISTER_ULONG((PULONG)(s + (o)), (v))
    id0 = SRD(0x20); id1 = SRD(0x24);
    n = id0 & 0xFF; ncb = id1 & 0xFF;
    pg = (id1 & (1u << 31)) ? 0x10000 : 0x1000;
    cbBase = (1u << (((id1 >> 28) & 7) + 1)) * pg;
    RegDw(c, L"SmmuScr0", SRD(0));
    for (i = 0; i < n; i++) {
        ULONG smr = SRD(0x800 + 4 * i);
        if ((smr >> 31) && (smr & 0x7FFF) == AUD_SMMU_SID && ((smr >> 16) & 0x7FFF) == 0) { r = i; goto out; }
        if (!(smr >> 31)) freeSmr = i;   /* последний (старший) свободный SMR: qcsmmu берёт первый свободный снизу */
    }
    /* свободный контекст-банк с конца, не CB73 (PCIe): CBAR = 0 и ни один S2CR на него не указывает */
    for (i = ncb - 1; i > 5 && cb == 0xFFFFFFFF; i--) {
        ULONG k, used = 0;
        if (SRD(pg + 4 * i) != 0 || cbBase + (i + 1) * pg > SMMU_SIZE) continue;
        for (k = 0; k < n; k++)
            if ((SRD(0x800 + 4 * k) >> 31) && ((SRD(0xC00 + 4 * k) >> 16) & 3) == 0 && (SRD(0xC00 + 4 * k) & 0xFF) == i) used = 1;
        if (!used) cb = i;
    }
    if (freeSmr == 0xFFFFFFFF || cb == 0xFFFFFFFF) { r = 0xEEEE0202; goto out; }
    for (i = 0; i < 6; i++) if (SRD(pg + 4 * i)) { ref = SRD(pg + 4 * i); break; }
    if (!ref) ref = 0x0001F000;
    SWR(cbBase + cb * pg + 0x0, 0);               /* SCTLR: M=0 — S1 bypass */
    SWR(cbBase + cb * pg + 0x58, 0xFFFFFFFF);     /* FSR: сбросить */
    SWR(pg + 0x800 + 4 * cb, 1);                  /* CBA2R: VA64 */
    SWR(pg + 4 * cb, ref);                        /* CBAR как у банков UEFI */
    SWR(0xC00 + 4 * freeSmr, cb);                 /* S2CR: translate -> CB */
    SWR(0x800 + 4 * freeSmr, 0x80000000u | AUD_SMMU_SID);
    SWR(0x70, 0); (VOID)SRD(0x74);                /* sTLBGSYNC */
    r = freeSmr;
    RegDw(c, L"SmmuCb", cb);
    RegDw(c, L"SmmuS2cr", SRD(0xC00 + 4 * freeSmr));
out:
    if (r < 0x1000) RegDw(c, L"SmmuSmr", SRD(0x800 + 4 * r));
    RegDw(c, L"SmmuGfsr", SRD(0x48));
    MmUnmapIoSpace(s, SMMU_SIZE);
#undef SRD
#undef SWR
    return r;
}

/* fault-регистры после проигрывания: GFSR и FSR нашего банка */
static VOID SmmuReport(PELISHAUD_CTX c)
{
    PHYSICAL_ADDRESS pa;
    PUCHAR s;
    ULONG id1, pg, cbBase, cb;
    pa.QuadPart = SMMU_PHYS;
    s = (PUCHAR)MmMapIoSpaceEx(pa, SMMU_SIZE, PAGE_READWRITE | PAGE_NOCACHE);
    if (!s) return;
    id1 = READ_REGISTER_ULONG((PULONG)(s + 0x24));
    pg = (id1 & (1u << 31)) ? 0x10000 : 0x1000;
    cbBase = (1u << (((id1 >> 28) & 7) + 1)) * pg;
    cb = RegGet(c, L"SmmuCb", 0xFFFFFFFF);
    RegDw(c, L"SmmuGfsrAfter", READ_REGISTER_ULONG((PULONG)(s + 0x48)));
    RegDw(c, L"SmmuGfsynr0", READ_REGISTER_ULONG((PULONG)(s + 0x50)));
    RegDw(c, L"SmmuGfsynr1", READ_REGISTER_ULONG((PULONG)(s + 0x54)));
    if (cb < 0x100 && cbBase + (cb + 1) * pg <= SMMU_SIZE)
        RegDw(c, L"SmmuCbFsr", READ_REGISTER_ULONG((PULONG)(s + cbBase + cb * pg + 0x58)));
    MmUnmapIoSpace(s, SMMU_SIZE);
}
