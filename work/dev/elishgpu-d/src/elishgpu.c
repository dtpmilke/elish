/*
 * elishgpu вЂ” READ-ONLY, gated MMIO observer for the Adreno 650 / SM8250 GPU
 * block on Xiaomi Pad 5 Pro ("elish"), Windows ARM64 26100.4343 / 26100.4349.
 *
 * WDM, root-enumerated ROOT\ELISHGPU, demand-start.
 *
 * WHAT IT DOES
 * ------------
 * One snapshot per device Start (no thread, no timer, no DPC, no polling).
 * Every MMIO access is a READ_REGISTER_ULONG inside __try/__except after an
 * allowlist check; every register/small group gets its own page-sized
 * MmMapIoSpaceEx(PAGE_READONLY|PAGE_NOCACHE) window that is unmapped
 * immediately.  There is no WRITE_REGISTER_* and no store through a mapped
 * pointer anywhere in this file.
 *
 * Stages (each deeper stage runs only if the previous gate is green):
 *
 *   A (always): QFPROM speed-bin 0x00784198, GPUCC CX GDSCR 0x03D9106C
 *     (exactly one read), then вЂ” only if CX GDSCR bit31==1 and the value is
 *     not 0xFFFFFFFF вЂ” GPUCC gpu_cc_ahb CBCR 0x03D91078, and only if that
 *     CBCR is bit0==1 && bit31==0 вЂ” SMMU sCR0 0x03DA0000 and ID0..ID3
 *     0x03DA0020.  Any other AHB/gate state leaves the SMMU untouched and
 *     logs "gate closed: gpu_cc_ahb clock off".
 *     The SMMU sub-gate is deliberately stricter than the task's "stage A"
 *     wording: PLAN.md В§3 says an unpowered SMMU read can hang the bus and
 *     the SMMU rail is gpu_cx_gdsc (DT:11789).  The task's own safety rule
 *     ("reading an unpowered domain hangs the bus") wins.
 *
 *   B (operator: StageB=1, default 0): only if stage A is green and CX is on.
 *     Reads the remaining GPUCC words from checks\02-gpucc-gdsc.txt:
 *     0x03D91540, 0x03D9100C, 0x03D91508, 0x03D91098.
 *
 *   C (operator: StageC=1, default 0): only if stage A is green and CX is on.
 *     It first reads the four gate inputs (GX GDSCR 0x03D9100C,
 *     GX_DOMAIN_MISC 0x03D91508, GMU CBCR 0x03D91098, GX GMU CBCR
 *     0x03D91064) and proceeds only when GX bit31==1, clamp bit0==0, GMU CBCR
 *     bit0==1/bit31==0, and GX GMU CBCR bit0==1/bit31==0.  Then it reads
 *     RSCC, GMU and GPU-core words from checks\04 and \05.  StageB and StageC
 *     are mutually exclusive: one risky stage per boot.
 *
 *   D (operator: Services\elishgpu\Parameters\StageD=1, default 0/absent):
 *     read-only display-path snapshot.
 *     mdss_core_gdsc 0x0AF03000 (bit31 PWR_ON, bit0 SW_COLLAPSE) is read
 *     FIRST and alone.  If bit31==0 (or the word is 0xFFFFFFFF / unreadable)
 *     nothing else in MDSS/DSI is touched and the log gets "D=off".  Only if
 *     the display domain is proven on: dispcc branch CBCRs, DSI ctrl0/ctrl1
 *     CTRL+STATUS, INTF0/INTF1 timing-engine/frame-counter/line-counter/status,
 *     and DSI PLL0/PLL1 lock status.  No I2C (KTZ8866 is never touched).
 *     Two Start/restart snapshots give dframe/dt: 120 fps means the scan kept
 *     running through sleep, 0 means it stopped.  Stage D is independent of
 *     B/C (separate display power domain); it is skipped only when the global
 *     Guard is already stuck, because then no further MMIO is allowed.
 *
 * GUARD
 * -----
 * Guard=1 is written and ZwFlushKey'ed before the first MMIO read.  If Guard
 * is already 1 at Start, no MMIO is touched and the driver returns
 * STATUS_DEVICE_CONFIGURATION_ERROR.  Guard is cleared to 0 only after stage A
 * returns normally; a read exception (or a failed Guard write) leaves it at 1
 * so the next boot refuses to touch MMIO.  Before stage B/C the guard is
 * re-armed; it is cleared only after that stage returns normally.  If the
 * driver cannot clear it, Stop does not clear it either.
 *
 * OUTPUT
 * ------
 * Exactly one text block per Start is appended to \SystemRoot\elishgpu.log
 * (FILE_WRITE_TO_END_OF_FILE, FILE_WRITE_THROUGH).  The same block is stored
 * as Snap_Log (REG_BINARY) plus individual DWORD/QWORD values under
 * HKLM\SYSTEM\CurrentControlSet\Services\elishgpu\Snap.
 *
 * ADDRESSES AND SOURCES (all from work\dev\gpu-clean; never invented)
 * -------------------------------------------------------------------
 *   QFPROM       0x00784198  PLAN.md:80, PLAN.md:280-283, checks\01:14-21,
 *                             DT:8291-8307 (fuse, no GPU supply)
 *   CX GDSCR     0x03D9106C  PLAN.md:73 (0x2441B << 2), checks\02a:22,27,
 *                             DT:3990; bit31 PWR_ON, bit0 SW_COLLAPSE
 *   gpu_cc_ahb   0x03D91078  PLAN.md:83, gpucc-kona.c:132-144 (enable_reg =
 *                             halt_reg = 0x1078, enable_mask = BIT(0)), base
 *                             GPUCC 0x03D90000 (DT:3725, PLAN.md:127);
 *                             bit0 ENABLE, bit31 CLK_OFF (clk-branch.c:47,52-68)
 *   SMMU sCR0    0x03DA0000  PLAN.md:86 (ARM_SMMU_GR0_sCR0), checks\03:26,
 *                             arm-smmu-regs.h:26, DT:11778
 *   SMMU ID0..3  0x03DA0020  PLAN.md:87, checks\03:32, arm-smmu-regs.h:48-51
 *   CX hw-ctrl   0x03D91540  checks\02:30,33, DT:3982-3986,
 *                             gdsc-regulator.c:107-114
 *   GX GDSCR     0x03D9100C  PLAN.md:74 (0x24403 << 2), checks\02:36,38,
 *                             DT:4016
 *   GX misc      0x03D91508  PLAN.md:75 (0x24542 << 2), checks\02:41,44,
 *                             DT:4004; bit0 GMEM clamp
 *   GMU CBCR     0x03D91098  PLAN.md:82, checks\02:47,54, gpucc-kona.c:172-177,
 *                             clk-branch.c:47,58-67; bit0 ENABLE, bit31 CLK_OFF
 *   GX GMU CBCR  0x03D91064  PLAN.md:85, gpucc-kona.c:280-296 (enable_reg =
 *                             halt_reg = 0x1064, enable_mask = BIT(0)), base
 *                             GPUCC 0x03D90000; bit0 ENABLE, bit31 CLK_OFF
 *                             (clk-branch.c:47,52-68).  gpucc-kona.c has no
 *                             gpu_cc_gx_gfx3d_clk branch; only GX_GMU exists.
 *   RSCC status  0x03DE0010  PLAN.md:71, checks\04:30,34
 *   RSCC seqbusy 0x03DE0404  PLAN.md:72, checks\04:37,39
 *   CM3_SYSRESET 0x03D7E000  PLAN.md:67, checks\04:42,45
 *   FW_INIT      0x03D7E070  PLAN.md:68, checks\04:48,51
 *   HFI status   0x03D7E600  PLAN.md:69, checks\04:54,56
 *   GMU breadcrumb 0x03D73FDC PLAN.md:70 (per independent review; see REPORT
 *                             В§13 for the kernel-arithmetic discrepancy)
 *   RBBM_STATUS  0x03D00840  PLAN.md:76, checks\05:29,32
 *   SECVID_TRUST 0x03D3D000  PLAN.md:77, checks\05:35,39
 *   GBIF_HALT    0x03D0F114  PLAN.md:79, checks\05:42,45
 *   CP_SQE_CNTL  0x03D02020  PLAN.md:78, checks\05:48,51
 *   SQE base     0x03D020C0  checks\05:54,57 (LO/HI, 8 bytes)
 *
 *   mdss GDSC    0x0AF03000  live.dts:3963-3965, map-disp:18;
 *                             bit31 PWR_ON, bit0 SW_COLLAPSE (gdsc.c:26,32)
 *   dispcc CBCRs 0x0AF02004..  dispcc-kona.c:1292/1310 (pclk0/1),
 *                0x0AF02028..  :879/915/1203/1221 (byte0/1, esc0/1),
 *                0x0AF0200C..  :1239/1257/1328/1382 (mdp/lut/rot/vsync),
 *                0x0AF02080   :861 (mdss_ahb)
 *                0x0AF0400C   :1346 (rscc_ahb)
 *                            base 0x0AF00000: live.dts:3713-3716,
 *                            map-disp:19; bit0 ENABLE, bit31 CLK_OFF
 *                            (clk-branch.c:47,52-68).  map-disp gives only
 *                            the base; the offsets come from dispcc-kona.c.
 *   DSI0 ctrl    0x0AE94000  live.dts:31138-31143, map-disp:32-33;
 *                             +0x04 DSI_CTRL (dsi_ctrl_reg.h:10) bit0 DSI_EN
 *                             (dsi_ctrl_hw_cmn.c:165-169), +0x08 DSI_STATUS
 *                             (dsi_ctrl_reg.h:11)
 *   DSI1 ctrl    0x0AE96000  live.dts:31182-31187, map-disp:32-33
 *   INTF0        0x0AE6B800  live.dts:31143 (mdp_intf of ctrl0), map-disp:33;
 *                             +0x000 TIMING_ENGINE_EN, +0x0A8 FRAME_LINE_COUNT_EN,
 *                             +0x0AC FRAME_COUNT, +0x0B0 LINE_COUNT,
 *                             +0x26C STATUS
 *                             (sde_hw_intf.c:12,39,40,41,65; read at :389-408)
 *   INTF1        0x0AE6C000  live.dts:31187 (mdp_intf of ctrl1)
 *   PLL0/PLL1    0x0AE94900/0x0AE96900  live.dts:31280-31307, map-disp:38;
 *                             +0x1B0 PLL_COMMON_STATUS_ONE, bit0 == lock
 *                             (dsi_pll_7nm.c:134,1324-1338)
 *
 * VERSION GATE
 * ------------
 * RtlGetVersion().dwBuildNumber must be 26100 and UBR must be 4343 or 4349
 * (same kernel contract as elishnt).  On a mismatch no MMIO is touched and
 * the log gets one "# version mismatch" record.
 *
 * Build: clang-cl + lld-link, WDK 10.0.28000.2526, see ..\build-elishgpu.ps1.
 */

#include <ntddk.h>

#define ELISHGPU_TAG 0x67706C65UL          /* 'elpg' */

#define SNAP_SUBKEY L"Snap"

#define EXPECTED_BUILD 26100UL

/* ===================== physical addresses (sources above) ============== */

#define PA_QFPROM          0x00784198ULL   /* PLAN:80, checks\01 */
#define PA_CX_GDSCR        0x03D9106CULL   /* PLAN:73, checks\02a */
#define PA_GPUCC_AHB_CBCR  0x03D91078ULL   /* PLAN:83, gpucc-kona.c:132-144 */
#define PA_SMMU_SCR0       0x03DA0000ULL   /* PLAN:86, checks\03[A] */
#define PA_SMMU_ID         0x03DA0020ULL   /* PLAN:87, checks\03[B] */

#define PA_CX_HWCTRL       0x03D91540ULL   /* checks\02[B] */
#define PA_GX_GDSCR        0x03D9100CULL   /* checks\02[C] */
#define PA_GX_MISC         0x03D91508ULL   /* checks\02[D] */
#define PA_GMU_CBCR        0x03D91098ULL   /* checks\02[E] */
#define PA_GX_GMU_CBCR     0x03D91064ULL   /* PLAN:85, gpucc-kona.c:280-296 */

#define PA_RSCC_STATUS0    0x03DE0010ULL   /* checks\04[A] */
#define PA_RSCC_SEQBUSY    0x03DE0404ULL   /* checks\04[B] */
#define PA_GMU_SYSRESET    0x03D7E000ULL   /* checks\04[C] */
#define PA_GMU_FWINIT      0x03D7E070ULL   /* checks\04[D] */
#define PA_GMU_HFI         0x03D7E600ULL   /* checks\04[E] */
#define PA_GMU_BREADCRUMB  0x03D73FDCULL   /* PLAN:70, checks\04[F], round-2 fix */

#define PA_RBBM_STATUS     0x03D00840ULL   /* checks\05[A] */
#define PA_RBBM_SECVID     0x03D3D000ULL   /* checks\05[B] */
#define PA_GBIF_HALT       0x03D0F114ULL   /* checks\05[C] */
#define PA_CP_SQE_CNTL     0x03D02020ULL   /* checks\05[D] */
#define PA_CP_SQE_BASE     0x03D020C0ULL   /* checks\05[E] */

/* ----- stage D: display path (read-only; sources in the header) ------- */

#define PA_MDSS_GDSC       0x0AF03000ULL   /* live.dts:3965, map-disp:18 */

