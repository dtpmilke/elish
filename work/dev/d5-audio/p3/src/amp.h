/*
 * amp.h — CS35L41 этап 1 (без DSP: ASPRX → ЦАП) для elishaud. Включается из elishaud.c после ELISHAUD_CTX.
 * Последовательности — cs35l41_regs.h / CS35L41_INIT.md §3 (Xiaomi cs35l41_k81 + mainline).
 * I2C: ресурсы I2cSerialBusV2 устройства ELSH3541 (порядок BRH BLH BRL BLL TRH TLH TLL TRL), регистры 32/32 BE.
 * RESET дёргаем сами через TLMM IN_OUT (CFG пина уже выход от _PS0).
 */

/* физические адреса GPIO_CFG пинов RESET (как в cs35probe / SSDT) */
static const ULONG AmpResetPa[8] = {
    0x0F906000, /* BRH GPIO6  */ 0x0F53E000, /* BLH GPIO62 */ 0x0F545000, /* BRL GPIO69 */ 0x0F531000, /* BLL GPIO49 */
    0x0F532000, /* TRH GPIO50 */ 0x0F94E000, /* TLH GPIO78 */ 0x0F91E000, /* TLL GPIO30 */ 0x0F190000, /* TRL GPIO144 */
};
static const PCWSTR AmpTag[8] = { L"BRH", L"BLH", L"BRL", L"BLL", L"TRH", L"TLH", L"TLL", L"TRL" };

#define AMP_ERR_IO     0xEEEE0100u
#define AMP_ERR_BOOT   0xEEEE0101u
#define AMP_ERR_ID     0xEEEE0102u
#define AMP_ERR_OTPMAP 0xEEEE0103u
#define AMP_ERR_PUP    0xEEEE0104u
#define AMP_ERR_OPEN   0xEEEE0105u

static VOID UsDelay(ULONG us)
{
    LARGE_INTEGER d; d.QuadPart = -10LL * us;
    KeDelayExecutionThread(KernelMode, FALSE, &d);
}

static NTSTATUS AmpXfer(PELISHAUD_CTX c, WDFIOTARGET t, ULONG txLen, ULONG rxLen)
{
    WDF_REQUEST_SEND_OPTIONS opt;
    WDF_MEMORY_DESCRIPTOR md;
    ULONG_PTR bytes = 0;
    NTSTATUS st;
    WDF_REQUEST_SEND_OPTIONS_INIT(&opt, WDF_REQUEST_SEND_OPTION_TIMEOUT);
    WDF_REQUEST_SEND_OPTIONS_SET_TIMEOUT(&opt, WDF_REL_TIMEOUT_IN_MS(500));
    if (!rxLen) {
        WDF_MEMORY_DESCRIPTOR_INIT_BUFFER(&md, c->I2c, txLen);
        st = WdfIoTargetSendWriteSynchronously(t, NULL, &md, NULL, &opt, &bytes);
        if (NT_SUCCESS(st) && bytes != txLen) st = STATUS_IO_DEVICE_ERROR;
        return st;
    } else {
        SPB_TRANSFER_LIST_AND_ENTRIES(2) seq;
        SPB_TRANSFER_LIST_INIT(&seq.List, 2);
        seq.List.Transfers[0] = SPB_TRANSFER_LIST_ENTRY_INIT_SIMPLE(SpbTransferDirectionToDevice, 0, c->I2c, txLen);
        seq.List.Transfers[1] = SPB_TRANSFER_LIST_ENTRY_INIT_SIMPLE(SpbTransferDirectionFromDevice, 0, c->I2c + 8, rxLen);
        WDF_MEMORY_DESCRIPTOR_INIT_BUFFER(&md, &seq, sizeof(seq));
        st = WdfIoTargetSendIoctlSynchronously(t, NULL, IOCTL_SPB_EXECUTE_SEQUENCE, &md, NULL, &opt, &bytes);
        if (NT_SUCCESS(st) && bytes != txLen + rxLen) st = STATUS_IO_DEVICE_ERROR;
        return st;
    }
}
static VOID Be32(PUCHAR p, ULONG v) { p[0] = (UCHAR)(v >> 24); p[1] = (UCHAR)(v >> 16); p[2] = (UCHAR)(v >> 8); p[3] = (UCHAR)v; }