#define PA_DISPCC_PCLK0    0x0AF02004ULL   /* dispcc-kona.c:1292 */
#define PA_DISPCC_PCLK1    0x0AF02008ULL   /* dispcc-kona.c:1310 */
#define PA_DISPCC_MDP      0x0AF0200CULL   /* dispcc-kona.c:1239 */
#define PA_DISPCC_ROT      0x0AF02014ULL   /* dispcc-kona.c:1328 */
#define PA_DISPCC_LUT      0x0AF0201CULL   /* dispcc-kona.c:1257 */
#define PA_DISPCC_VSYNC    0x0AF02024ULL   /* dispcc-kona.c:1382 */
#define PA_DISPCC_BYTE0    0x0AF02028ULL   /* dispcc-kona.c:879 */
#define PA_DISPCC_BYTE1    0x0AF02030ULL   /* dispcc-kona.c:915 */
#define PA_DISPCC_ESC0     0x0AF02038ULL   /* dispcc-kona.c:1203 */
#define PA_DISPCC_ESC1     0x0AF0203CULL   /* dispcc-kona.c:1221 */
#define PA_DISPCC_AHB      0x0AF02080ULL   /* dispcc-kona.c:861 */
#define PA_DISPCC_RSCC_AHB 0x0AF0400CULL   /* dispcc-kona.c:1346 */

#define PA_DSI0_CTRL       0x0AE94004ULL   /* live.dts:31140; DSI_CTRL */
#define PA_DSI0_STATUS     0x0AE94008ULL   /* dsi_ctrl_reg.h:11 */
#define PA_DSI1_CTRL       0x0AE96004ULL   /* live.dts:31184 */
#define PA_DSI1_STATUS     0x0AE96008ULL

#define PA_INTF0_BASE      0x0AE6B800ULL   /* live.dts:31143 */
#define PA_INTF1_BASE      0x0AE6C000ULL   /* live.dts:31187 */
#define INTF_TIMING_EN     0x000UL         /* sde_hw_intf.c:12 */
#define INTF_COUNT_EN      0x0A8UL         /* sde_hw_intf.c:39 */
#define INTF_FRAME_COUNT   0x0ACUL         /* sde_hw_intf.c:40 */
#define INTF_LINE_COUNT    0x0B0UL         /* sde_hw_intf.c:41 */
#define INTF_STATUS        0x26CUL         /* sde_hw_intf.c:65 */

#define PA_INTF0_EN         (PA_INTF0_BASE + INTF_TIMING_EN)
#define PA_INTF0_CNTEN      (PA_INTF0_BASE + INTF_COUNT_EN)
#define PA_INTF0_FRAME      (PA_INTF0_BASE + INTF_FRAME_COUNT)
#define PA_INTF0_LINE       (PA_INTF0_BASE + INTF_LINE_COUNT)
#define PA_INTF0_STATUS     (PA_INTF0_BASE + INTF_STATUS)
#define PA_INTF1_EN         (PA_INTF1_BASE + INTF_TIMING_EN)
#define PA_INTF1_CNTEN      (PA_INTF1_BASE + INTF_COUNT_EN)
#define PA_INTF1_FRAME      (PA_INTF1_BASE + INTF_FRAME_COUNT)
#define PA_INTF1_LINE       (PA_INTF1_BASE + INTF_LINE_COUNT)
#define PA_INTF1_STATUS     (PA_INTF1_BASE + INTF_STATUS)

#define PLL_COMMON_STATUS_ONE 0x1B0UL      /* dsi_pll_7nm.c:134 */
#define PA_DSI0_PLL_STATUS  (0x0AE94900ULL + PLL_COMMON_STATUS_ONE)
#define PA_DSI1_PLL_STATUS  (0x0AE96900ULL + PLL_COMMON_STATUS_ONE)

#define D_CLK_N 12

/* ===================== allowlist ====================================== */

typedef struct _GPU_RANGE {
    ULONG64 Pa;
    ULONG   Len;
} GPU_RANGE;

static const GPU_RANGE gAllow[] = {
    { PA_QFPROM,         4 },
    { PA_CX_GDSCR,       4 },
    { PA_GPUCC_AHB_CBCR, 4 },   /* gpucc-kona.c:132-144; PLAN:83 */
    { PA_SMMU_SCR0,      4 },
    { PA_SMMU_ID,       16 },
    { PA_CX_HWCTRL,      4 },
    { PA_GX_GDSCR,       4 },
    { PA_GX_MISC,        4 },
    { PA_GMU_CBCR,       4 },
    { PA_GX_GMU_CBCR,    4 },   /* gpucc-kona.c:280-296; PLAN:85 */
    { PA_RSCC_STATUS0,   4 },
    { PA_RSCC_SEQBUSY,   4 },
    { PA_GMU_SYSRESET,   4 },
    { PA_GMU_FWINIT,     4 },
    { PA_GMU_HFI,        4 },
    { PA_GMU_BREADCRUMB, 4 },
    { PA_RBBM_STATUS,    4 },
    { PA_RBBM_SECVID,    4 },
    { PA_GBIF_HALT,      4 },
    { PA_CP_SQE_CNTL,    4 },
    { PA_CP_SQE_BASE,    8 },

    /* stage D only вЂ” display power domain; never read unless StageD=1 and
       mdss_core_gdsc bit31 has been observed as 1 in the same snapshot. */
    { PA_MDSS_GDSC,      4 },
    { PA_DISPCC_PCLK0,   4 },
    { PA_DISPCC_PCLK1,   4 },
    { PA_DISPCC_MDP,     4 },
    { PA_DISPCC_ROT,     4 },
    { PA_DISPCC_LUT,     4 },
    { PA_DISPCC_VSYNC,   4 },
    { PA_DISPCC_BYTE0,   4 },
    { PA_DISPCC_BYTE1,   4 },
    { PA_DISPCC_ESC0,    4 },
    { PA_DISPCC_ESC1,    4 },
    { PA_DISPCC_AHB,     4 },
    { PA_DISPCC_RSCC_AHB,4 },
    { PA_DSI0_CTRL,      4 },
    { PA_DSI0_STATUS,    4 },
    { PA_DSI1_CTRL,      4 },
    { PA_DSI1_STATUS,    4 },
    { PA_INTF0_EN,       4 },
    { PA_INTF0_CNTEN,    4 },
    { PA_INTF0_FRAME,    4 },
    { PA_INTF0_LINE,     4 },
    { PA_INTF0_STATUS,   4 },
    { PA_INTF1_EN,       4 },
    { PA_INTF1_CNTEN,    4 },
    { PA_INTF1_FRAME,    4 },
    { PA_INTF1_LINE,     4 },
    { PA_INTF1_STATUS,   4 },
    { PA_DSI0_PLL_STATUS,4 },
    { PA_DSI1_PLL_STATUS,4 }
};

#define ALLOW_N (sizeof(gAllow) / sizeof(gAllow[0]))

/* ===================== result / error codes =========================== */

#define ERR_NONE       0x00000000UL
#define ERR_GUARD      0xE0000201UL   /* guard=1 at start, no MMIO */
#define ERR_GUARD_SET  0xE0000202UL   /* cannot arm/clear guard */
#define ERR_REG        0xE0000203UL   /* registry setup */
#define ERR_POOL       0xE0000204UL   /* pool allocation */
#define ERR_VERSION    0xE0000205UL   /* build/UBR mismatch */
#define ERR_READ       0xE0000210UL   /* MmMapIoSpaceEx / READ_REGISTER fault */
#define ERR_NORESP     0xE0000211UL   /* 0xFFFFFFFF from a register */
#define ERR_LOG        0xE0000212UL   /* cannot append to elishgpu.log */
#define ERR_CONFIG     0xE0000213UL   /* bad StageB/StageC combination */

/* gate-closed reasons */
#define R_NONE         0
#define R_CX_OFF       1
#define R_CX_NORESP    2
#define R_GX_OFF       3
#define R_CLAMP        4
#define R_GMUCLK       5
#define R_DISABLED     6
#define R_BOTH         7
#define R_NORESP       8
#define R_READFAIL     9
#define R_ARM          10
#define R_AFAIL        11
#define R_AHB_OFF      12   /* gpu_cc_ahb CBCR not bit0==1/bit31==0 */
#define R_GXCLK        13   /* gpu_cc_gx_gmu CBCR not bit0==1/bit31==0 */
#define R_DISP_OFF     14   /* stage D: mdss_core_gdsc bit31==0, no MDSS reads */
#define R_DISP_NORESP  15   /* stage D: mdss_core_gdsc == 0xFFFFFFFF */
#define R_GSTUCK       16   /* stage D skipped: global Guard already stuck */

/* ===================== types ========================================= */

typedef struct _RV {
    ULONG V;
    ULONG Read;
} RV;

typedef struct _EXT {
    PDEVICE_OBJECT Self, Lower, Pdo;
    HANDLE         RegKey;      /* Services\elishgpu */
    HANDLE         SnapKey;     /* Services\elishgpu\Snap */
    BOOLEAN        GuardOn;
    BOOLEAN        GuardStuck;  /* leave Guard=1 even on Stop */
    BOOLEAN        Started;

    ULONG          Err;
    LARGE_INTEGER  Time;
    ULONG          Build, Ubr, VersionOk;
    ULONG          OneShot, SnapReq;
    ULONG          B_Enabled, C_Enabled;
    ULONG          GuardRead;   /* 0 missing, 1 ok, 2 unreadable/wrong type */
    ULONG          GuardValue;

    /* stage A */
    RV             Qfprom, Cx, AhbClk, Scr0, Id[4];
    ULONG          SpeedBin;
    ULONG          A_Done, A_ReadFail;
    ULONG          CxOn, CxPwrOn, CxSwCollapse, CxNoResp;
    ULONG          AhbEnable, AhbClkOff, AhbGateOk;
    ULONG          SmmuGateReason;
    ULONG          SmmuRan, SmmuNoResp, SmmuValid;

    /* stage B and the stage C gate inputs */
    RV             CxHw, Gx, GxMisc, GmuClk, GxGmuClk;
    ULONG          GxPwrOn, GxClamp, GmuEnable, GmuClkOff;
    ULONG          GxGmuEnable, GxGmuClkOff, GxGmuGateOk;
    ULONG          GxGateOk, GmuGateOk, C_GateOk;
    ULONG          B_Ran, B_ReadFail, B_NoResp, B_Reason;

    /* stage C body */
    RV             RsccStatus0, RsccSeqBusy;
    RV             Cm3Sysreset, FwInit, HfiStatus, Breadcrumb;
    RV             RbbmStatus, Secvid, GbifHalt, CpSqeCntl, SqeLo, SqeHi;
    ULONG          FwInitOk, HfiReady, BreadcrumbRead;
    ULONG          C_GateRan, C_Ran, C_ReadFail, C_NoResp, C_Reason;

    /* stage D: read-only display path */
    ULONG          D_Enabled, D_Ran, D_GateRan, D_ReadFail, D_NoResp, D_Reason;
    ULONG          D_Off, D_PwrOn, D_SwCollapse;
    ULONG64        D_QpcFreq;
    LARGE_INTEGER  D_Qpc, D_Utc;
    RV             D_Gdsc;
    RV             D_Clk[D_CLK_N];
    ULONG          D_ClkEn[D_CLK_N], D_ClkOff[D_CLK_N];
    RV             D_DsiCtrl[2], D_DsiStatus[2];
    ULONG          D_DsiEn[2];
    RV             D_IntfEn[2], D_IntfCntEn[2], D_IntfFrame[2];
    RV             D_IntfLine[2], D_IntfStatus[2];
    ULONG          D_TimingEn[2], D_CountEn[2];
    RV             D_Pll[2];
    ULONG          D_PllLock[2];

    char          *LogText;
    ULONG          LogLen;
    ULONG          LogErr;
} EXT, *PEXT;

/* ===================== string builder ================================ */

#define LOG_CAP 8192UL

typedef struct _SB {
    char *B;
    ULONG Cap;
    ULONG Len;
} SB;

static VOID SbInit(SB *S, char *B, ULONG Cap)
{
    S->B = B;
    S->Cap = Cap;
    S->Len = 0;
    if (Cap) B[0] = 0;
}

static VOID SbCh(SB *S, char C)
{
    if (S->Len + 1 < S->Cap) {
        S->B[S->Len++] = C;
        S->B[S->Len] = 0;
    }
}

static VOID SbStr(SB *S, const char *T)
{
    while (*T) SbCh(S, *T++);
}

static VOID SbLine(SB *S)
{
    SbStr(S, "\r\n");
}

static VOID SbHex(SB *S, ULONG64 V, ULONG Digits)
{
    static const char H[] = "0123456789abcdef";
    char tmp[16];
    ULONG i;

    if (Digits > 16) Digits = 16;
    for (i = 0; i < Digits; i++)
        tmp[i] = H[(V >> ((Digits - 1 - i) * 4)) & 0xF];
    for (i = 0; i < Digits; i++) SbCh(S, tmp[i]);
}

static VOID SbDec(SB *S, ULONG64 V)
{
    char tmp[24];
    ULONG n = 0;

    if (V == 0) { SbCh(S, '0'); return; }
    while (V && n < 24) {
        tmp[n++] = (char)('0' + (V % 10));
        V /= 10;
    }
    while (n) SbCh(S, tmp[--n]);
}

static VOID SbRv(SB *S, const char *Name, const RV *R)
{
    SbStr(S, Name);
    SbStr(S, "=");
    if (R->Read) {
        SbStr(S, "0x");
        SbHex(S, R->V, 8);
    } else {
        SbStr(S, "n/a");
    }
}

static VOID RvSet(RV *R, ULONG V)
{
    R->V = V;
    R->Read = 1;
}

static const char *ReasonName(ULONG R)
{
    switch (R) {
    case R_NONE:      return "none";
    case R_CX_OFF:    return "cx_off";
    case R_CX_NORESP: return "cx_noresp";
    case R_GX_OFF:    return "gx_off";
    case R_CLAMP:     return "gmem_clamp_set";
    case R_GMUCLK:    return "gmu_clock_off";
    case R_DISABLED:  return "disabled";
    case R_BOTH:      return "stageB_and_stageC_both_set";
    case R_NORESP:    return "no_response_0xffffffff";
    case R_READFAIL:  return "read_or_map_failure";
    case R_ARM:       return "guard_arm_failure";
    case R_AFAIL:     return "stageA_failed";
    case R_AHB_OFF:   return "gpu_cc_ahb_clock_off";
    case R_GXCLK:     return "gx_clock_off";
    case R_DISP_OFF:  return "display_gdsc_off";
    case R_DISP_NORESP: return "display_gdsc_noresp";
    case R_GSTUCK:    return "guard_stuck";
    default:          return "unknown";
    }
}

/* ===================== registry helpers ============================== */

static UNICODE_STRING gReg;

static VOID WD(HANDLE H, const WCHAR *Name, ULONG V)
{
    UNICODE_STRING N;
    if (!H) return;
    RtlInitUnicodeString(&N, Name);
    ZwSetValueKey(H, &N, 0, REG_DWORD, &V, (ULONG)sizeof(V));
}

static VOID WQ(HANDLE H, const WCHAR *Name, ULONG64 V)
{
    UNICODE_STRING N;
    if (!H) return;
    RtlInitUnicodeString(&N, Name);
    ZwSetValueKey(H, &N, 0, REG_QWORD, &V, (ULONG)sizeof(V));
}

static VOID WB(HANDLE H, const WCHAR *Name, const VOID *Data, ULONG Len)
{
    UNICODE_STRING N;
    if (!H || !Data || !Len) return;
    RtlInitUnicodeString(&N, Name);
    ZwSetValueKey(H, &N, 0, REG_BINARY, (PVOID)Data, Len);
}

static VOID WRv(HANDLE H, const WCHAR *Name, const RV *R)
{
    if (R && R->Read) WD(H, Name, R->V);
}

typedef enum {
    REGVALUE_OK = 0,
    REGVALUE_MISSING = 1,   /* value does not exist (NOT_FOUND) */
    REGVALUE_BAD = 2        /* unreadable, wrong type or wrong length */
} REGVALUE_RESULT;

/*
 * Round-2 P3: Guard is special.  A missing value means "never armed" (0), but
 * any *other* failure to read it (access denied, wrong type, truncated data,
 * missing key handle) is treated as Guard=1 by the caller.  Silently reading
 * a corrupt Guard as 0 would defeat the crash barrier.
 */
static REGVALUE_RESULT RegGetDwordEx(HANDLE H, const WCHAR *Name, PULONG Out)
{
    ULONG64 Buf[16];
    UNICODE_STRING N;
    ULONG Len = 0;
    NTSTATUS St;
    PKEY_VALUE_PARTIAL_INFORMATION I = (PKEY_VALUE_PARTIAL_INFORMATION)Buf;

    if (!H || !Out) return REGVALUE_BAD;
    RtlInitUnicodeString(&N, Name);
    St = ZwQueryValueKey(H, &N, KeyValuePartialInformation,
                         Buf, (ULONG)sizeof(Buf), &Len);
    if (St == STATUS_OBJECT_NAME_NOT_FOUND) return REGVALUE_MISSING;
    if (!NT_SUCCESS(St)) return REGVALUE_BAD;
    if (I->Type != REG_DWORD || I->DataLength != (ULONG)sizeof(ULONG))
        return REGVALUE_BAD;
    *Out = *(ULONG *)I->Data;
    return REGVALUE_OK;
}

/* Config values: absent/bad both mean "use the default 0". */
static BOOLEAN RegGetDword(HANDLE H, const WCHAR *Name, PULONG Out)
{
    return RegGetDwordEx(H, Name, Out) == REGVALUE_OK;
}

/*
 * StageD is the only parameter under Services\elishgpu\Parameters (the A/B
 * knobs stay in the service key itself, exactly as before).  A missing
 * subkey, a missing value or a wrong type all mean 0 = stage D disabled.
 */
static ULONG ReadStageD(PEXT E)
{
    UNICODE_STRING N;
    OBJECT_ATTRIBUTES Oa;
    HANDLE H = NULL;
    ULONG V = 0;

    if (!E->RegKey) return 0;
    RtlInitUnicodeString(&N, L"Parameters");
    InitializeObjectAttributes(&Oa, &N,
        OBJ_KERNEL_HANDLE | OBJ_CASE_INSENSITIVE, E->RegKey, NULL);
    if (!NT_SUCCESS(ZwOpenKey(&H, KEY_QUERY_VALUE, &Oa))) return 0;
    (void)RegGetDword(H, L"StageD", &V);
    ZwClose(H);
    return V ? 1 : 0;
}

static NTSTATUS OpenReg(PEXT E)
{
    OBJECT_ATTRIBUTES Oa;

    if (!gReg.Buffer) return STATUS_INVALID_PARAMETER;
    InitializeObjectAttributes(&Oa, &gReg,
        OBJ_KERNEL_HANDLE | OBJ_CASE_INSENSITIVE, NULL, NULL);
    return ZwOpenKey(&E->RegKey,
                     KEY_SET_VALUE | KEY_QUERY_VALUE | KEY_CREATE_SUB_KEY, &Oa);
}

static NTSTATUS CreateSnap(PEXT E)
{
    OBJECT_ATTRIBUTES Oa;
    UNICODE_STRING N;

    if (!E->RegKey) return STATUS_INVALID_HANDLE;
    RtlInitUnicodeString(&N, SNAP_SUBKEY);
    InitializeObjectAttributes(&Oa, &N,
        OBJ_KERNEL_HANDLE | OBJ_CASE_INSENSITIVE, E->RegKey, NULL);
    return ZwCreateKey(&E->SnapKey, KEY_SET_VALUE | KEY_QUERY_VALUE, &Oa,
                       0, NULL, 0, NULL);
}

static VOID CloseReg(PEXT E)
{
    if (E->SnapKey) { ZwClose(E->SnapKey); E->SnapKey = NULL; }
    if (E->RegKey)  { ZwClose(E->RegKey);  E->RegKey = NULL; }
}

/* Guard is the only value written with a flush: it must survive a bugcheck. */
static NTSTATUS GuardSet(PEXT E, ULONG V)
{
    UNICODE_STRING N;
    NTSTATUS St;

    if (!E->RegKey) return STATUS_INVALID_HANDLE;
    RtlInitUnicodeString(&N, L"Guard");
    St = ZwSetValueKey(E->RegKey, &N, 0, REG_DWORD, &V, (ULONG)sizeof(V));
    if (!NT_SUCCESS(St)) return St;
    return ZwFlushKey(E->RegKey);
}

static NTSTATUS Arm(PEXT E)
{
    NTSTATUS St = GuardSet(E, 1);

    if (NT_SUCCESS(St)) {
        E->GuardOn = TRUE;
        E->GuardStuck = FALSE;
    }
    return St;
}

static NTSTATUS Disarm(PEXT E)
{
    NTSTATUS St;

    if (!E->GuardOn) return STATUS_SUCCESS;
    St = GuardSet(E, 0);
    if (NT_SUCCESS(St)) {
        E->GuardOn = FALSE;
        E->GuardStuck = FALSE;
    } else {
        E->GuardStuck = TRUE;
    }
    return St;
}

/* ===================== version ======================================= */

static BOOLEAN UbrAllowed(ULONG U)
{
    return (U == 4343UL || U == 4349UL);
}

static NTSTATUS ReadUbr(PULONG Ubr)
{
    UNICODE_STRING Path, Name;
    OBJECT_ATTRIBUTES Oa;
    HANDLE Key = NULL;
    NTSTATUS St;
    __declspec(align(8)) UCHAR Buf[sizeof(KEY_VALUE_PARTIAL_INFORMATION) +
                                      sizeof(ULONG) + 8];
    ULONG Len = 0;
    PKEY_VALUE_PARTIAL_INFORMATION Kv;

    RtlInitUnicodeString(&Path,
        L"\\Registry\\Machine\\SOFTWARE\\Microsoft\\Windows NT\\CurrentVersion");
    InitializeObjectAttributes(&Oa, &Path,
                               OBJ_CASE_INSENSITIVE | OBJ_KERNEL_HANDLE,
                               NULL, NULL);
    St = ZwOpenKey(&Key, KEY_READ, &Oa);
    if (!NT_SUCCESS(St)) return St;
    RtlInitUnicodeString(&Name, L"UBR");
    St = ZwQueryValueKey(Key, &Name, KeyValuePartialInformation,
                         Buf, sizeof(Buf), &Len);
    ZwClose(Key);
    if (!NT_SUCCESS(St)) return St;
    Kv = (PKEY_VALUE_PARTIAL_INFORMATION)Buf;
    if (Kv->Type != REG_DWORD || Kv->DataLength < sizeof(ULONG))
        return STATUS_OBJECT_TYPE_MISMATCH;
    RtlCopyMemory(Ubr, Kv->Data, sizeof(ULONG));
    return STATUS_SUCCESS;
}

static VOID ReadVersion(PEXT E)
{
    RTL_OSVERSIONINFOW Vi;
    NTSTATUS St;
    ULONG Ubr = 0xFFFFFFFFUL;

    RtlZeroMemory(&Vi, sizeof(Vi));
    Vi.dwOSVersionInfoSize = sizeof(Vi);
    St = RtlGetVersion(&Vi);
    E->Build = NT_SUCCESS(St) ? Vi.dwBuildNumber : 0;
    if (!NT_SUCCESS(ReadUbr(&Ubr))) Ubr = 0xFFFFFFFFUL;
    E->Ubr = Ubr;
    E->VersionOk = (NT_SUCCESS(St) && E->Build == EXPECTED_BUILD &&
                    UbrAllowed(Ubr)) ? 1 : 0;
}

/* ===================== MMIO read path ================================ */

static BOOLEAN AllowContains(ULONG64 Pa, ULONG Len)
{
    ULONG i;

    if (Len == 0) return FALSE;
    for (i = 0; i < ALLOW_N; i++) {
        ULONG64 Base = gAllow[i].Pa;
        ULONG   Size = gAllow[i].Len;
        ULONG64 Off;

        if (Pa < Base) continue;
        Off = Pa - Base;
        if (Off > Size) continue;
        if ((ULONG64)Len > (ULONG64)Size - Off) continue;
        return TRUE;
    }
    return FALSE;
}

/*
 * Read Len bytes (Len multiple of 4) from Pa into Out[Len/4].
 * The physical address must be 4-byte aligned and fully covered by one
 * allowlist entry.  The mapping is page-aligned (the smallest unit
 * MmMapIoSpaceEx can map), read-only and non-cached, and is unmapped before
 * returning.  No write occurs through the mapped window.
 */
static NTSTATUS MmioRead(ULONG64 Pa, ULONG Len, PULONG Out)
{
    PHYSICAL_ADDRESS P;
    ULONG64 PageBase;
    ULONG Off, MapLen, i;
    PUCHAR Va;
    NTSTATUS St = STATUS_SUCCESS;

    if (!Out || Len == 0 || (Len & 3) != 0 || (Pa & 3) != 0)
        return STATUS_INVALID_PARAMETER;
    if (!AllowContains(Pa, Len))
        return STATUS_ACCESS_DENIED;

    PageBase = Pa & ~0xFFFULL;
    Off = (ULONG)(Pa - PageBase);
    MapLen = (Off + Len + 0xFFFUL) & ~0xFFFUL;

    P.QuadPart = (LONGLONG)PageBase;
    Va = (PUCHAR)MmMapIoSpaceEx(P, MapLen, PAGE_READONLY | PAGE_NOCACHE);
    if (!Va) return STATUS_INSUFFICIENT_RESOURCES;

    __try {
        for (i = 0; i < Len / 4; i++)
            Out[i] = READ_REGISTER_ULONG((volatile ULONG *)(Va + Off + i * 4));
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        St = (NTSTATUS)GetExceptionCode();
        if (NT_SUCCESS(St)) St = STATUS_UNSUCCESSFUL;
    }

    MmUnmapIoSpace(Va, MapLen);
    return St;
}

typedef enum { RD_OK = 0, RD_NORESP = 1, RD_FAIL = 2 } RD_RESULT;

static ULONG MarkErr(PEXT E, ULONG Err)
{
    if (E->Err == ERR_NONE) E->Err = Err;
    return Err;
}

/*
 * Read one dword, store it in Snap immediately, and classify the result.
 * RD_NORESP is a normal read that returned 0xFFFFFFFF; RD_FAIL means the
 * mapping or the read itself failed (the caller must leave Guard=1).
 */
static RD_RESULT ReadReg(PEXT E, ULONG64 Pa, RV *R, const WCHAR *Name)
{
    ULONG V;
    NTSTATUS St;

    St = MmioRead(Pa, 4, &V);
    if (!NT_SUCCESS(St)) {
        MarkErr(E, ERR_READ);
        return RD_FAIL;
    }
    RvSet(R, V);
    WRv(E->SnapKey, Name, R);
    if (V == 0xFFFFFFFFUL) {
        MarkErr(E, ERR_NORESP);
        return RD_NORESP;
    }
    return RD_OK;
}

/* ===================== log =========================================== */