static BOOLEAN AmpRd(PELISHAUD_CTX c, WDFIOTARGET t, ULONG reg, ULONG *v)
{
    PUCHAR b = c->I2c;
    Be32(b, reg);
    if (!NT_SUCCESS(AmpXfer(c, t, 4, 4))) { c->AmpIoErr++; *v = 0xFFFFFFFF; return FALSE; }
    *v = (ULONG)b[8] << 24 | (ULONG)b[9] << 16 | (ULONG)b[10] << 8 | b[11];
    return TRUE;
}
static BOOLEAN AmpWr(PELISHAUD_CTX c, WDFIOTARGET t, ULONG reg, ULONG v)
{
    Be32(c->I2c, reg); Be32(c->I2c + 4, v);
    if (!NT_SUCCESS(AmpXfer(c, t, 8, 0))) { c->AmpIoErr++; return FALSE; }
    return TRUE;
}
static BOOLEAN AmpUpd(PELISHAUD_CTX c, WDFIOTARGET t, ULONG reg, ULONG mask, ULONG val)
{
    ULONG o;
    if (!AmpRd(c, t, reg, &o)) return FALSE;
    return AmpWr(c, t, reg, (o & ~mask) | (val & mask));
}
static BOOLEAN AmpWrSeq(PELISHAUD_CTX c, WDFIOTARGET t, const CS35L41_REG_WRITE *s, ULONG n)
{
    ULONG i;
    for (i = 0; i < n; i++) {
        if (!AmpWr(c, t, s[i].reg, s[i].val)) return FALSE;
        if (s[i].delay_us) UsDelay(s[i].delay_us);
    }
    return TRUE;
}
static BOOLEAN AmpUpdSeq(PELISHAUD_CTX c, WDFIOTARGET t, const CS35L41_REG_UPDATE *s, ULONG n)
{
    ULONG i;
    for (i = 0; i < n; i++)
        if (!AmpUpd(c, t, s[i].reg, s[i].mask, s[i].val)) return FALSE;
    return TRUE;
}
#define WRSEQ(a)  AmpWrSeq(c, t, a, CS35L41_ARRAY_SIZE(a))
#define UPDSEQ(a) AmpUpdSeq(c, t, a, CS35L41_ARRAY_SIZE(a))

static WDFIOTARGET AmpOpen(PELISHAUD_CTX c, ULONG i)
{
    WDFIOTARGET t = NULL;
    WDF_IO_TARGET_OPEN_PARAMS op;
    DECLARE_UNICODE_STRING_SIZE(path, RESOURCE_HUB_PATH_SIZE);
    if (i >= c->NConn) return NULL;
    if (!NT_SUCCESS(RESOURCE_HUB_CREATE_PATH_FROM_ID(&path, c->ConnId[i].LowPart, c->ConnId[i].HighPart))) return NULL;
    if (!NT_SUCCESS(WdfIoTargetCreate(c->Device, WDF_NO_OBJECT_ATTRIBUTES, &t))) return NULL;
    WDF_IO_TARGET_OPEN_PARAMS_INIT_OPEN_BY_NAME(&op, &path, GENERIC_READ | GENERIC_WRITE);
    if (!NT_SUCCESS(WdfIoTargetOpen(t, &op))) { WdfObjectDelete(t); return NULL; }
    return t;
}

/* RESET: IN_OUT бит1 = уровень выхода (CFG пина: GPIO, OE=1 — выставлен _PS0) */
static VOID AmpReset(ULONG pa)
{
    PHYSICAL_ADDRESS p; PULONG va;
    p.QuadPart = pa;
    va = (PULONG)MmMapIoSpaceEx(p, 8, PAGE_READWRITE | PAGE_NOCACHE);
    if (!va) return;
    WRITE_REGISTER_ULONG(&va[1], 0);
    UsDelay(CS35L41_RESET_ASSERT_US);
    WRITE_REGISTER_ULONG(&va[1], 2);
    UsDelay(CS35L41_RESET_RELEASE_WAIT_US);
    MmUnmapIoSpace(va, 8);
}