static VOID FreeLog(PEXT E)
{
    if (E->LogText) {
        ExFreePoolWithTag(E->LogText, ELISHGPU_TAG);
        E->LogText = NULL;
    }
    E->LogLen = 0;
}

static BOOLEAN LogAppend(PEXT E)
{
    UNICODE_STRING Path;
    OBJECT_ATTRIBUTES Oa;
    IO_STATUS_BLOCK Iosb;
    HANDLE File = NULL;
    LARGE_INTEGER Offset;
    NTSTATUS St;

    if (!E->LogText || E->LogLen == 0) return FALSE;

    RtlInitUnicodeString(&Path, L"\\SystemRoot\\elishgpu.log");
    InitializeObjectAttributes(&Oa, &Path,
                               OBJ_CASE_INSENSITIVE | OBJ_KERNEL_HANDLE,
                               NULL, NULL);
    RtlZeroMemory(&Iosb, sizeof(Iosb));
    St = ZwCreateFile(&File,
                      FILE_APPEND_DATA | FILE_WRITE_DATA | SYNCHRONIZE,
                      &Oa, &Iosb, NULL, FILE_ATTRIBUTE_NORMAL,
                      FILE_SHARE_READ | FILE_SHARE_WRITE,
                      FILE_OPEN_IF,
                      FILE_SYNCHRONOUS_IO_NONALERT | FILE_NON_DIRECTORY_FILE |
                          FILE_WRITE_THROUGH,
                      NULL, 0);
    if (!NT_SUCCESS(St)) {
        DbgPrint("elishgpu: ZwCreateFile(log) 0x%08X\n", St);
        E->LogErr = (ULONG)St;
        WD(E->SnapKey, L"Snap_LogErr", (ULONG)St);
        return FALSE;
    }

    /* FILE_WRITE_TO_END_OF_FILE: append, do not overwrite from offset 0. */
    Offset.LowPart = FILE_WRITE_TO_END_OF_FILE;
    Offset.HighPart = -1;
    RtlZeroMemory(&Iosb, sizeof(Iosb));
    St = ZwWriteFile(File, NULL, NULL, NULL, &Iosb,
                     E->LogText, E->LogLen, &Offset, NULL);
    if (!NT_SUCCESS(St)) {
        DbgPrint("elishgpu: ZwWriteFile(log) 0x%08X\n", St);
        E->LogErr = (ULONG)St;
        WD(E->SnapKey, L"Snap_LogErr", (ULONG)St);
        ZwClose(File);
        return FALSE;
    }

    ZwClose(File);
    WD(E->SnapKey, L"Snap_LogBytes", E->LogLen);
    WD(E->SnapKey, L"Snap_LogErr", 0);
    return TRUE;
}

/* ===================== stage A ======================================= */

static VOID StageA(PEXT E)
{
    NTSTATUS St;
    ULONG V;
    ULONG Id[4];
    ULONG i;

    E->A_Done = 1;
    E->A_ReadFail = 0;

    /* A1: QFPROM speed-bin.  Always-on fuse block, no GPU rail (PLAN В§3). */
    St = MmioRead(PA_QFPROM, 4, &V);
    if (!NT_SUCCESS(St)) {
        E->A_ReadFail = 1;
        E->A_Done = 0;
        MarkErr(E, ERR_READ);
        WD(E->SnapKey, L"A_Qfprom_Err", (ULONG)St);
        return;
    }
    RvSet(&E->Qfprom, V);
    E->SpeedBin = (V >> 29) & 7;
    WD(E->SnapKey, L"Qfprom_Pa", (ULONG)(PA_QFPROM & 0xFFFFFFFFULL));
    WRv(E->SnapKey, L"Qfprom_Raw", &E->Qfprom);
    WD(E->SnapKey, L"Qfprom_SpeedBin", E->SpeedBin);
    WD(E->SnapKey, L"Qfprom_BlankFuse", (V == 0xFFFFFFFFUL) ? 1 : 0);

    /* A2: GPUCC CX GDSCR вЂ” exactly one read in this driver. */
    St = MmioRead(PA_CX_GDSCR, 4, &V);
    if (!NT_SUCCESS(St)) {
        E->A_ReadFail = 1;
        E->A_Done = 0;
        MarkErr(E, ERR_READ);
        WD(E->SnapKey, L"A_CxGdscr_Err", (ULONG)St);
        return;
    }
    RvSet(&E->Cx, V);
    WRv(E->SnapKey, L"CxGdscr_Raw", &E->Cx);
    if (V == 0xFFFFFFFFUL) {
        E->CxNoResp = 1;
        MarkErr(E, ERR_NORESP);
    } else {
        E->CxPwrOn = (V >> 31) & 1;
        E->CxSwCollapse = V & 1;
        if (E->CxPwrOn) E->CxOn = 1;
    }
    WD(E->SnapKey, L"CxGdscr_PwrOn", E->CxPwrOn);
    WD(E->SnapKey, L"CxGdscr_SwCollapse", E->CxSwCollapse);
    WD(E->SnapKey, L"CxGdscr_NoResp", E->CxNoResp);

    /*
     * A3: gpu_cc_ahb CBCR 0x03D91078.  The SMMU hangs off gpu_cx_gdsc, but
     * its GPUCC AHB clock is a separate branch: bit0 ENABLE, bit31 CLK_OFF
     * (gpucc-kona.c:132-144, clk-branch.c:47,52-68).  Never touch SMMU unless
     * CX is on AND this branch reports enabled/not-halted.  A read failure or
     * 0xFFFFFFFF also means "not proven on": stop stage A and keep Guard=1.
     */
    if (!E->CxOn) {
        E->SmmuGateReason = E->CxNoResp ? R_CX_NORESP : R_CX_OFF;
        WD(E->SnapKey, L"Smmu_Ran", 0);
        WD(E->SnapKey, L"Smmu_NoResp", 0);
        WD(E->SnapKey, L"Smmu_Valid", 0);
        WD(E->SnapKey, L"Smmu_GateReason", E->SmmuGateReason);
        return;
    }

    St = MmioRead(PA_GPUCC_AHB_CBCR, 4, &V);
    if (!NT_SUCCESS(St)) {
        E->A_ReadFail = 1;
        E->A_Done = 0;
        E->SmmuGateReason = R_AHB_OFF;
        MarkErr(E, ERR_READ);
        WD(E->SnapKey, L"A_AhbClk_Err", (ULONG)St);
        WD(E->SnapKey, L"Smmu_Ran", 0);
        WD(E->SnapKey, L"Smmu_NoResp", 0);
        WD(E->SnapKey, L"Smmu_Valid", 0);
        WD(E->SnapKey, L"Smmu_GateReason", E->SmmuGateReason);
        return;
    }
    RvSet(&E->AhbClk, V);
    WRv(E->SnapKey, L"AhbClkCbcr_Raw", &E->AhbClk);
    if (V == 0xFFFFFFFFUL) {
        E->A_ReadFail = 1;
        E->A_Done = 0;
        E->SmmuGateReason = R_AHB_OFF;
        MarkErr(E, ERR_NORESP);
        WD(E->SnapKey, L"AhbClk_NoResp", 1);
        WD(E->SnapKey, L"Smmu_Ran", 0);
        WD(E->SnapKey, L"Smmu_NoResp", 0);
        WD(E->SnapKey, L"Smmu_Valid", 0);
        WD(E->SnapKey, L"Smmu_GateReason", E->SmmuGateReason);
        return;
    }
    E->AhbEnable = V & 1;
    E->AhbClkOff = (V >> 31) & 1;
    E->AhbGateOk = (E->AhbEnable && !E->AhbClkOff) ? 1 : 0;
    WD(E->SnapKey, L"AhbClk_Enable", E->AhbEnable);
    WD(E->SnapKey, L"AhbClk_ClkOff", E->AhbClkOff);
    WD(E->SnapKey, L"AhbClk_GateOk", E->AhbGateOk);
    if (!E->AhbGateOk) {
        E->SmmuGateReason = R_AHB_OFF;
        WD(E->SnapKey, L"Smmu_Ran", 0);
        WD(E->SnapKey, L"Smmu_NoResp", 0);
        WD(E->SnapKey, L"Smmu_Valid", 0);
        WD(E->SnapKey, L"Smmu_GateReason", E->SmmuGateReason);
        return;
    }

    E->SmmuGateReason = R_NONE;
    E->SmmuRan = 1;
    St = MmioRead(PA_SMMU_SCR0, 4, &V);
    if (!NT_SUCCESS(St)) {
        E->A_ReadFail = 1;
        E->A_Done = 0;
        MarkErr(E, ERR_READ);
        WD(E->SnapKey, L"A_Smmu_Err", (ULONG)St);
        return;
    }
    RvSet(&E->Scr0, V);
    WRv(E->SnapKey, L"Smmu_Scr0", &E->Scr0);

    if (V == 0xFFFFFFFFUL) {
        E->SmmuNoResp = 1;
        MarkErr(E, ERR_NORESP);
    } else {
        St = MmioRead(PA_SMMU_ID, 16, Id);
        if (!NT_SUCCESS(St)) {
            E->A_ReadFail = 1;
            E->A_Done = 0;
            MarkErr(E, ERR_READ);
            WD(E->SnapKey, L"A_Smmu_Err", (ULONG)St);
            return;
        }
        for (i = 0; i < 4; i++) RvSet(&E->Id[i], Id[i]);
        if (Id[0] == 0xFFFFFFFFUL && Id[1] == 0xFFFFFFFFUL &&
            Id[2] == 0xFFFFFFFFUL && Id[3] == 0xFFFFFFFFUL) {
            E->SmmuNoResp = 1;
            MarkErr(E, ERR_NORESP);
        } else if (Id[0] != 0 || Id[1] != 0) {
            E->SmmuValid = 1;
        }
    }

    WD(E->SnapKey, L"Smmu_Ran", E->SmmuRan);
    WD(E->SnapKey, L"Smmu_NoResp", E->SmmuNoResp);
    WD(E->SnapKey, L"Smmu_Valid", E->SmmuValid);
    WD(E->SnapKey, L"Smmu_GateReason", E->SmmuGateReason);
}

/* ===================== stage B ======================================= */

static VOID StageB(PEXT E)
{
    NTSTATUS St;

    E->B_Reason = R_NONE;
    if (!E->B_Enabled) { E->B_Reason = R_DISABLED; return; }
    if (!E->A_Done)    { E->B_Reason = R_AFAIL;    return; }
    if (!E->CxOn) {
        E->B_Reason = E->CxNoResp ? R_CX_NORESP : R_CX_OFF;
        return;
    }

    St = Arm(E);
    if (!NT_SUCCESS(St)) {
        E->B_Reason = R_ARM;
        MarkErr(E, ERR_GUARD_SET);
        return;
    }

    St = MmioRead(PA_CX_HWCTRL, 4, &E->CxHw.V);
    if (!NT_SUCCESS(St)) {
        E->B_ReadFail = 1;
        E->B_Reason = R_READFAIL;
        E->GuardStuck = TRUE;
        MarkErr(E, ERR_READ);
        return;
    }
    RvSet(&E->CxHw, E->CxHw.V);
    WRv(E->SnapKey, L"CxHwCtrl_Raw", &E->CxHw);
    if (E->CxHw.V == 0xFFFFFFFFUL) {
        E->B_NoResp = 1;
        E->B_Reason = R_NORESP;
        MarkErr(E, ERR_NORESP);
        goto disarm;
    }

    St = MmioRead(PA_GX_GDSCR, 4, &E->Gx.V);
    if (!NT_SUCCESS(St)) {
        E->B_ReadFail = 1;
        E->B_Reason = R_READFAIL;
        E->GuardStuck = TRUE;
        MarkErr(E, ERR_READ);
        return;
    }
    RvSet(&E->Gx, E->Gx.V);
    WRv(E->SnapKey, L"GxGdscr_Raw", &E->Gx);
    if (E->Gx.V == 0xFFFFFFFFUL) {
        E->B_NoResp = 1;
        E->B_Reason = R_NORESP;
        MarkErr(E, ERR_NORESP);
        goto disarm;
    }

    St = MmioRead(PA_GX_MISC, 4, &E->GxMisc.V);
    if (!NT_SUCCESS(St)) {
        E->B_ReadFail = 1;
        E->B_Reason = R_READFAIL;
        E->GuardStuck = TRUE;
        MarkErr(E, ERR_READ);
        return;
    }
    RvSet(&E->GxMisc, E->GxMisc.V);
    WRv(E->SnapKey, L"GxDomainMisc_Raw", &E->GxMisc);
    if (E->GxMisc.V == 0xFFFFFFFFUL) {
        E->B_NoResp = 1;
        E->B_Reason = R_NORESP;
        MarkErr(E, ERR_NORESP);
        goto disarm;
    }

    St = MmioRead(PA_GMU_CBCR, 4, &E->GmuClk.V);
    if (!NT_SUCCESS(St)) {
        E->B_ReadFail = 1;
        E->B_Reason = R_READFAIL;
        E->GuardStuck = TRUE;
        MarkErr(E, ERR_READ);
        return;
    }
    RvSet(&E->GmuClk, E->GmuClk.V);
    WRv(E->SnapKey, L"GmuClkCbcr_Raw", &E->GmuClk);
    if (E->GmuClk.V == 0xFFFFFFFFUL) {
        E->B_NoResp = 1;
        E->B_Reason = R_NORESP;
        MarkErr(E, ERR_NORESP);
        goto disarm;
    }

    E->GxPwrOn = (E->Gx.V >> 31) & 1;
    E->GxClamp = E->GxMisc.V & 1;
    E->GmuEnable = E->GmuClk.V & 1;
    E->GmuClkOff = (E->GmuClk.V >> 31) & 1;
    E->GxGateOk = (E->GxPwrOn && !E->GxClamp) ? 1 : 0;
    E->GmuGateOk = (E->GmuEnable && !E->GmuClkOff) ? 1 : 0;
    E->C_GateOk = (E->GxGateOk && E->GmuGateOk) ? 1 : 0;
    E->B_Ran = 1;

    WD(E->SnapKey, L"GxGdscr_PwrOn", E->GxPwrOn);
    WD(E->SnapKey, L"GxMisc_Clamp", E->GxClamp);
    WD(E->SnapKey, L"GmuClk_Enable", E->GmuEnable);
    WD(E->SnapKey, L"GmuClk_ClkOff", E->GmuClkOff);
    WD(E->SnapKey, L"GxGate_Ok", E->GxGateOk);
    WD(E->SnapKey, L"GmuGate_Ok", E->GmuGateOk);
    WD(E->SnapKey, L"Gpu_C_Gate_Ok", E->C_GateOk);

disarm:
    WD(E->SnapKey, L"StageB_Ran", E->B_Ran);
    WD(E->SnapKey, L"StageB_Reason", E->B_Reason);
    if (!NT_SUCCESS(Disarm(E))) {
        MarkErr(E, ERR_GUARD_SET);
        E->GuardStuck = TRUE;
    }
}

/* ===================== stage C ======================================= */

static VOID StageC(PEXT E)
{
    NTSTATUS St;
    ULONG V;
    ULONG Sqe[2];

    E->C_Reason = R_NONE;
    if (!E->C_Enabled) { E->C_Reason = R_DISABLED; return; }
    if (E->B_Enabled)  { E->C_Reason = R_BOTH;     return; }
    if (!E->A_Done)    { E->C_Reason = R_AFAIL;    return; }
    if (E->GuardStuck) { E->C_Reason = R_AFAIL;    return; }
    if (!E->CxOn) {
        E->C_Reason = E->CxNoResp ? R_CX_NORESP : R_CX_OFF;
        return;
    }

    St = Arm(E);
    if (!NT_SUCCESS(St)) {
        E->C_Reason = R_ARM;
        MarkErr(E, ERR_GUARD_SET);
        return;
    }

    /*
     * Gate inputs.  These are the same GPUCC words as stage B, plus the GX
     * GMU clock; stage C re-reads them because it must make its own decision
     * in the same boot (StageB=0 here).  All four are in the GPUCC block,
     * readable while CX is on.
     */
    E->C_GateRan = 1;
    St = MmioRead(PA_GX_GDSCR, 4, &V);
    if (!NT_SUCCESS(St)) {
        E->C_ReadFail = 1; E->C_Reason = R_READFAIL;
        E->GuardStuck = TRUE; MarkErr(E, ERR_READ); return;
    }
    RvSet(&E->Gx, V);
    WRv(E->SnapKey, L"GxGdscr_Raw", &E->Gx);
    if (V == 0xFFFFFFFFUL) {
        E->C_NoResp = 1; E->C_Reason = R_NORESP;
        MarkErr(E, ERR_NORESP); goto disarm;
    }

    St = MmioRead(PA_GX_MISC, 4, &V);
    if (!NT_SUCCESS(St)) {
        E->C_ReadFail = 1; E->C_Reason = R_READFAIL;
        E->GuardStuck = TRUE; MarkErr(E, ERR_READ); return;
    }
    RvSet(&E->GxMisc, V);
    WRv(E->SnapKey, L"GxDomainMisc_Raw", &E->GxMisc);
    if (V == 0xFFFFFFFFUL) {
        E->C_NoResp = 1; E->C_Reason = R_NORESP;
        MarkErr(E, ERR_NORESP); goto disarm;
    }

    St = MmioRead(PA_GMU_CBCR, 4, &V);
    if (!NT_SUCCESS(St)) {
        E->C_ReadFail = 1; E->C_Reason = R_READFAIL;
        E->GuardStuck = TRUE; MarkErr(E, ERR_READ); return;
    }
    RvSet(&E->GmuClk, V);
    WRv(E->SnapKey, L"GmuClkCbcr_Raw", &E->GmuClk);
    if (V == 0xFFFFFFFFUL) {
        E->C_NoResp = 1; E->C_Reason = R_NORESP;
        MarkErr(E, ERR_NORESP); goto disarm;
    }

    /*
     * Round-2 P2: GX/gfx3d clock gate.  gpucc-kona.c has no
     * gpu_cc_gx_gfx3d_clk branch; the GX-domain CBCR that does exist is
     * gpu_cc_gx_gmu_clk: enable_reg = halt_reg = 0x1064, enable_mask = BIT(0),
     * halt_check = BRANCH_HALT; PA = 0x03D90000 + 0x1064 = 0x03D91064.
     * Require bit0 ENABLE=1 and bit31 CLK_OFF=0 before touching GX/RSCC/GMU.
     */
    St = MmioRead(PA_GX_GMU_CBCR, 4, &V);
    if (!NT_SUCCESS(St)) {
        E->C_ReadFail = 1; E->C_Reason = R_READFAIL;
        E->GuardStuck = TRUE; MarkErr(E, ERR_READ); return;
    }
    RvSet(&E->GxGmuClk, V);
    WRv(E->SnapKey, L"GxGmuClkCbcr_Raw", &E->GxGmuClk);
    if (V == 0xFFFFFFFFUL) {
        E->C_NoResp = 1; E->C_Reason = R_NORESP;
        MarkErr(E, ERR_NORESP); goto disarm;
    }

    E->GxPwrOn = (E->Gx.V >> 31) & 1;
    E->GxClamp = E->GxMisc.V & 1;
    E->GmuEnable = E->GmuClk.V & 1;
    E->GmuClkOff = (E->GmuClk.V >> 31) & 1;
    E->GxGmuEnable = E->GxGmuClk.V & 1;
    E->GxGmuClkOff = (E->GxGmuClk.V >> 31) & 1;
    E->GxGateOk = (E->GxPwrOn && !E->GxClamp) ? 1 : 0;
    E->GmuGateOk = (E->GmuEnable && !E->GmuClkOff) ? 1 : 0;
    E->GxGmuGateOk = (E->GxGmuEnable && !E->GxGmuClkOff) ? 1 : 0;
    E->C_GateOk = (E->GxGateOk && E->GmuGateOk && E->GxGmuGateOk) ? 1 : 0;

    WD(E->SnapKey, L"GxGdscr_PwrOn", E->GxPwrOn);
    WD(E->SnapKey, L"GxMisc_Clamp", E->GxClamp);
    WD(E->SnapKey, L"GmuClk_Enable", E->GmuEnable);
    WD(E->SnapKey, L"GmuClk_ClkOff", E->GmuClkOff);
    WD(E->SnapKey, L"GxGmuClk_Enable", E->GxGmuEnable);
    WD(E->SnapKey, L"GxGmuClk_ClkOff", E->GxGmuClkOff);
    WD(E->SnapKey, L"GxGate_Ok", E->GxGateOk);
    WD(E->SnapKey, L"GmuGate_Ok", E->GmuGateOk);
    WD(E->SnapKey, L"GxGmuGate_Ok", E->GxGmuGateOk);
    WD(E->SnapKey, L"Gpu_C_Gate_Ok", E->C_GateOk);

    if (!E->C_GateOk) {
        if (!E->GxPwrOn)            E->C_Reason = R_GX_OFF;
        else if (E->GxClamp)        E->C_Reason = R_CLAMP;
        else if (!E->GxGmuGateOk)   E->C_Reason = R_GXCLK;
        else                        E->C_Reason = R_GMUCLK;
        goto disarm;
    }

#define C_REG(pa, field, name)                                              \
    do {                                                                    \
        RD_RESULT rr = ReadReg(E, (pa), &(field), (name));                  \
        if (rr == RD_FAIL) {                                                \
            E->C_ReadFail = 1; E->C_Reason = R_READFAIL;                    \
            E->GuardStuck = TRUE; return;                                   \
        }                                                                   \
        if (rr == RD_NORESP) {                                              \
            E->C_NoResp = 1; E->C_Reason = R_NORESP; goto disarm;           \
        }                                                                   \
    } while (0)

    C_REG(PA_RSCC_STATUS0, E->RsccStatus0, L"Rscc_Status0_Raw");
    C_REG(PA_RSCC_SEQBUSY, E->RsccSeqBusy, L"Rscc_SeqBusy_Raw");
    C_REG(PA_GMU_SYSRESET, E->Cm3Sysreset, L"Gmu_Cm3Sysreset_Raw");
    C_REG(PA_GMU_FWINIT,   E->FwInit,     L"Gmu_FwInitResult_Raw");

    E->FwInitOk = ((E->FwInit.V & 0x1FFUL) == 0x100UL) ? 1 : 0;
    WD(E->SnapKey, L"Gmu_FwInitOk", E->FwInitOk);

    C_REG(PA_GMU_HFI, E->HfiStatus, L"Gmu_HfiStatus_Raw");
    E->HfiReady = E->HfiStatus.V & 1;
    WD(E->SnapKey, L"Gmu_HfiReady", E->HfiReady);

    C_REG(PA_RBBM_STATUS, E->RbbmStatus, L"Gpu_RbbmStatus_Raw");
    C_REG(PA_RBBM_SECVID, E->Secvid,     L"Gpu_SecvidTrust_Raw");
    C_REG(PA_GBIF_HALT,   E->GbifHalt,   L"Gpu_GbifHalt_Raw");
    C_REG(PA_CP_SQE_CNTL, E->CpSqeCntl,  L"Gpu_CpSqeCntl_Raw");

    St = MmioRead(PA_CP_SQE_BASE, 8, Sqe);
    if (!NT_SUCCESS(St)) {
        E->C_ReadFail = 1; E->C_Reason = R_READFAIL;
        E->GuardStuck = TRUE; MarkErr(E, ERR_READ); return;
    }
    RvSet(&E->SqeLo, Sqe[0]);
    RvSet(&E->SqeHi, Sqe[1]);
    WRv(E->SnapKey, L"Gpu_CpSqeBaseLo", &E->SqeLo);
    WRv(E->SnapKey, L"Gpu_CpSqeBaseHi", &E->SqeHi);
    if (Sqe[0] == 0xFFFFFFFFUL || Sqe[1] == 0xFFFFFFFFUL) {
        E->C_NoResp = 1; E->C_Reason = R_NORESP;
        MarkErr(E, ERR_NORESP); goto disarm;
    }

    /* Optional breadcrumb only when the check-04 condition holds. */
    if (E->Cm3Sysreset.V == 0 && E->FwInit.V == 0) {
        C_REG(PA_GMU_BREADCRUMB, E->Breadcrumb, L"Gmu_Breadcrumb_Raw");
        E->BreadcrumbRead = 1;
        WD(E->SnapKey, L"Gmu_Breadcrumb_Read", 1);
    }

    E->C_Ran = 1;

disarm:
    WD(E->SnapKey, L"StageC_GateRan", E->C_GateRan);
    WD(E->SnapKey, L"StageC_Ran", E->C_Ran);
    WD(E->SnapKey, L"StageC_Reason", E->C_Reason);
    if (!NT_SUCCESS(Disarm(E))) {
        MarkErr(E, ERR_GUARD_SET);
        E->GuardStuck = TRUE;
    }
}

/* ===================== stage D (display, read-only) ================== */

/*
 * The display domain is independent from GPU CX/GX, so Stage D arms the
 * Guard again and makes its own power decision.  mdss_core_gdsc is the one
 * and only read that is allowed before the domain is proven on: a read into
 * an unpowered MDSS/DSI region can hang the interconnect.  If bit31 is 0,
 * 0xFFFFFFFF, or the read faults, no other display register is touched.
 */