/* снимок регистров для отчёта */
static const ULONG AmpDumpRegs[] = {
    CS35L41_IRQ1_STATUS1, CS35L41_IRQ1_STATUS2, CS35L41_IRQ1_STATUS3, CS35L41_IRQ1_STATUS4,
    CS35L41_IRQ1_RAW_STATUS1, CS35L41_IRQ1_RAW_STATUS3,
    CS35L41_PWR_CTRL1, CS35L41_PWR_CTRL2, CS35L41_PWR_CTRL3, CS35L41_PLL_CLK_CTRL,
    CS35L41_SP_FORMAT, CS35L41_SP_ENABLES, CS35L41_SP_FRAME_RX_SLOT, CS35L41_SP_RX_WL,
    CS35L41_DAC_PCM1_SRC, CS35L41_AMP_DIG_VOL_CTRL, CS35L41_AMP_GAIN_CTRL,
    CS35L41_BSTCVRT_VCTRL1, CS35L41_BSTCVRT_VCTRL2, CS35L41_BSTCVRT_PEAK_CUR, CS35L41_CLOCK_DETECT_1,
};
static VOID AmpDump(PELISHAUD_CTX c, WDFIOTARGET t, ULONG i, PCWSTR suffix)
{
    ULONG v[RTL_NUMBER_OF(AmpDumpRegs)], k;
    WCHAR nm[24];
    for (k = 0; k < RTL_NUMBER_OF(AmpDumpRegs); k++) AmpRd(c, t, AmpDumpRegs[k], &v[k]);
    RtlStringCchPrintfW(nm, RTL_NUMBER_OF(nm), L"Amp%s_%s", AmpTag[i], suffix);
    RegBin(c, nm, v, sizeof(v));
}
static VOID AmpRes(PELISHAUD_CTX c, ULONG i, PCWSTR what, ULONG v)
{
    WCHAR nm[32];
    RtlStringCchPrintfW(nm, RTL_NUMBER_OF(nm), L"Amp%s_%s", AmpTag[i], what);
    RegDw(c, nm, v);
}