static VOID StageD(PEXT E)
{
    static const ULONG64 Pa[D_CLK_N] = {
        PA_DISPCC_MDP,   PA_DISPCC_PCLK0, PA_DISPCC_PCLK1,
        PA_DISPCC_BYTE0, PA_DISPCC_BYTE1, PA_DISPCC_ESC0,
        PA_DISPCC_ESC1,  PA_DISPCC_AHB,   PA_DISPCC_VSYNC,
        PA_DISPCC_ROT,   PA_DISPCC_LUT,   PA_DISPCC_RSCC_AHB
    };
    static const WCHAR *const Name[D_CLK_N] = {
        L"D_Clk_Mdp",   L"D_Clk_Pclk0", L"D_Clk_Pclk1",
        L"D_Clk_Byte0", L"D_Clk_Byte1", L"D_Clk_Esc0",
        L"D_Clk_Esc1",  L"D_Clk_Ahb",   L"D_Clk_Vsync",
        L"D_Clk_Rot",   L"D_Clk_Lut",   L"D_Clk_RsccAhb"
    };
    LARGE_INTEGER Fq;
    NTSTATUS St;
    ULONG V;
    ULONG i;

    E->D_Reason = R_NONE;
    if (!E->D_Enabled) { E->D_Reason = R_DISABLED; return; }
    if (E->GuardStuck) { E->D_Reason = R_GSTUCK;   return; }

    St = Arm(E);
    if (!NT_SUCCESS(St)) {
        E->D_Reason = R_ARM;
        MarkErr(E, ERR_GUARD_SET);
        return;
    }

    Fq.QuadPart = 0;
    E->D_Qpc = KeQueryPerformanceCounter(&Fq);
    E->D_QpcFreq = (ULONG64)Fq.QuadPart;
    KeQuerySystemTime(&E->D_Utc);
    E->D_GateRan = 1;

    /* D1: the ONLY read allowed before display power is proven on. */
    St = MmioRead(PA_MDSS_GDSC, 4, &V);
    if (!NT_SUCCESS(St)) {
        E->D_ReadFail = 1;
        E->D_Reason = R_READFAIL;
        E->GuardStuck = TRUE;
        MarkErr(E, ERR_READ);
        WD(E->SnapKey, L"D_Gdsc_Err", (ULONG)St);
        return;
    }
    RvSet(&E->D_Gdsc, V);
    WRv(E->SnapKey, L"D_Gdsc_Raw", &E->D_Gdsc);
    if (V == 0xFFFFFFFFUL) {
        E->D_Off = 1;
        E->D_NoResp = 1;
        E->D_Reason = R_DISP_NORESP;
        MarkErr(E, ERR_NORESP);
        goto disarm;
    }
    E->D_PwrOn = (V >> 31) & 1;
    E->D_SwCollapse = V & 1;
    WD(E->SnapKey, L"D_Gdsc_PwrOn", E->D_PwrOn);
    WD(E->SnapKey, L"D_Gdsc_SwCollapse", E->D_SwCollapse);
    if (!E->D_PwrOn) {
        E->D_Off = 1;
        E->D_Reason = R_DISP_OFF;
        goto disarm;
    }

#define D_REG(pa, field, name)                                              \
    do {                                                                    \
        RD_RESULT rr = ReadReg(E, (pa), &(field), (name));                  \
        if (rr == RD_FAIL) {                                                \
            E->D_ReadFail = 1; E->D_Reason = R_READFAIL;                    \
            E->GuardStuck = TRUE; return;                                   \
        }                                                                   \
        if (rr == RD_NORESP) {                                              \
            E->D_NoResp = 1; E->D_Reason = R_NORESP; goto disarm;           \
        }                                                                   \
    } while (0)

    /* D1b (review fix 2026-11-07): GDSC PWR_ON does not prove the AHB clock
       runs. Read ONLY disp_cc_mdss_ahb_clk first; if its CLK_OFF (bit31) is
       set, or the read is 0xFFFFFFFF, do not touch DSI/INTF/PLL/other CBCRs. */
    {
        RD_RESULT ra = ReadReg(E, PA_DISPCC_AHB, &E->D_Clk[7], L"D_Clk_Ahb");
        if (ra == RD_FAIL) {
            E->D_ReadFail = 1; E->D_Reason = R_READFAIL;
            E->GuardStuck = TRUE; return;
        }
        if (ra == RD_NORESP) {
            E->D_NoResp = 1; E->D_Reason = R_NORESP; goto disarm;
        }
        if ((E->D_Clk[7].V >> 31) & 1) {
            E->D_ClkEn[7] = E->D_Clk[7].V & 1;
            E->D_ClkOff[7] = 1;
            E->D_Off = 1;
            E->D_Reason = R_DISP_OFF;   /* AHB clock off: MDSS regs not safe */
            goto disarm;
        }
    }

    /* D2: dispcc branch gates (bit0 ENABLE, bit31 CLK_OFF). */
    for (i = 0; i < D_CLK_N; i++) {
        D_REG(Pa[i], E->D_Clk[i], Name[i]);
        E->D_ClkEn[i] = E->D_Clk[i].V & 1;
        E->D_ClkOff[i] = (E->D_Clk[i].V >> 31) & 1;
    }

    /* D3: DSI controller enable and raw status. */
    for (i = 0; i < 2; i++) {
        D_REG(i ? PA_DSI1_CTRL : PA_DSI0_CTRL, E->D_DsiCtrl[i],
              i ? L"D_Dsi1_Ctrl" : L"D_Dsi0_Ctrl");
        E->D_DsiEn[i] = E->D_DsiCtrl[i].V & 1;
        D_REG(i ? PA_DSI1_STATUS : PA_DSI0_STATUS, E->D_DsiStatus[i],
              i ? L"D_Dsi1_Status" : L"D_Dsi0_Status");
    }

    /* D4: MDP INTF timing engine, frame/line counters, status. */
    for (i = 0; i < 2; i++) {
        D_REG(i ? PA_INTF1_EN : PA_INTF0_EN, E->D_IntfEn[i],
              i ? L"D_Intf1_TimingEn" : L"D_Intf0_TimingEn");
        E->D_TimingEn[i] = E->D_IntfEn[i].V & 1;
        D_REG(i ? PA_INTF1_CNTEN : PA_INTF0_CNTEN, E->D_IntfCntEn[i],
              i ? L"D_Intf1_CountEn" : L"D_Intf0_CountEn");
        E->D_CountEn[i] = E->D_IntfCntEn[i].V & 3;
        D_REG(i ? PA_INTF1_FRAME : PA_INTF0_FRAME, E->D_IntfFrame[i],
              i ? L"D_Intf1_FrameCount" : L"D_Intf0_FrameCount");
        D_REG(i ? PA_INTF1_LINE : PA_INTF0_LINE, E->D_IntfLine[i],
              i ? L"D_Intf1_LineCount" : L"D_Intf0_LineCount");
        D_REG(i ? PA_INTF1_STATUS : PA_INTF0_STATUS, E->D_IntfStatus[i],
              i ? L"D_Intf1_Status" : L"D_Intf0_Status");
    }

    /* D5: DSI PLL lock (PLL_COMMON_STATUS_ONE.bit0). */
    for (i = 0; i < 2; i++) {
        D_REG(i ? PA_DSI1_PLL_STATUS : PA_DSI0_PLL_STATUS, E->D_Pll[i],
              i ? L"D_Pll1_Status" : L"D_Pll0_Status");
        E->D_PllLock[i] = E->D_Pll[i].V & 1;
    }

    E->D_Ran = 1;

#undef D_REG

disarm:
    /* A gated "off" answer is a complete snapshot; a no-response from a
       display body register is not (D_Ran stays 0 -> Snap_Partial=1). */
    if (E->D_Reason == R_DISP_OFF || E->D_Reason == R_DISP_NORESP)
        E->D_Ran = 1;
    WD(E->SnapKey, L"StageD_GateRan", E->D_GateRan);
    WD(E->SnapKey, L"StageD_Ran", E->D_Ran);
    WD(E->SnapKey, L"StageD_Reason", E->D_Reason);
    if (!NT_SUCCESS(Disarm(E))) {
        MarkErr(E, ERR_GUARD_SET);
        E->GuardStuck = TRUE;
    }
}

/* ===================== logs ========================================== */

static VOID BuildMetaLog(PEXT E, SB *B)
{
    SbStr(B, "# elishgpu 1.0.0.0 ROOT\\ELISHGPU read-only gated MMIO snapshot\r\n");
    SbStr(B, "T=0x"); SbHex(B, (ULONG64)E->Time.QuadPart, 16);
    SbStr(B, " build="); SbDec(B, E->Build);
    SbStr(B, " ubr="); SbDec(B, E->Ubr);
    SbStr(B, " version_ok="); SbDec(B, E->VersionOk ? 1 : 0); SbLine(B);

    SbStr(B, "cfg: OneShot="); SbDec(B, E->OneShot);
    SbStr(B, " SnapReq="); SbDec(B, E->SnapReq);
    SbStr(B, " StageB="); SbDec(B, E->B_Enabled);
    SbStr(B, " StageC="); SbDec(B, E->C_Enabled);
    SbStr(B, " StageD="); SbDec(B, E->D_Enabled); SbLine(B);
}

static VOID DName(SB *B, const char *N, const RV *R)
{
    SbStr(B, N); SbStr(B, "=");
    if (R->Read) { SbStr(B, "0x"); SbHex(B, R->V, 8); }
    else SbStr(B, "n/a");
}

static VOID BuildDLog(PEXT E, SB *B)
{
    static const char *const Cn[D_CLK_N] = {
        "mdp", "pclk0", "pclk1", "byte0", "byte1", "esc0",
        "esc1", "ahb", "vsync", "rot", "lut", "rscc_ahb"
    };
    ULONG i;

    SbStr(B, "stageD: cfg="); SbDec(B, E->D_Enabled);
    SbStr(B, " gate_ran="); SbDec(B, E->D_GateRan);
    SbStr(B, " ran="); SbDec(B, E->D_Ran);
    SbStr(B, " off="); SbDec(B, E->D_Off);
    SbStr(B, " noresp="); SbDec(B, E->D_NoResp);
    SbStr(B, " reason="); SbStr(B, ReasonName(E->D_Reason)); SbLine(B);

    if (!E->D_Enabled) return;
    if (!E->D_GateRan) {
        SbStr(B, "gate closed: stageD ");
        SbStr(B, ReasonName(E->D_Reason)); SbLine(B);
        return;
    }
    if (E->D_ReadFail) {
        SbStr(B, "gate closed: stageD read_or_map_failure "
                  "(Guard left armed)\r\n");
        return;
    }

    SbStr(B, "D"); if (E->D_Off) SbStr(B, "=off");
    SbStr(B, " gdsc=");
    if (E->D_Gdsc.Read) { SbStr(B, "0x"); SbHex(B, E->D_Gdsc.V, 8); }
    else SbStr(B, "n/a");
    SbStr(B, " pwr_on="); SbDec(B, E->D_PwrOn);
    SbStr(B, " sw_collapse="); SbDec(B, E->D_SwCollapse);

    SbStr(B, " dsi0_en=");
    if (E->D_DsiCtrl[0].Read) SbDec(B, E->D_DsiEn[0]); else SbStr(B, "n/a");
    SbStr(B, " dsi1_en=");
    if (E->D_DsiCtrl[1].Read) SbDec(B, E->D_DsiEn[1]); else SbStr(B, "n/a");

    SbStr(B, " frame_count=");
    if (E->D_IntfFrame[0].Read) SbDec(B, E->D_IntfFrame[0].V);
    else SbStr(B, "n/a");
    SbStr(B, " line_count=");
    if (E->D_IntfLine[0].Read) SbDec(B, E->D_IntfLine[0].V);
    else SbStr(B, "n/a");
    SbStr(B, " timing_en=");
    if (E->D_IntfEn[0].Read) SbDec(B, E->D_TimingEn[0]);
    else SbStr(B, "n/a");
    SbStr(B, " count_en=");
    if (E->D_IntfCntEn[0].Read) SbDec(B, E->D_CountEn[0]);
    else SbStr(B, "n/a");

    SbStr(B, " frame_count1=");
    if (E->D_IntfFrame[1].Read) SbDec(B, E->D_IntfFrame[1].V);
    else SbStr(B, "n/a");
    SbStr(B, " line_count1=");
    if (E->D_IntfLine[1].Read) SbDec(B, E->D_IntfLine[1].V);
    else SbStr(B, "n/a");
    SbStr(B, " timing_en1=");
    if (E->D_IntfEn[1].Read) SbDec(B, E->D_TimingEn[1]);
    else SbStr(B, "n/a");
    SbStr(B, " count_en1=");
    if (E->D_IntfCntEn[1].Read) SbDec(B, E->D_CountEn[1]);
    else SbStr(B, "n/a");

    SbStr(B, " qpc=0x"); SbHex(B, (ULONG64)E->D_Qpc.QuadPart, 16);
    SbStr(B, " qpc_freq="); SbDec(B, E->D_QpcFreq);
    SbStr(B, " utc=0x"); SbHex(B, (ULONG64)E->D_Utc.QuadPart, 16);
    SbLine(B);

    if (E->D_Off) {
        SbStr(B, "D=off: mdss_core_gdsc not proven on; "
                  "no MDSS/DSI/dispcc reads performed\r\n");
        return;
    }

    SbStr(B, "D raw: ");
    DName(B, "dsi0_ctrl", &E->D_DsiCtrl[0]);
    SbStr(B, " "); DName(B, "dsi0_status", &E->D_DsiStatus[0]);
    SbStr(B, " "); DName(B, "dsi1_ctrl", &E->D_DsiCtrl[1]);
    SbStr(B, " "); DName(B, "dsi1_status", &E->D_DsiStatus[1]);
    SbStr(B, " "); DName(B, "intf0_status", &E->D_IntfStatus[0]);
    SbStr(B, " "); DName(B, "intf1_status", &E->D_IntfStatus[1]);
    SbLine(B);

    SbStr(B, "D pll: ");
    DName(B, "pll0", &E->D_Pll[0]);
    SbStr(B, " lock0="); SbDec(B, E->D_PllLock[0]);
    SbStr(B, " "); DName(B, "pll1", &E->D_Pll[1]);
    SbStr(B, " lock1="); SbDec(B, E->D_PllLock[1]);
    SbLine(B);

    SbStr(B, "D clk(raw/en/clk_off):");
    for (i = 0; i < D_CLK_N; i++) {
        SbStr(B, " "); SbStr(B, Cn[i]); SbStr(B, "=");
        if (E->D_Clk[i].Read) { SbStr(B, "0x"); SbHex(B, E->D_Clk[i].V, 8); }
        else SbStr(B, "n/a");
        SbStr(B, "/"); SbDec(B, E->D_ClkEn[i]);
        SbStr(B, "/"); SbDec(B, E->D_ClkOff[i]);
    }
    SbLine(B);
}

static VOID BuildLog(PEXT E)
{
    SB B;
    ULONG i;

    SbInit(&B, E->LogText, LOG_CAP);
    BuildMetaLog(E, &B);

    SbStr(&B, "stageA: done="); SbDec(&B, E->A_Done);
    SbStr(&B, " readfail="); SbDec(&B, E->A_ReadFail);
    SbStr(&B, " "); SbRv(&B, "qfprom", &E->Qfprom);
    SbStr(&B, " speedbin="); SbDec(&B, E->SpeedBin);
    SbStr(&B, " "); SbRv(&B, "cx_gdscr", &E->Cx);
    SbStr(&B, " pwr_on="); SbDec(&B, E->CxPwrOn);
    SbStr(&B, " sw_collapse="); SbDec(&B, E->CxSwCollapse);
    SbStr(&B, " cx_noresp="); SbDec(&B, E->CxNoResp); SbLine(&B);

    SbStr(&B, "smmu: ran="); SbDec(&B, E->SmmuRan);
    SbStr(&B, " noresp="); SbDec(&B, E->SmmuNoResp);
    SbStr(&B, " valid="); SbDec(&B, E->SmmuValid);
    SbStr(&B, " ahb_ok="); SbDec(&B, E->AhbGateOk);
    SbStr(&B, " ahb_en="); SbDec(&B, E->AhbEnable);
    SbStr(&B, " ahb_clk_off="); SbDec(&B, E->AhbClkOff);
    SbStr(&B, " "); SbRv(&B, "gpu_cc_ahb", &E->AhbClk);
    SbStr(&B, " "); SbRv(&B, "scr0", &E->Scr0);
    for (i = 0; i < 4; i++) {
        SbStr(&B, " id"); SbDec(&B, i); SbStr(&B, "=");
        if (E->Id[i].Read) { SbStr(&B, "0x"); SbHex(&B, E->Id[i].V, 8); }
        else SbStr(&B, "n/a");
    }
    SbLine(&B);

    if (E->SmmuGateReason == R_AHB_OFF) {
        SbStr(&B, "gate closed: gpu_cc_ahb clock off\r\n");
    } else if (E->Cx.Read || E->CxNoResp) {
        if (E->CxNoResp) {
            SbStr(&B, "gate closed: smmu cx_noresp\r\n");
        } else if (!E->CxOn) {
            SbStr(&B, "gate closed: smmu cx_off (cx_gdscr.bit31=0)\r\n");
        }
    }

    SbStr(&B, "stageB: cfg="); SbDec(&B, E->B_Enabled);
    SbStr(&B, " ran="); SbDec(&B, E->B_Ran);
    SbStr(&B, " reason="); SbStr(&B, ReasonName(E->B_Reason)); SbLine(&B);
    if (E->B_Enabled && !E->B_Ran) {
        SbStr(&B, "gate closed: stageB ");
        SbStr(&B, ReasonName(E->B_Reason)); SbLine(&B);
    }
    if (E->B_Ran || E->C_GateRan || E->CxHw.Read || E->Gx.Read ||
        E->GxMisc.Read || E->GmuClk.Read || E->GxGmuClk.Read) {
        SbStr(&B, "gpucc: ");
        SbRv(&B, "cx_hwctrl", &E->CxHw);
        SbStr(&B, " "); SbRv(&B, "gx_gdscr", &E->Gx);
        SbStr(&B, " gx_pwr_on="); SbDec(&B, E->GxPwrOn);
        SbStr(&B, " "); SbRv(&B, "gx_misc", &E->GxMisc);
        SbStr(&B, " clamp="); SbDec(&B, E->GxClamp);
        SbStr(&B, " "); SbRv(&B, "gmu_cbcr", &E->GmuClk);
        SbStr(&B, " en="); SbDec(&B, E->GmuEnable);
        SbStr(&B, " clk_off="); SbDec(&B, E->GmuClkOff);
        SbStr(&B, " "); SbRv(&B, "gx_gmu_cbcr", &E->GxGmuClk);
        SbStr(&B, " gxclk_en="); SbDec(&B, E->GxGmuEnable);
        SbStr(&B, " gxclk_off="); SbDec(&B, E->GxGmuClkOff);
        SbStr(&B, " gx_ok="); SbDec(&B, E->GxGateOk);
        SbStr(&B, " gmu_ok="); SbDec(&B, E->GmuGateOk);
        SbStr(&B, " gxclk_ok="); SbDec(&B, E->GxGmuGateOk);
        SbStr(&B, " c_gate_ok="); SbDec(&B, E->C_GateOk); SbLine(&B);
    }

    SbStr(&B, "stageC: cfg="); SbDec(&B, E->C_Enabled);
    SbStr(&B, " gate_ran="); SbDec(&B, E->C_GateRan);
    SbStr(&B, " ran="); SbDec(&B, E->C_Ran);
    SbStr(&B, " reason="); SbStr(&B, ReasonName(E->C_Reason)); SbLine(&B);
    if (E->C_Enabled && !E->C_Ran) {
        SbStr(&B, "gate closed: stageC ");
        SbStr(&B, ReasonName(E->C_Reason)); SbLine(&B);
    }

    if (E->C_Ran || E->RsccStatus0.Read || E->RsccSeqBusy.Read ||
        E->Cm3Sysreset.Read || E->FwInit.Read || E->HfiStatus.Read ||
        E->RbbmStatus.Read || E->Secvid.Read || E->GbifHalt.Read ||
        E->CpSqeCntl.Read || E->SqeLo.Read || E->SqeHi.Read) {
        SbStr(&B, "rscc: ");
        SbRv(&B, "status0", &E->RsccStatus0);
        SbStr(&B, " "); SbRv(&B, "seq_busy", &E->RsccSeqBusy); SbLine(&B);

        SbStr(&B, "gmu: ");
        SbRv(&B, "cm3_sysreset", &E->Cm3Sysreset);
        SbStr(&B, " "); SbRv(&B, "fw_init_result", &E->FwInit);
        SbStr(&B, " fw_ok="); SbDec(&B, E->FwInitOk);
        SbStr(&B, " "); SbRv(&B, "hfi_ctrl_status", &E->HfiStatus);
        SbStr(&B, " hfi_ready="); SbDec(&B, E->HfiReady);
        SbStr(&B, " breadcrumb_pa=0x");
        SbHex(&B, PA_GMU_BREADCRUMB, 9);
        SbStr(&B, " breadcrumb=");
        if (E->Breadcrumb.Read) { SbStr(&B, "0x"); SbHex(&B, E->Breadcrumb.V, 8); }
        else SbStr(&B, "n/a");
        SbStr(&B, " breadcrumb_read="); SbDec(&B, E->BreadcrumbRead); SbLine(&B);

        SbStr(&B, "gpu: ");
        SbRv(&B, "rbbm_status", &E->RbbmStatus);
        SbStr(&B, " "); SbRv(&B, "secvid_trust_cntl", &E->Secvid);
        SbStr(&B, " "); SbRv(&B, "gbif_halt", &E->GbifHalt);
        SbStr(&B, " "); SbRv(&B, "cp_sqe_cntl", &E->CpSqeCntl);
        SbStr(&B, " sqe_base_lo=");
        if (E->SqeLo.Read) { SbStr(&B, "0x"); SbHex(&B, E->SqeLo.V, 8); }
        else SbStr(&B, "n/a");
        SbStr(&B, " sqe_base_hi=");
        if (E->SqeHi.Read) { SbStr(&B, "0x"); SbHex(&B, E->SqeHi.V, 8); }
        else SbStr(&B, "n/a");
        SbLine(&B);
    }

    BuildDLog(E, &B);

    SbStr(&B, "result: err=0x"); SbHex(&B, E->Err, 8);
    SbStr(&B, " guard_left="); SbDec(&B, E->GuardOn ? 1 : 0);
    SbStr(&B, " guard_stuck="); SbDec(&B, E->GuardStuck ? 1 : 0);
    SbStr(&B, " guard_read="); SbDec(&B, E->GuardRead);
    SbLine(&B);

    E->LogLen = B.Len;
}

static VOID BuildGuardLog(PEXT E)
{
    SB B;

    SbInit(&B, E->LogText, LOG_CAP);
    SbStr(&B, "# elishgpu guard=1 blocked: no MMIO reads "
              "(set Guard=0 to arm one snapshot)\r\n");
    BuildMetaLog(E, &B);
    SbStr(&B, "result: err=0x"); SbHex(&B, E->Err, 8); SbLine(&B);
    SbStr(&B, "guard_read="); SbDec(&B, E->GuardRead);
    SbStr(&B, " guard_value="); SbDec(&B, E->GuardValue);
    SbStr(&B, " (0=missing,1=ok,2=unreadable/wrong type; 2 means Guard=1)\r\n");
    E->LogLen = B.Len;
}

static VOID BuildVersionLog(PEXT E)
{
    SB B;

    SbInit(&B, E->LogText, LOG_CAP);
    SbStr(&B, "# elishgpu version mismatch: no MMIO reads; expected build "
              "26100 ubr 4343|4349\r\n");
    BuildMetaLog(E, &B);
    SbStr(&B, "result: err=0x"); SbHex(&B, E->Err, 8); SbLine(&B);
    E->LogLen = B.Len;
}

static VOID BuildSkipLog(PEXT E)
{
    SB B;

    SbInit(&B, E->LogText, LOG_CAP);
    SbStr(&B, "# elishgpu snapshot skipped: OneShot=0 and Snap=0; "
              "no MMIO reads\r\n");
    BuildMetaLog(E, &B);
    E->LogLen = B.Len;
}

static VOID BuildArmLog(PEXT E)
{
    SB B;

    SbInit(&B, E->LogText, LOG_CAP);
    SbStr(&B, "# elishgpu cannot arm Guard=1: no MMIO reads\r\n");
    BuildMetaLog(E, &B);
    SbStr(&B, "result: err=0x"); SbHex(&B, E->Err, 8); SbLine(&B);
    E->LogLen = B.Len;
}

static VOID WriteMeta(PEXT E)
{
    ULONG Partial = 0;

    if (!E->SnapKey) return;
    if ((E->B_Enabled && !E->B_Ran) || (E->C_Enabled && !E->C_Ran) ||
        (E->D_Enabled && !E->D_Ran))
        Partial = 1;

    WQ(E->SnapKey, L"Snap_T", (ULONG64)E->Time.QuadPart);
    WD(E->SnapKey, L"Snap_Valid", E->A_Done ? 1 : 0);
    WD(E->SnapKey, L"Snap_Partial", Partial);
    WD(E->SnapKey, L"Snap_StageA", E->A_Done);
    WD(E->SnapKey, L"Snap_StageB", E->B_Ran);
    WD(E->SnapKey, L"Snap_StageC", E->C_Ran);
    WD(E->SnapKey, L"Snap_StageD", E->D_Ran);
    WD(E->SnapKey, L"StageD_GateRan", E->D_GateRan);
    WD(E->SnapKey, L"StageB_Ran", E->B_Ran);
    WD(E->SnapKey, L"StageB_Reason", E->B_Reason);
    WD(E->SnapKey, L"StageC_GateRan", E->C_GateRan);
    WD(E->SnapKey, L"StageC_Ran", E->C_Ran);
    WD(E->SnapKey, L"StageC_Reason", E->C_Reason);
    WD(E->SnapKey, L"Snap_B_Reason", E->B_Reason);
    WD(E->SnapKey, L"Snap_C_Reason", E->C_Reason);
    WD(E->SnapKey, L"StageD_Ran", E->D_Ran);
    WD(E->SnapKey, L"StageD_Reason", E->D_Reason);
    WD(E->SnapKey, L"Snap_D_Reason", E->D_Reason);
    WD(E->SnapKey, L"Snap_GuardLeft", E->GuardOn ? 1 : 0);
    WD(E->SnapKey, L"Snap_GuardStuck", E->GuardStuck ? 1 : 0);
    WD(E->SnapKey, L"Snap_GuardRead", E->GuardRead);
    WD(E->SnapKey, L"Snap_GuardValue", E->GuardValue);
    WD(E->SnapKey, L"Snap_SmmuGateReason", E->SmmuGateReason);
    WD(E->SnapKey, L"Snap_AhbGateOk", E->AhbGateOk);
    WD(E->SnapKey, L"Snap_GxGmuGateOk", E->GxGmuGateOk);
    WD(E->SnapKey, L"Snap_OneShot", E->OneShot);
    WD(E->SnapKey, L"Snap_Requested", E->SnapReq);
    WD(E->SnapKey, L"Snap_Skipped", 0);
    WD(E->SnapKey, L"Snap_GuardBlocked", 0);
    WD(E->SnapKey, L"Snap_DriverVer", 0x00010000UL);
    WD(E->SnapKey, L"Snap_StageB_Cfg", E->B_Enabled);
    WD(E->SnapKey, L"Snap_StageC_Cfg", E->C_Enabled);
    WD(E->SnapKey, L"Snap_StageD_Cfg", E->D_Enabled);
    WD(E->SnapKey, L"Snap_Err", E->Err);
}

/* ===================== Start / Stop ================================== */