/* полный этап 1 для усилителя i; TDM уже должен идти. Возврат 0 = включён. */
static ULONG AmpUp(PELISHAUD_CTX c, ULONG i, ULONG digVol, ULONG gain)
{
    WDFIOTARGET t = AmpOpen(c, i);
    ULONG v, id, rev, otpid, devotp, k, n;
    const CS35L41_OTP_MAP *m;
    ULONG st = AMP_ERR_IO;

    if (!t) { AmpRes(c, i, L"Result", AMP_ERR_OPEN); return AMP_ERR_OPEN; }
    c->AmpIoErr = 0;

    /* 3.1 сброс и OTP boot */
    AmpReset(AmpResetPa[i]);
    for (k = 0; k < CS35L41_OTP_BOOT_POLL_TRIES; k++) {
        if (AmpRd(c, t, CS35L41_IRQ1_STATUS4, &v) && (v & CS35L41_OTP_BOOT_DONE)) break;
        UsDelay(CS35L41_OTP_BOOT_POLL_US);
    }
    AmpRes(c, i, L"BootPolls", k);
    if (k == CS35L41_OTP_BOOT_POLL_TRIES) { st = AMP_ERR_BOOT; goto out; }
    AmpRd(c, t, CS35L41_IRQ1_STATUS3, &v);
    if (v & CS35L41_OTP_BOOT_ERR) { st = AMP_ERR_BOOT; goto out; }

    /* 3.2 идентификация */
    AmpRd(c, t, CS35L41_DEVID, &id); AmpRd(c, t, CS35L41_REVID, &rev);
    AmpRd(c, t, CS35L41_OTPID, &otpid); AmpRd(c, t, CS35L41_DEVID_OTP, &devotp);
    AmpRes(c, i, L"OtpId", otpid); AmpRes(c, i, L"DevIdOtp", devotp);
    if (id != CS35L41_CHIP_ID || rev != CS35L41_REVID_B2) { st = AMP_ERR_ID; goto out; }

    /* 3.4 errata B2 (K81) + 4 записи ML под тем же ключом */
    if (!AmpWrSeq(c, t, cs35l41_revb2_errata_k81, 8)) goto out;
    if (!WRSEQ(cs35l41_revb2_errata_ml_extra)) goto out;
    if (!AmpWrSeq(c, t, cs35l41_revb2_errata_k81 + 8, 2)) goto out;

    /* 3.5 OTP trim */
    m = cs35l41_find_otp_map(otpid, devotp);
    if (!m) { st = AMP_ERR_OTPMAP; goto out; }
    if (!WRSEQ(cs35l41_test_key_unlock)) goto out;
    for (k = 0; k < CS35L41_OTP_SIZE_WORDS; k++)
        if (!AmpRd(c, t, CS35L41_OTP_MEM0 + 4 * k, &c->Otp[k])) goto out;
    n = cs35l41_otp_compute((const CS_U32 *)c->Otp, m, c->OtpOps, RTL_NUMBER_OF(c->OtpOps));
    AmpRes(c, i, L"OtpOps", n);
    if (n >= RTL_NUMBER_OF(c->OtpOps)) { st = AMP_ERR_OTPMAP; goto out; }   /* карта не влезла */
    if (!AmpUpdSeq(c, t, c->OtpOps, n)) goto out;
    if (!WRSEQ(cs35l41_test_key_lock)) goto out;

    /* 3.3/3.6/3.7 статика, маска IRQ; 3.8 ASP; 3.9 PLL от SCLK */
    if (!UPDSEQ(cs35l41_elish_static_cfg)) goto out;
    if (!WRSEQ(cs35l41_irq_mask_cfg)) goto out;
    if (!UPDSEQ(cs35l41_elish_asp_cfg)) goto out;
    if (!UPDSEQ(cs35l41_elish_pll_seq)) goto out;

    /* 3.10/3.11 маршрут ASPRX1 → ЦАП, безопасные уровни, слоты */
    if (!UPDSEQ(cs35l41_stage1_path)) goto out;
    if (!AmpUpd(c, t, CS35L41_AMP_GAIN_CTRL, CS35L41_AMP_GAIN_PCM_MASK, gain << CS35L41_AMP_GAIN_PCM_SHIFT)) goto out;
    if (!AmpUpd(c, t, CS35L41_AMP_DIG_VOL_CTRL, CS35L41_AMP_PCM_VOL_MASK | CS35L41_AMP_SFT_RAMP_MASK, digVol)) goto out;
    if (!AmpUpd(c, t, CS35L41_SP_FRAME_RX_SLOT, CS35L41_ASP_RX1_SLOT_MASK | CS35L41_ASP_RX2_SLOT_MASK,
                CS35L41_RX_SLOTS(elish_amps[i].stage1_rx1, elish_amps[i].stage1_rx2))) goto out;
    AmpDump(c, t, i, L"Pre");

    /* 3.12 включение: RX, Class-H, AMP_EN+BST → pup-патч → GLOBAL_EN → PUP_DONE */
    if (!UPDSEQ(cs35l41_stage1_power_up_pre)) goto out;
    if (!WRSEQ(cs35l41_pup_patch)) goto out;
    if (!AmpUpd(c, t, CS35L41_PWR_CTRL1, CS35L41_GLOBAL_EN, CS35L41_GLOBAL_EN)) goto out;
    for (k = 0; k < CS35L41_PUP_PDN_POLL_TRIES; k++) {
        if (AmpRd(c, t, CS35L41_IRQ1_STATUS1, &v) && (v & CS35L41_PUP_DONE)) break;
        UsDelay(CS35L41_PUP_PDN_POLL_US);
    }
    AmpRes(c, i, L"PupPolls", k);
    if (k == CS35L41_PUP_PDN_POLL_TRIES) { st = AMP_ERR_PUP; c->AmpOn |= 1u << i; goto out; }
    AmpWr(c, t, CS35L41_IRQ1_STATUS1, CS35L41_PUP_DONE);
    c->AmpOn |= 1u << i;
    UsDelay(20000);
    st = 0;
out:
    AmpDump(c, t, i, L"Post");
    AmpRes(c, i, L"IoErr", c->AmpIoErr);
    AmpRes(c, i, L"Result", st);
    WdfIoTargetClose(t);
    WdfObjectDelete(t);
    return st;
}

/* 3.14 выключение */
static VOID AmpDown(PELISHAUD_CTX c, ULONG i)
{
    WDFIOTARGET t = AmpOpen(c, i);
    ULONG v, k;
    if (!t) return;
    AmpUpd(c, t, CS35L41_PWR_CTRL2, CS35L41_AMP_EN, 0);
    AmpUpd(c, t, CS35L41_PWR_CTRL1, CS35L41_GLOBAL_EN, 0);
    for (k = 0; k < CS35L41_PUP_PDN_POLL_TRIES; k++) {
        if (AmpRd(c, t, CS35L41_IRQ1_STATUS1, &v) && (v & CS35L41_PDN_DONE)) break;
        UsDelay(CS35L41_PUP_PDN_POLL_US);
    }
    AmpWr(c, t, CS35L41_IRQ1_STATUS1, CS35L41_PDN_DONE);
    WRSEQ(cs35l41_pdn_patch);
    UPDSEQ(cs35l41_power_down_post);
    WdfIoTargetClose(t);
    WdfObjectDelete(t);
    c->AmpOn &= ~(1u << i);
}