static NTSTATUS Start(PEXT E)
{
    NTSTATUS St;
    ULONG Guard = 0, OneShot = 1, Snap = 0, CfgB = 0, CfgC = 0, CfgD = 0;
    REGVALUE_RESULT Gv;

    /*
     * A device can be stopped and restarted (pnputil /restart-device), so a
     * second Start must not see stale RV Read flags or stage results.  The
     * handles/objects before Err stay; every snapshot field after it is reset.
     */
    FreeLog(E);
    RtlZeroMemory(&E->Err, sizeof(*E) - FIELD_OFFSET(EXT, Err));
    E->Err = ERR_NONE;
    E->GuardOn = FALSE;
    E->GuardStuck = FALSE;
    E->Started = FALSE;
    E->A_Done = 0;
    E->LogLen = 0;
    E->LogErr = 0;

    St = OpenReg(E);
    if (!NT_SUCCESS(St)) return St;

    St = CreateSnap(E);
    if (!NT_SUCCESS(St)) {
        WD(E->RegKey, L"Gpu_Err", ERR_REG);
        CloseReg(E);
        return St;
    }

    E->LogText = (char *)ExAllocatePool2(POOL_FLAG_PAGED, LOG_CAP,
                                         ELISHGPU_TAG);
    if (!E->LogText) {
        WD(E->SnapKey, L"Snap_Err", ERR_POOL);
        WD(E->RegKey, L"Gpu_Err", ERR_POOL);
        CloseReg(E);
        return STATUS_INSUFFICIENT_RESOURCES;
    }

    KeQuerySystemTime(&E->Time);

    /* ---- version gate: no MMIO before this passes ---- */
    ReadVersion(E);
    WD(E->SnapKey, L"Snap_Build", E->Build);
    WD(E->SnapKey, L"Snap_Ubr", E->Ubr);
    WD(E->SnapKey, L"Snap_VersionOk", E->VersionOk ? 1 : 0);
    WD(E->SnapKey, L"Snap_DriverVer", 0x00010000UL);
    if (!E->VersionOk) {
        MarkErr(E, ERR_VERSION);
        WD(E->SnapKey, L"Snap_Valid", 0);
        WD(E->SnapKey, L"Snap_GuardBlocked", 0);
        WD(E->SnapKey, L"Snap_Skipped", 0);
        WD(E->SnapKey, L"Snap_Err", E->Err);
        WD(E->RegKey, L"Gpu_Err", E->Err);
        BuildVersionLog(E);
        (void)LogAppend(E);
        FreeLog(E);
        CloseReg(E);
        return STATUS_REVISION_MISMATCH;
    }

    /* Config is read before Guard so a guard-blocked log shows real cfg. */
    (void)RegGetDword(E->RegKey, L"OneShot", &OneShot);
    (void)RegGetDword(E->RegKey, L"Snap", &Snap);
    (void)RegGetDword(E->RegKey, L"StageB", &CfgB);
    (void)RegGetDword(E->RegKey, L"StageC", &CfgC);
    CfgD = ReadStageD(E);

    E->OneShot = OneShot ? 1 : 0;
    E->SnapReq = Snap ? 1 : 0;
    E->B_Enabled = CfgB ? 1 : 0;
    E->C_Enabled = CfgC ? 1 : 0;
    E->D_Enabled = CfgD ? 1 : 0;

    WD(E->SnapKey, L"Snap_OneShot", E->OneShot);
    WD(E->SnapKey, L"Snap_Requested", E->SnapReq);
    WD(E->SnapKey, L"Snap_StageB_Cfg", E->B_Enabled);
    WD(E->SnapKey, L"Snap_StageC_Cfg", E->C_Enabled);
    WD(E->SnapKey, L"Snap_StageD_Cfg", E->D_Enabled);

    /*
     * ---- Guard: a previous first read may have died ----
     * Round-2 P3: only a genuinely absent value means "not armed".  Any
     * unreadable value, wrong type or truncated data is treated as Guard=1:
     * fail closed, do not touch MMIO.
     */
    Gv = RegGetDwordEx(E->RegKey, L"Guard", &Guard);
    E->GuardRead = (Gv == REGVALUE_OK) ? 1 : (Gv == REGVALUE_MISSING ? 0 : 2);
    E->GuardValue = (Gv == REGVALUE_OK) ? Guard : 0;
    WD(E->SnapKey, L"Snap_GuardRead", E->GuardRead);
    WD(E->SnapKey, L"Snap_GuardValue", E->GuardValue);
    if (Gv == REGVALUE_BAD || (Gv == REGVALUE_OK && Guard != 0)) {
        MarkErr(E, ERR_GUARD);
        WD(E->SnapKey, L"Snap_GuardBlocked", 1);
        WD(E->SnapKey, L"Snap_Valid", 0);
        WD(E->SnapKey, L"Snap_Err", E->Err);
        WD(E->RegKey, L"Gpu_Err", E->Err);
        BuildGuardLog(E);
        (void)LogAppend(E);
        FreeLog(E);
        CloseReg(E);
        return STATUS_DEVICE_CONFIGURATION_ERROR;
    }
    WD(E->SnapKey, L"Snap_GuardBlocked", 0);

    if (!E->OneShot && !E->SnapReq) {
        WD(E->SnapKey, L"Snap_Skipped", 1);
        WD(E->SnapKey, L"Snap_Valid", 0);
        WD(E->SnapKey, L"Snap_Err", 0);
        BuildSkipLog(E);
        (void)LogAppend(E);
        FreeLog(E);
        CloseReg(E);
        return STATUS_SUCCESS;
    }
    WD(E->SnapKey, L"Snap_Skipped", 0);

    /* ---- arm before the first MMIO read ---- */
    St = Arm(E);
    if (!NT_SUCCESS(St)) {
        MarkErr(E, ERR_GUARD_SET);
        WD(E->SnapKey, L"Snap_Valid", 0);
        WD(E->SnapKey, L"Snap_Err", E->Err);
        WD(E->RegKey, L"Gpu_Err", E->Err);
        BuildArmLog(E);
        (void)LogAppend(E);
        FreeLog(E);
        CloseReg(E);
        return STATUS_DEVICE_CONFIGURATION_ERROR;
    }

    StageA(E);
    if (E->A_Done) {
        if (!NT_SUCCESS(Disarm(E))) MarkErr(E, ERR_GUARD_SET);
    } else {
        E->GuardStuck = TRUE;
    }

    if (E->A_Done && !E->GuardStuck) {
        StageB(E);
        StageC(E);
    }

    /* Stage D is display-only: it has its own GDSC gate and does not require
       the GPU CX domain, but it must not run while the global Guard is stuck. */
    StageD(E);

    /* Stages skipped because A failed must still report a reason. */
    if (!E->B_Ran && E->B_Reason == R_NONE)
        E->B_Reason = E->B_Enabled ? R_AFAIL : R_DISABLED;
    if (!E->C_Ran && E->C_Reason == R_NONE)
        E->C_Reason = E->C_Enabled ? R_AFAIL : R_DISABLED;
    if (!E->D_Ran && E->D_Reason == R_NONE)
        E->D_Reason = R_AFAIL;

    if (E->SnapReq) WD(E->RegKey, L"Snap", 0);   /* consumed, no flush */

    WD(E->SnapKey, L"Snap_GuardLeft", E->GuardOn ? 1 : 0);
    WD(E->SnapKey, L"Snap_GuardStuck", E->GuardStuck ? 1 : 0);

    WriteMeta(E);
    BuildLog(E);
    if (!LogAppend(E)) MarkErr(E, ERR_LOG);

    WD(E->SnapKey, L"Snap_Err", E->Err);
    WD(E->RegKey, L"Gpu_Err", E->Err);
    WB(E->SnapKey, L"Snap_Log", E->LogText, E->LogLen);

    E->Started = TRUE;
    FreeLog(E);
    CloseReg(E);
    return STATUS_SUCCESS;
}

static VOID Stop(PEXT E)
{
    E->Started = FALSE;
    FreeLog(E);
    if (E->GuardOn && !E->GuardStuck) {
        if (NT_SUCCESS(GuardSet(E, 0))) E->GuardOn = FALSE;
    }
    CloseReg(E);
}

/* ===================== WDM plumbing ================================== */

static DRIVER_ADD_DEVICE AddDevice;
static DRIVER_UNLOAD Unload;
static DRIVER_DISPATCH DispPnp, DispPower, DispIoctl, DispCreateClose, DispPass;

static NTSTATUS AddDevice(PDRIVER_OBJECT Drv, PDEVICE_OBJECT Pdo)
{
    PDEVICE_OBJECT Dev;
    PEXT E;
    NTSTATUS St;

    St = IoCreateDevice(Drv, (ULONG)sizeof(EXT), NULL, FILE_DEVICE_UNKNOWN,
                        FILE_DEVICE_SECURE_OPEN, FALSE, &Dev);
    if (!NT_SUCCESS(St)) return St;

    E = (PEXT)Dev->DeviceExtension;
    RtlZeroMemory(E, sizeof(*E));
    E->Self = Dev;
    E->Pdo = Pdo;

    E->Lower = IoAttachDeviceToDeviceStack(Dev, Pdo);
    if (!E->Lower) {
        IoDeleteDevice(Dev);
        return STATUS_NO_SUCH_DEVICE;
    }

    Dev->Flags |= DO_BUFFERED_IO | DO_POWER_PAGABLE;
    Dev->Flags &= ~DO_DEVICE_INITIALIZING;
    return STATUS_SUCCESS;
}

static NTSTATUS Complete(PIRP Irp, NTSTATUS St)
{
    Irp->IoStatus.Status = St;
    IoCompleteRequest(Irp, IO_NO_INCREMENT);
    return St;
}

static NTSTATUS DispPnp(PDEVICE_OBJECT Dev, PIRP Irp)
{
    PEXT E = (PEXT)Dev->DeviceExtension;
    PIO_STACK_LOCATION Sp = IoGetCurrentIrpStackLocation(Irp);
    NTSTATUS St;

    switch (Sp->MinorFunction) {
    case IRP_MN_START_DEVICE:
        St = IoForwardIrpSynchronously(E->Lower, Irp) ?
             Irp->IoStatus.Status : STATUS_UNSUCCESSFUL;
        if (NT_SUCCESS(St)) St = Start(E);
        return Complete(Irp, St);

    case IRP_MN_SURPRISE_REMOVAL:
    case IRP_MN_STOP_DEVICE:
        Stop(E);
        Irp->IoStatus.Status = STATUS_SUCCESS;
        break;

    case IRP_MN_REMOVE_DEVICE:
        Stop(E);
        Irp->IoStatus.Status = STATUS_SUCCESS;
        IoSkipCurrentIrpStackLocation(Irp);
        St = IoCallDriver(E->Lower, Irp);
        IoDetachDevice(E->Lower);
        IoDeleteDevice(Dev);
        return St;

    case IRP_MN_QUERY_STOP_DEVICE:
    case IRP_MN_QUERY_REMOVE_DEVICE:
    case IRP_MN_CANCEL_STOP_DEVICE:
    case IRP_MN_CANCEL_REMOVE_DEVICE:
        Irp->IoStatus.Status = STATUS_SUCCESS;
        break;

    default:
        break;
    }

    IoSkipCurrentIrpStackLocation(Irp);
    return IoCallDriver(E->Lower, Irp);
}

static NTSTATUS DispPower(PDEVICE_OBJECT Dev, PIRP Irp)
{
    PEXT E = (PEXT)Dev->DeviceExtension;
    UNREFERENCED_PARAMETER(Dev);
    PoStartNextPowerIrp(Irp);
    IoSkipCurrentIrpStackLocation(Irp);
    return PoCallDriver(E->Lower, Irp);
}

static NTSTATUS DispPass(PDEVICE_OBJECT Dev, PIRP Irp)
{
    PEXT E = (PEXT)Dev->DeviceExtension;
    UNREFERENCED_PARAMETER(Dev);
    IoSkipCurrentIrpStackLocation(Irp);
    return IoCallDriver(E->Lower, Irp);
}

static NTSTATUS DispIoctl(PDEVICE_OBJECT Dev, PIRP Irp)
{
    UNREFERENCED_PARAMETER(Dev);
    /* No IOCTL in v1: exactly one snapshot per Start, no on-demand re-read. */
    return Complete(Irp, STATUS_INVALID_DEVICE_REQUEST);
}

static NTSTATUS DispCreateClose(PDEVICE_OBJECT Dev, PIRP Irp)
{
    UNREFERENCED_PARAMETER(Dev);
    Irp->IoStatus.Information = 0;
    return Complete(Irp, STATUS_SUCCESS);
}

static VOID Unload(PDRIVER_OBJECT Drv)
{
    UNREFERENCED_PARAMETER(Drv);
    if (gReg.Buffer) ExFreePoolWithTag(gReg.Buffer, ELISHGPU_TAG);
    gReg.Buffer = NULL;
    gReg.Length = 0;
    gReg.MaximumLength = 0;
}

NTSTATUS DriverEntry(PDRIVER_OBJECT Drv, PUNICODE_STRING Reg)
{
    if (!Reg || !Reg->Buffer) return STATUS_INVALID_PARAMETER;
    if (Reg->Length > 0xFFFE - sizeof(WCHAR)) return STATUS_INVALID_PARAMETER;

    gReg.MaximumLength = (USHORT)(Reg->Length + sizeof(WCHAR));
    gReg.Buffer = (PWCH)ExAllocatePool2(POOL_FLAG_PAGED, gReg.MaximumLength,
                                        ELISHGPU_TAG);
    if (gReg.Buffer) {
        RtlCopyUnicodeString(&gReg, Reg);
        gReg.Buffer[Reg->Length / sizeof(WCHAR)] = 0;
    }

    Drv->DriverExtension->AddDevice = AddDevice;
    Drv->DriverUnload = Unload;
    Drv->MajorFunction[IRP_MJ_PNP] = DispPnp;
    Drv->MajorFunction[IRP_MJ_POWER] = DispPower;
    Drv->MajorFunction[IRP_MJ_DEVICE_CONTROL] = DispIoctl;
    Drv->MajorFunction[IRP_MJ_SYSTEM_CONTROL] = DispPass;
    Drv->MajorFunction[IRP_MJ_CREATE] = DispCreateClose;
    Drv->MajorFunction[IRP_MJ_CLOSE] = DispCreateClose;
    return STATUS_SUCCESS;
}
