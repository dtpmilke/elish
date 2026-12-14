/*
 * cs35l41_regs.h -- CS35L41 (REVID B2) register map and init sequences
 *                   for the Xiaomi Pad 5 Pro (elish, SM8250) KMDF driver.
 *
 * Sources (see CS35L41_INIT.md for the full reasoning):
 *   [K81]  LineageOS/android_kernel_xiaomi_sm8250, branch lineage-22.2,
 *          techpack/audio/asoc/codecs/cs35l41_k81/ (built for ELISH/ENUMA/DAGU)
 *          -> local copy: ref/xiaomi-k81/
 *   [KONA] same tree, techpack/audio/asoc/kona.c (TDM slots/clock for ELISH)
 *   [ML]   torvalds/linux master: sound/soc/codecs/cs35l41-lib.c, cs35l41.c,
 *          include/sound/cs35l41.h -> local copy: ref/mainline/
 *   [DT]   /Volumes/elishbuild/share/elish.dts (cs35l41@40..43 nodes)
 *   [MIX]  elish-fw/audio/aud/mixer_paths_overlay_static.xml, mixer_paths.xml
 *
 * Tags used in comments:
 *   [K81]/[ML]/[DT]/[MIX]/[KONA]  verified against that source
 *   [ASSUMPTION]                  not verified by a source, check before use
 *
 * Bus protocol (verified [K81] cs35l41-i2c.c regmap config):
 *   I2C, 32-bit register address (big endian), 32-bit value (big endian),
 *   register stride 4. Bulk transfers auto-increment the address.
 *
 * The header is plain C (no kernel deps) so it can be included by a KMDF
 * driver and also syntax-checked on a host compiler.
 */
#ifndef CS35L41_REGS_H
#define CS35L41_REGS_H

#if defined(_KERNEL_MODE) || defined(_NTDDK_) || defined(_WDMDDK_)
typedef unsigned long  CS_U32;   /* ULONG is 32-bit on Windows */
typedef unsigned short CS_U16;
typedef unsigned char  CS_U8;
#else
#include <stdint.h>
typedef uint32_t CS_U32;
typedef uint16_t CS_U16;
typedef uint8_t  CS_U8;
#endif

/* ------------------------------------------------------------------------ */
/* Identification                                                           */
/* ------------------------------------------------------------------------ */
#define CS35L41_CHIP_ID            0x00035A40u /* DEVID, even MTLREVID      */
#define CS35L41R_CHIP_ID           0x00035B40u /* DEVID, odd MTLREVID       */
#define CS35L41LV_CHIP_ID          0x00035A41u /* DEVID_OTP of the LV part  */
#define CS35L41_REVID_A0           0xA0u
#define CS35L41_REVID_B0           0xB0u
#define CS35L41_REVID_B2           0xB2u       /* elish: all 8 amps          */
#define CS35L41_MTLREVID_MASK      0x0Fu

/* ------------------------------------------------------------------------ */
/* Registers [K81 cs35l41.h] (identical in [ML])                            */
/* ------------------------------------------------------------------------ */
#define CS35L41_DEVID              0x00000000u
#define CS35L41_REVID              0x00000004u
#define CS35L41_FABID              0x00000008u
#define CS35L41_RELID              0x0000000Cu
#define CS35L41_OTPID              0x00000010u
#define CS35L41_SFT_RESET          0x00000020u
#define CS35L41_TEST_KEY_CTL       0x00000040u
#define CS35L41_USER_KEY_CTL       0x00000044u
#define CS35L41_OTP_MEM0           0x00000400u
#define CS35L41_OTP_MEM31          0x0000047Cu
#define CS35L41_OTP_SIZE_WORDS     32u
#define CS35L41_PWR_CTRL1          0x00002014u
#define CS35L41_PWR_CTRL2          0x00002018u
#define CS35L41_PWR_CTRL3          0x0000201Cu
#define CS35L41_CTRL_OVRRIDE       0x00002020u
#define CS35L41_AMP_OUT_MUTE       0x00002024u
#define CS35L41_PROTECT_REL_ERR_IGN 0x00002034u
#define CS35L41_TEST_2084          0x00002084u /* pup/pdn patch, test-key   */
#define CS35L41_GPIO_PAD_CONTROL   0x0000242Cu
#define CS35L41_JTAG_CONTROL       0x00002438u
#define CS35L41_DEVID_OTP          0x00002850u
#define CS35L41_PWRMGT_CTL         0x00002900u
#define CS35L41_WAKESRC_CTL        0x00002904u
#define CS35L41_PWRMGT_STS         0x00002908u
#define CS35L41_PLL_CLK_CTRL       0x00002C04u
#define CS35L41_DSP_CLK_CTRL       0x00002C08u
#define CS35L41_GLOBAL_CLK_CTRL    0x00002C0Cu
#define CS35L41_DATA_FS_SEL        0x00002C10u
#define CS35L41_TST_FS_MON0        0x00002D10u
#define CS35L41_MDSYNC_EN          0x00003400u
#define CS35L41_BSTCVRT_VCTRL1     0x00003800u
#define CS35L41_BSTCVRT_VCTRL2     0x00003804u
#define CS35L41_BSTCVRT_PEAK_CUR   0x00003808u
#define CS35L41_BSTCVRT_SFT_RAMP   0x0000380Cu
#define CS35L41_BSTCVRT_COEFF      0x00003810u
#define CS35L41_BSTCVRT_SLOPE_LBST 0x00003814u
#define CS35L41_BSTCVRT_SW_FREQ    0x00003818u
#define CS35L41_BSTCVRT_DCM_CTRL   0x0000381Cu
#define CS35L41_BSTCVRT_DCM_MODE_FORCE 0x00003820u
#define CS35L41_BSTCVRT_OVERVOLT_CTRL  0x00003830u
#define CS35L41_VI_VOL_POL         0x00004000u
#define CS35L41_VIMON_SPKMON_RESYNC 0x00004100u
#define CS35L41_DTEMP_WARN_THLD    0x00004220u
#define CS35L41_DTEMP_CFG          0x00004224u
#define CS35L41_DTEMP_EN           0x00004308u
#define CS35L41_ERRATA_4310        0x00004310u /* written 0 by errata       */
#define CS35L41_VPVBST_FS_SEL      0x00004400u
#define CS35L41_SP_ENABLES         0x00004800u
#define CS35L41_SP_RATE_CTRL       0x00004804u
#define CS35L41_SP_FORMAT          0x00004808u
#define CS35L41_SP_HIZ_CTRL        0x0000480Cu
#define CS35L41_SP_FRAME_TX_SLOT   0x00004810u
#define CS35L41_SP_FRAME_RX_SLOT   0x00004820u
#define CS35L41_SP_TX_WL           0x00004830u
#define CS35L41_SP_RX_WL           0x00004840u
#define CS35L41_ASP_CONTROL4       0x00004854u
#define CS35L41_DAC_PCM1_SRC       0x00004C00u
#define CS35L41_ASP_TX1_SRC        0x00004C20u
#define CS35L41_ASP_TX2_SRC        0x00004C24u
#define CS35L41_ASP_TX3_SRC        0x00004C28u
#define CS35L41_ASP_TX4_SRC        0x00004C2Cu
#define CS35L41_DSP1_RX1_SRC       0x00004C40u
#define CS35L41_DSP1_RX2_SRC       0x00004C44u
#define CS35L41_DSP1_RX3_SRC       0x00004C48u
#define CS35L41_DSP1_RX4_SRC       0x00004C4Cu
#define CS35L41_DSP1_RX5_SRC       0x00004C50u
#define CS35L41_DSP1_RX6_SRC       0x00004C54u
#define CS35L41_DSP1_RX7_SRC       0x00004C58u
#define CS35L41_DSP1_RX8_SRC       0x00004C5Cu
#define CS35L41_NGATE1_SRC         0x00004C60u
#define CS35L41_NGATE2_SRC         0x00004C64u
#define CS35L41_AMP_DIG_VOL_CTRL   0x00006000u
#define CS35L41_VPBR_CFG           0x00006404u
#define CS35L41_VBBR_CFG           0x00006408u
#define CS35L41_VPBR_STATUS        0x0000640Cu
#define CS35L41_VBBR_STATUS        0x00006410u
#define CS35L41_OVERTEMP_CFG       0x00006414u
#define CS35L41_AMP_ERR_VOL        0x00006418u
#define CS35L41_CLASSH_CFG         0x00006800u
#define CS35L41_WKFET_CFG          0x00006804u
#define CS35L41_NG_CFG             0x00006808u
#define CS35L41_AMP_GAIN_CTRL      0x00006C04u
#define CS35L41_DAC_MSM_CFG        0x00007400u
#define CS35L41_IRQ1_CFG           0x00010000u
#define CS35L41_IRQ1_STATUS        0x00010004u
#define CS35L41_IRQ1_STATUS1       0x00010010u
#define CS35L41_IRQ1_STATUS2       0x00010014u
#define CS35L41_IRQ1_STATUS3       0x00010018u
#define CS35L41_IRQ1_STATUS4       0x0001001Cu
#define CS35L41_IRQ1_RAW_STATUS1   0x00010090u
#define CS35L41_IRQ1_RAW_STATUS2   0x00010094u
#define CS35L41_IRQ1_RAW_STATUS3   0x00010098u
#define CS35L41_IRQ1_RAW_STATUS4   0x0001009Cu
#define CS35L41_IRQ1_MASK1         0x00010110u
#define CS35L41_IRQ1_MASK2         0x00010114u
#define CS35L41_IRQ1_MASK3         0x00010118u
#define CS35L41_IRQ1_MASK4         0x0001011Cu
#define CS35L41_IRQ1_DB3           0x00010318u
#define CS35L41_IRQ2_STATUS1       0x00010810u
#define CS35L41_IRQ2_STATUS2       0x00010814u
#define CS35L41_IRQ2_MASK2         0x00010914u
#define CS35L41_IRQ2_DB3           0x00010B18u
#define CS35L41_GPIO_STATUS1       0x00011000u
#define CS35L41_GPIO1_CTRL1        0x00011008u
#define CS35L41_GPIO2_CTRL1        0x0001100Cu
#define CS35L41_MIXER_NGATE_CFG    0x00012000u
#define CS35L41_MIXER_NGATE_CH1_CFG 0x00012004u
#define CS35L41_MIXER_NGATE_CH2_CFG 0x00012008u
#define CS35L41_DSP_MBOX_1         0x00013000u
#define CS35L41_DSP_MBOX_2         0x00013004u /* CSPL mailbox status        */
#define CS35L41_DSP_VIRT1_MBOX_1   0x00013020u /* CSPL mailbox cmd (driver)  */
#define CS35L41_DSP_VIRT2_MBOX_1   0x00013040u
#define CS35L41_CLOCK_DETECT_1     0x00014000u
#define CS35L41_DIE_STS1           0x00017040u
#define CS35L41_DIE_STS2           0x00017044u
#define CS35L41_TEMP_CAL1          0x00017048u
#define CS35L41_TEMP_CAL2          0x0001704Cu
#define CS35L41_OTP_TRIM_30        0x00007418u

/* DSP (HALO core) */
#define CS35L41_DSP1_XMEM_PACK_0      0x02000000u
#define CS35L41_DSP1_XMEM_UNPACK32_0  0x02400000u
#define CS35L41_DSP1_XMEM_UNPACK24_0  0x02800000u
#define CS35L41_DSP1_YMEM_PACK_0      0x02C00000u
#define CS35L41_DSP1_YMEM_UNPACK32_0  0x03000000u
#define CS35L41_DSP1_YMEM_UNPACK24_0  0x03400000u
#define CS35L41_DSP1_PMEM_0           0x03800000u
#define CS35L41_DSP1_SYS_ID           0x025E0000u
#define CS35L41_DSP1_CTRL_BASE        0x02B80000u
#define CS35L41_DSP1_CORE_SOFT_RESET  0x02B80010u
#define CS35L41_DSP1_RX1_RATE         0x02B80080u /* RXn = base + 8*(n-1)    */
#define CS35L41_DSP1_TX1_RATE         0x02B80280u /* TXn = base + 8*(n-1)    */
#define CS35L41_DSP1_SCRATCH1         0x02B805C0u
#define CS35L41_DSP1_CCM_CORE_CTRL    0x02BC1000u /* bit0 HALO_CORE_EN        */
#define CS35L41_DSP1_XM_ACCEL_PL0_PRI 0x02BC2020u
#define CS35L41_DSP1_YM_ACCEL_PL0_PRI 0x02BC20E0u
#define CS35L41_DSP1_MPU_XM_ACCESS0   0x02BC3000u
#define CS35L41_DSP1_MPU_LOCK_CONFIG  0x02BC3140u
#define CS35L41_DSP1_WDT_CONTROL      0x02BC7000u

/* ------------------------------------------------------------------------ */
/* Bit fields                                                               */
/* ------------------------------------------------------------------------ */
/* PWR_CTRL1 */
#define CS35L41_GLOBAL_EN            0x00000001u
/* PWR_CTRL2 [K81 DAPM widgets] */
#define CS35L41_AMP_EN               0x00000001u /* bit0                     */
#define CS35L41_BST_EN_MASK          0x00000030u /* bits5:4                  */
#define CS35L41_BST_EN_SHIFT         4
#define CS35L41_BST_DIS_FET_OFF      0u          /* [ML]                     */
#define CS35L41_BST_DIS_FET_ON       1u          /* [ASSUMPTION] bypass VBST~VP */
#define CS35L41_BST_EN_DEFAULT       2u          /* [K81][ML] boost enabled  */
#define CS35L41_VPMON_EN             0x00000100u /* bit8                     */
#define CS35L41_VBSTMON_EN           0x00000200u /* bit9                     */
#define CS35L41_TEMPMON_EN           0x00000400u /* bit10                    */
#define CS35L41_VMON_EN              0x00001000u /* bit12                    */
#define CS35L41_IMON_EN              0x00002000u /* bit13                    */
/* PWR_CTRL3 */
#define CS35L41_CLASSH_EN            0x00000010u /* bit4  ("CLASS H" widget) */
#define CS35L41_SYNC_EN              0x00000100u /* bit8  [ML] MDSYNC        */
#define CS35L41_DRE_EN               0x00100000u /* bit20 ("DRE Switch")     */

/* GPIO */
#define CS35L41_GPIO_DIR_MASK        0x80000000u /* GPIOx_CTRL1: 1=input     */
#define CS35L41_GPIO_POL_MASK        0x00001000u
#define CS35L41_GPIO1_CTRL_MASK      0x00030000u /* GPIO_PAD_CONTROL         */
#define CS35L41_GPIO1_CTRL_SHIFT     16
#define CS35L41_GPIO2_CTRL_MASK      0x07000000u
#define CS35L41_GPIO2_CTRL_SHIFT     24
#define CS35L41_GPIO2_INT_PP_LOW     4u          /* push-pull INTb, act. low */

/* PLL_CLK_CTRL */
#define CS35L41_PLL_CLK_SEL_MASK     0x00000007u
#define CS35L41_PLL_CLK_EN_MASK      0x00000010u
#define CS35L41_REFCLK_FREQ_MASK     0x000007E0u
#define CS35L41_REFCLK_FREQ_SHIFT    5
#define CS35L41_PLL_OPENLOOP_MASK    0x00000800u
#define CS35L41_PLL_FORCE_EN_MASK    0x00010000u
#define CS35L41_PLLSRC_SCLK          0u
#define CS35L41_PLLSRC_LRCLK         1u
#define CS35L41_PLLSRC_SELF          3u
#define CS35L41_PLLSRC_PDMCLK        4u
#define CS35L41_PLLSRC_MCLK          5u
#define CS35L41_REFCLK_12288000      0x33u       /* [K81] cs35l41_pll_sysclk */

/* GLOBAL_CLK_CTRL */
#define CS35L41_GLOBAL_FS_MASK       0x0000001Fu
#define CS35L41_GLOBAL_FS_48K        0x03u       /* [K81] cs35l41_fs_rates   */

/* SP_FORMAT */
#define CS35L41_LRCLK_MSTR_MASK      0x00000001u
#define CS35L41_LRCLK_FRC_MASK       0x00000002u
#define CS35L41_LRCLK_INV_MASK       0x00000004u
#define CS35L41_SCLK_MSTR_MASK       0x00000010u
#define CS35L41_SCLK_FRC_MASK        0x00000020u
#define CS35L41_SCLK_INV_MASK        0x00000040u
#define CS35L41_ASP_FMT_MASK         0x00000700u
#define CS35L41_ASP_FMT_SHIFT        8
#define CS35L41_ASP_FMT_DSP_A        0u          /* TDM, used on elish       */
#define CS35L41_ASP_FMT_I2S          2u
#define CS35L41_ASP_WIDTH_TX_MASK    0x00FF0000u
#define CS35L41_ASP_WIDTH_TX_SHIFT   16
#define CS35L41_ASP_WIDTH_RX_MASK    0xFF000000u
#define CS35L41_ASP_WIDTH_RX_SHIFT   24
/* SP_HIZ_CTRL */
#define CS35L41_ASP_DOUT_HIZ_MASK    0x00000003u
/* SP_FRAME_RX_SLOT / SP_FRAME_TX_SLOT */
#define CS35L41_ASP_RX1_SLOT_MASK    0x0000003Fu
#define CS35L41_ASP_RX2_SLOT_MASK    0x00003F00u
#define CS35L41_ASP_RX2_SLOT_SHIFT   8
#define CS35L41_ASP_TXn_SLOT_SHIFT(n) (8 * ((n) - 1)) /* n = 1..4, 6 bits   */
/* SP_RX_WL / SP_TX_WL */
#define CS35L41_ASP_WL_MASK          0x0000003Fu
/* SP_ENABLES */
#define CS35L41_ASP_TX1_EN           0x00000001u
#define CS35L41_ASP_TX2_EN           0x00000002u
#define CS35L41_ASP_TX3_EN           0x00000004u
#define CS35L41_ASP_TX4_EN           0x00000008u
#define CS35L41_ASP_RX1_EN           0x00010000u
#define CS35L41_ASP_RX2_EN           0x00020000u

/* Routing source codes (DAC_PCM1_SRC, ASP_TXn_SRC, DSP1_RXn_SRC) [K81] */
#define CS35L41_SRC_MASK             0x0000007Fu
#define CS35L41_INPUT_SRC_ZERO       0x00u
#define CS35L41_INPUT_SRC_ASPRX1     0x08u
#define CS35L41_INPUT_SRC_ASPRX2     0x09u
#define CS35L41_INPUT_SRC_VMON       0x18u
#define CS35L41_INPUT_SRC_IMON       0x19u
#define CS35L41_INPUT_SRC_CLASSH     0x21u
#define CS35L41_INPUT_SRC_VPMON      0x28u
#define CS35L41_INPUT_SRC_VBSTMON    0x29u
#define CS35L41_INPUT_DSP_TX1        0x32u
#define CS35L41_INPUT_DSP_TX2        0x33u
#define CS35L41_INPUT_SRC_TEMPMON    0x3Au
#define CS35L41_INPUT_SRC_RSVD       0x3Bu

/* AMP_DIG_VOL_CTRL */
#define CS35L41_AMP_SFT_RAMP_MASK    0x00000007u /* 0 Off,1 .5ms,2 1ms,3 2ms,4 4ms,5 8ms,6 15ms,7 30ms */
#define CS35L41_AMP_SFT_RAMP_4MS     4u          /* [MIX] "PCM Soft Ramp"=4ms */
#define CS35L41_AMP_PCM_VOL_MASK     0x00003FF8u /* 11-bit 2's compl., 0.125 dB/LSB */
#define CS35L41_AMP_PCM_VOL_SHIFT    3
#define CS35L41_AMP_PCM_VOL_MUTE     0x4CFu      /* [K81][ML]                 */
#define CS35L41_AMP_INV_PCM_MASK     0x00004000u
#define CS35L41_AMP_DIG_VOL_BIT15    0x00008000u /* reset=1, keep ([ASSUMPTION] HPF enable) */
/* code for dB*8 (0.125 dB steps): -816 (=-102 dB) .. +96 (=+12 dB) */
#define CS35L41_PCM_VOL_CODE(db_x8)  ((CS_U32)((db_x8) & 0x7FF))
#define CS35L41_DIG_VOL_REG(db_x8, ramp) \
	(CS35L41_AMP_DIG_VOL_BIT15 | (CS35L41_PCM_VOL_CODE(db_x8) << CS35L41_AMP_PCM_VOL_SHIFT) | ((ramp) & 7u))
#define CS35L41_DIG_VOL_MUTE_REG(ramp) \
	(CS35L41_AMP_DIG_VOL_BIT15 | (CS35L41_AMP_PCM_VOL_MUTE << CS35L41_AMP_PCM_VOL_SHIFT) | ((ramp) & 7u))

/* AMP_GAIN_CTRL: AMP_GAIN_PCM bits 9:5, 0..20 = 0.5 dB .. 20.5 dB [ML TLV] */
#define CS35L41_AMP_GAIN_PCM_MASK    0x000003E0u
#define CS35L41_AMP_GAIN_PCM_SHIFT   5
#define CS35L41_AMP_GAIN_PCM_MAX     20u
#define CS35L41_AMP_GAIN_ANDROID     18u         /* [MIX] = 18.5 dB, tuning json "amplifier_gain": 18.5 */
#define CS35L41_AMP_GAIN_ZC_MASK     0x00000400u

/* Boost */
#define CS35L41_BST_CTL_MASK         0x000000FFu /* VCTRL1                   */
#define CS35L41_BST_CTL_SEL_MASK     0x00000003u /* VCTRL2                   */
#define CS35L41_BST_CTL_SEL_REG      0u
#define CS35L41_BST_CTL_SEL_CLASSH   1u          /* reset value, Android     */
#define CS35L41_BST_CTL_LIM_EN       0x00000004u /* VCTRL2 bit2              */
/* BST_CTL code, 50 mV steps [K81 cs35l41.txt binding], 0x01=2.55 V .. 0xAA=11.0 V */
#define CS35L41_BST_CTL_CODE(mv)     ((CS_U32)((((mv) - 2550) / 50) + 1))
#define CS35L41_BST_IPK_MASK         0x0000007Fu
#define CS35L41_BST_IPK_CODE(ma)     ((CS_U32)((((ma) - 1600) / 50) + 0x10)) /* 1600..4500 mA */
#define CS35L41_BST_K1_MASK          0x000000FFu
#define CS35L41_BST_K2_MASK          0x0000FF00u
#define CS35L41_BST_SLOPE_MASK       0x0000FF00u
#define CS35L41_BST_LBST_VAL_MASK    0x00000003u

/* DTEMP_WARN_THLD: 0=105C 1=115C 2=125C(reset) 3=135C [K81 cs35l41.txt] */
#define CS35L41_TEMP_THLD_MASK       0x00000003u

/* NG_CFG (HW noise gate) */
#define CS35L41_HW_NG_SEL_MASK       0x00003F00u
#define CS35L41_HW_NG_DLY_MASK       0x00000070u
#define CS35L41_HW_NG_THLD_MASK      0x00000007u

/* IRQ1_STATUS1 */
#define CS35L41_AMP_SHORT_ERR        0x80000000u
#define CS35L41_PUP_DONE             0x01000000u
#define CS35L41_PDN_DONE             0x00800000u
#define CS35L41_TEMP_ERR             0x00020000u
#define CS35L41_TEMP_WARN            0x00008000u
#define CS35L41_BST_SHORT_ERR        0x00000100u
#define CS35L41_BST_DCM_UVP_ERR      0x00000080u
#define CS35L41_BST_OVP_ERR          0x00000040u
#define CS35L41_INT1_MASK_DEFAULT    0x7FFCFE3Fu /* [K81][ML] -> IRQ1_MASK1   */
#define CS35L41_INT1_ERR_MASK        (CS35L41_AMP_SHORT_ERR | CS35L41_TEMP_ERR | CS35L41_TEMP_WARN | \
                                      CS35L41_BST_SHORT_ERR | CS35L41_BST_DCM_UVP_ERR | CS35L41_BST_OVP_ERR)
/* IRQ1_STATUS2: CSPL mailbox ack from FW (bit 21) [K81] */
#define CS35L41_CSPL_MBOX_ACK        (1u << 21)
/* IRQ2_STATUS2/IRQ2_MASK2: driver->DSP mailbox irq (bit 20) [K81] */
#define CS35L41_CSPL_MBOX_DRV_IRQ    (1u << 20)
/* IRQ1_STATUS3 */
#define CS35L41_OTP_BOOT_ERR         0x80000000u
#define CS35L41_PLL_LOCK             0x00000002u /* [ML] INT3_PLL_LOCK         */
#define CS35L41_PLL_UNLOCK           0x00000010u /* [K81] value; [ASSUMPTION] lives in STATUS3 */
/* IRQ1_STATUS4 */
#define CS35L41_OTP_BOOT_DONE        0x00000002u

/* PROTECT_REL_ERR_IGN release bits [K81 irq handler] */
#define CS35L41_AMP_SHORT_ERR_RLS    0x02u
#define CS35L41_BST_SHORT_ERR_RLS    0x04u
#define CS35L41_BST_OVP_ERR_RLS      0x08u
#define CS35L41_BST_UVP_ERR_RLS      0x10u
#define CS35L41_TEMP_WARN_ERR_RLS    0x20u
#define CS35L41_TEMP_ERR_RLS         0x40u

/* CSPL mailbox (stage 2, DSP running) [K81] */
#define CS35L41_CSPL_MBOX_CMD_DRV    CS35L41_DSP_VIRT1_MBOX_1
#define CS35L41_CSPL_MBOX_STS        CS35L41_DSP_MBOX_2
enum cs35l41_cspl_mbox_cmd {
	CS35L41_MBOX_CMD_NONE = 0, CS35L41_MBOX_CMD_PAUSE = 1, CS35L41_MBOX_CMD_RESUME = 2,
	CS35L41_MBOX_CMD_REINIT = 3, CS35L41_MBOX_CMD_STOP_PRE_REINIT = 4,
	CS35L41_MBOX_CMD_HIBERNATE = 5, CS35L41_MBOX_CMD_OUT_OF_HIBERNATE = 6
};
enum cs35l41_cspl_mbox_sts {
	CS35L41_MBOX_STS_RUNNING = 0, CS35L41_MBOX_STS_PAUSED = 1,
	CS35L41_MBOX_STS_RDY_FOR_REINIT = 2, CS35L41_MBOX_STS_HIBERNATE = 3
};

/* ------------------------------------------------------------------------ */
/* Sequence element types                                                   */
/* ------------------------------------------------------------------------ */
typedef struct _CS35L41_REG_WRITE {      /* plain write, then optional delay */
	CS_U32 reg;
	CS_U32 val;
	CS_U32 delay_us;
} CS35L41_REG_WRITE;

typedef struct _CS35L41_REG_UPDATE {     /* read-modify-write: (old & ~mask) | (val & mask) */
	CS_U32 reg;
	CS_U32 mask;
	CS_U32 val;
} CS35L41_REG_UPDATE;

#define CS35L41_ARRAY_SIZE(a) (sizeof(a) / sizeof((a)[0]))

/* ------------------------------------------------------------------------ */
/* 1. Reset / boot timing [K81 cs35l41_probe]                               */
/* ------------------------------------------------------------------------ */
#define CS35L41_RESET_ASSERT_US          2100u /* RESET low >= 2.0-2.1 ms     */
#define CS35L41_RESET_RELEASE_WAIT_US    2100u /* after RESET high            */
#define CS35L41_OTP_BOOT_POLL_US         1100u /* poll IRQ1_STATUS4.OTP_BOOT_DONE */
#define CS35L41_OTP_BOOT_POLL_TRIES      100u
#define CS35L41_PUP_PDN_POLL_US          1000u /* [ML] poll PUP/PDN_DONE      */
#define CS35L41_PUP_PDN_POLL_TRIES       100u  /* [ML] 100 ms, [K81] PDN 100x1 ms */

/* ------------------------------------------------------------------------ */
/* 2. Errata for REVID B2                                                   */
/* ------------------------------------------------------------------------ */
/* [K81] cs35l41_revb2_errata_patch, verbatim, incl. test-key wrapping. */
static const CS35L41_REG_WRITE cs35l41_revb2_errata_k81[] = {
	{ CS35L41_TEST_KEY_CTL,          0x00005555u, 0 },
	{ CS35L41_TEST_KEY_CTL,          0x0000AAAAu, 0 },
	{ CS35L41_VIMON_SPKMON_RESYNC,   0x00000000u, 0 },
	{ CS35L41_ERRATA_4310,           0x00000000u, 0 },
	{ CS35L41_VPVBST_FS_SEL,         0x00000000u, 0 },
	{ CS35L41_BSTCVRT_DCM_CTRL,      0x00000051u, 0 },
	{ CS35L41_DSP1_YM_ACCEL_PL0_PRI, 0x00000000u, 0 },
	{ CS35L41_DSP1_XM_ACCEL_PL0_PRI, 0x00000000u, 0 },
	{ CS35L41_TEST_KEY_CTL,          0x0000CCCCu, 0 },
	{ CS35L41_TEST_KEY_CTL,          0x00003333u, 0 },
};

/* [ML] cs35l41_revb2_errata_patch has 4 extra entries (applied while the
 * test key is unlocked). They make the start state deterministic: the amp
 * output, analog gain and spare TX sources are forced off. Recommended. */
static const CS35L41_REG_WRITE cs35l41_revb2_errata_ml_extra[] = {
	{ CS35L41_PWR_CTRL2,             0x00000000u, 0 },
	{ CS35L41_AMP_GAIN_CTRL,         0x00000000u, 0 },
	{ CS35L41_ASP_TX3_SRC,           0x00000000u, 0 },
	{ CS35L41_ASP_TX4_SRC,           0x00000000u, 0 },
};

/* Test key (OTP unpack, TST_FS_MON0, pup/pdn patch) [K81][ML] */
static const CS35L41_REG_WRITE cs35l41_test_key_unlock[] = {
	{ CS35L41_TEST_KEY_CTL, 0x00000055u, 0 },
	{ CS35L41_TEST_KEY_CTL, 0x000000AAu, 0 },
};
static const CS35L41_REG_WRITE cs35l41_test_key_lock[] = {
	{ CS35L41_TEST_KEY_CTL, 0x000000CCu, 0 },
	{ CS35L41_TEST_KEY_CTL, 0x00000033u, 0 },
};

/* Power-up / power-down patch around GLOBAL_EN [K81][ML] */
static const CS35L41_REG_WRITE cs35l41_pup_patch[] = {
	{ CS35L41_TEST_KEY_CTL, 0x00000055u, 0 },
	{ CS35L41_TEST_KEY_CTL, 0x000000AAu, 0 },
	{ CS35L41_TEST_2084,    0x002F1AA0u, 0 },
	{ CS35L41_TEST_KEY_CTL, 0x000000CCu, 0 },
	{ CS35L41_TEST_KEY_CTL, 0x00000033u, 0 },
};
static const CS35L41_REG_WRITE cs35l41_pdn_patch[] = {
	{ CS35L41_TEST_KEY_CTL, 0x00000055u, 0 },
	{ CS35L41_TEST_KEY_CTL, 0x000000AAu, 0 },
	{ CS35L41_TEST_2084,    0x002F1AA3u, 0 },
	{ CS35L41_TEST_KEY_CTL, 0x000000CCu, 0 },
	{ CS35L41_TEST_KEY_CTL, 0x00000033u, 0 },
};

/* ------------------------------------------------------------------------ */
/* 3. OTP trim unpack [K81 cs35l41-tables.c], must run with test key open   */
/* ------------------------------------------------------------------------ */
typedef struct _CS35L41_OTP_PACKED {
	CS_U32 reg;    /* 0 = consume bits, no write */
	CS_U8  shift;
	CS_U8  size;
} CS35L41_OTP_PACKED;

typedef struct _CS35L41_OTP_MAP {
	CS_U32 otp_id;      /* value of OTPID (0x10)                     */
	CS_U32 devid_otp;   /* value of DEVID_OTP (0x2850); [K81] matches both, [ML] id only */
	const CS35L41_OTP_PACKED *map;
	CS_U32 num_elements;
	CS_U32 bit_offset;
	CS_U32 word_offset;
} CS35L41_OTP_MAP;

#define CS35L41_OTP_COMMON_HEAD \
	{ 0x00002030, 0, 4 },  { 0x00002030, 7, 1 },  { 0x0000208C, 24, 6 }, \
	{ 0x00002090, 14, 4 }, { 0x00002090, 10, 4 }, { 0x0000300C, 11, 4 }, \
	{ 0x0000394C, 23, 2 }, { 0x00003950, 0, 7 },  { 0x00003950, 8, 7 },  \
	{ 0x00003950, 16, 8 }, { 0x00003950, 24, 8 }, { 0x00003954, 0, 7 },  \
	{ 0x00003954, 8, 7 },  { 0x00003954, 16, 8 }, { 0x00003954, 24, 8 }, \
	{ 0x00003958, 0, 7 },  { 0x00003958, 8, 7 },  { 0x00003958, 16, 8 }, \
	{ 0x00003958, 24, 8 }, { 0x0000395C, 0, 7 },  { 0x0000395C, 8, 7 },  \
	{ 0x0000395C, 16, 8 }, { 0x0000395C, 24, 8 }, { 0x0000416C, 0, 8 },  \
	{ 0x00004160, 0, 7 },  { 0x0000416C, 8, 8 },  { 0x00004160, 16, 10 }, \
	{ 0x0000416C, 16, 12 },{ 0x0000416C, 28, 1 }, { 0x00004170, 0, 6 },  \
	{ 0x00004170, 6, 1 },  { 0x00004170, 8, 6 },  { 0x00004170, 14, 1 }, \
	{ 0x00004170, 16, 9 }, { 0x00004360, 0, 5 },  { 0x00004360, 6, 9 },  \
	{ 0x00004448, 0, 8 },  { 0x00004448, 8, 8 },  { 0x00004448, 16, 8 }, \
	{ 0x00004448, 24, 8 }, { 0x0000444C, 0, 3 },                         \
	{ 0x00006E30, 0, 5 },  { 0x00006E30, 8, 5 },  { 0x00006E30, 16, 5 }, \
	{ 0x00006E30, 24, 5 }, { 0x00006E34, 0, 5 },  { 0x00006E34, 8, 5 },  \
	{ 0x00006E34, 16, 5 }, { 0x00006E34, 24, 5 }, { 0x00006E38, 0, 5 },  \
	{ 0x00006E38, 8, 5 },  { 0x00006E38, 16, 5 }, { 0x00006E38, 24, 5 }, \
	{ 0x00006E3C, 0, 5 },  { 0x00006E3C, 8, 5 },  { 0x00006E3C, 16, 5 }, \
	{ 0x00006E3C, 24, 5 }, { 0x00006E40, 0, 5 },  { 0x00006E40, 8, 5 },  \
	{ 0x00006E40, 16, 5 }, { 0x00006E40, 24, 5 }, { 0x00006E44, 0, 5 },  \
	{ 0x00006E48, 0, 10 }, { 0x00006E48, 10, 10 },{ 0x00006E48, 20, 10 }, \
	{ 0x00006E4C, 0, 10 }, { 0x00006E4C, 10, 10 },{ 0x00006E4C, 20, 10 }, \
	{ 0x00006E50, 0, 10 }, { 0x00006E50, 10, 10 },{ 0x00006E50, 20, 10 }, \
	{ 0x00006E54, 0, 10 }, { 0x00006E54, 10, 10 },{ 0x00006E54, 20, 10 }, \
	{ 0x00006E58, 0, 10 }, { 0x00006E58, 10, 10 },{ 0x00006E58, 20, 10 }, \
	{ 0x00006E5C, 0, 10 }, { 0x00006E5C, 10, 10 },{ 0x00006E5C, 20, 10 }, \
	{ 0x00006E60, 0, 10 }, { 0x00006E60, 10, 10 },{ 0x00006E60, 20, 10 }, \
	{ 0x00006E64, 0, 10 }, { 0x00007418, 7, 5 },  { 0x0000741C, 0, 5 },  \
	{ 0x0000741C, 11, 4 }, { 0x0000741C, 19, 4 }, { 0x00007434, 17, 1 }, \
	{ 0x00007434, 18, 7 }, { 0x00007068, 0, 9 },  { 0x0000410C, 7, 1 },  \
	{ 0x0000400C, 0, 7 }

#define CS35L41_OTP_COMMON_TAIL \
	{ 0x00017040, 0, 8 },  { 0x00017040, 8, 8 },  { 0x00017040, 16, 8 }, \
	{ 0x00017040, 24, 8 }, { 0x00017044, 0, 24 }

static const CS35L41_OTP_PACKED cs35l41_otp_map_1[] = {
	CS35L41_OTP_COMMON_HEAD,
	{ 0x00000000, 0, 1 },   /* extra bit            */
	CS35L41_OTP_COMMON_TAIL,
};
static const CS35L41_OTP_PACKED cs35l41_otp_map_2[] = {
	CS35L41_OTP_COMMON_HEAD,
	{ 0x00004000, 11, 1 },  /* VMON_POL             */
	CS35L41_OTP_COMMON_TAIL,
};

static const CS35L41_OTP_MAP cs35l41_otp_maps[] = {
	{ 0x01, CS35L41_CHIP_ID,   cs35l41_otp_map_1, CS35L41_ARRAY_SIZE(cs35l41_otp_map_1), 16, 2 },
	{ 0x02, CS35L41_CHIP_ID,   cs35l41_otp_map_2, CS35L41_ARRAY_SIZE(cs35l41_otp_map_2), 16, 2 },
	{ 0x03, 0,                 cs35l41_otp_map_2, CS35L41_ARRAY_SIZE(cs35l41_otp_map_2), 16, 2 },
	{ 0x06, CS35L41_CHIP_ID,   cs35l41_otp_map_2, CS35L41_ARRAY_SIZE(cs35l41_otp_map_2), 16, 2 },
	{ 0x08, CS35L41_CHIP_ID,   cs35l41_otp_map_1, CS35L41_ARRAY_SIZE(cs35l41_otp_map_1), 16, 2 },
	{ 0x01, CS35L41LV_CHIP_ID, cs35l41_otp_map_1, CS35L41_ARRAY_SIZE(cs35l41_otp_map_1), 16, 4 },
};

static __inline CS_U32 cs35l41_genmask(unsigned int h, unsigned int l)
{
	return ((~(CS_U32)0) >> (31u - h)) & ((~(CS_U32)0) << l);
}

/* [K81] lookup: OTPID and DEVID_OTP must both match.
 * [ML]  lookup: OTPID only (fallback if K81 lookup fails). */
static __inline const CS35L41_OTP_MAP *cs35l41_find_otp_map(CS_U32 otp_id, CS_U32 devid_otp)
{
	unsigned int i;
	for (i = 0; i < CS35L41_ARRAY_SIZE(cs35l41_otp_maps); i++)
		if (cs35l41_otp_maps[i].otp_id == otp_id && cs35l41_otp_maps[i].devid_otp == devid_otp)
			return &cs35l41_otp_maps[i];
	for (i = 0; i < CS35L41_ARRAY_SIZE(cs35l41_otp_maps); i++)
		if (cs35l41_otp_maps[i].otp_id == otp_id && cs35l41_otp_maps[i].devid_otp != CS35L41LV_CHIP_ID)
			return &cs35l41_otp_maps[i];
	return 0;
}

/*
 * Pure computation (no I/O): turns the 32 OTP words read from OTP_MEM0..31
 * into a list of read-modify-write operations, exactly as [K81]
 * cs35l41_otp_unpack() does. Apply the result with the test key unlocked.
 * Returns the number of entries written to 'out' (<= max_out).
 */
static __inline unsigned int cs35l41_otp_compute(const CS_U32 otp_mem[CS35L41_OTP_SIZE_WORDS],
						 const CS35L41_OTP_MAP *m,
						 CS35L41_REG_UPDATE *out, unsigned int max_out)
{
	unsigned int i, n = 0;
	unsigned int bit_offset = m->bit_offset, word_offset = m->word_offset;

	for (i = 0; i < m->num_elements; i++) {
		unsigned int size = m->map[i].size;
		CS_U32 otp_val;

		if (word_offset >= CS35L41_OTP_SIZE_WORDS)
			break;
		if (bit_offset + size - 1 >= 32) {
			otp_val = (otp_mem[word_offset] & cs35l41_genmask(31, bit_offset)) >> bit_offset;
			word_offset++;
			if (word_offset >= CS35L41_OTP_SIZE_WORDS)
				break;
			otp_val |= (otp_mem[word_offset] & cs35l41_genmask(bit_offset + size - 33, 0))
				   << (32 - bit_offset);
			bit_offset += size - 32;
		} else {
			otp_val = (otp_mem[word_offset] & cs35l41_genmask(bit_offset + size - 1, bit_offset))
				  >> bit_offset;
			bit_offset += size;
		}
		if (bit_offset == 32) {
			bit_offset = 0;
			word_offset++;
		}
		if (m->map[i].reg != 0 && n < max_out) {
			unsigned int sh = m->map[i].shift;
			out[n].reg  = m->map[i].reg;
			out[n].mask = cs35l41_genmask(sh + size - 1, sh);
			out[n].val  = (otp_val << sh) & out[n].mask;
			n++;
		}
	}
	return n;
}

/* ------------------------------------------------------------------------ */
/* 4. Static configuration after OTP (probe + component_probe/set_pdata)   */
/*    Values computed from elish DT, identical for all 8 amps.             */
/* ------------------------------------------------------------------------ */
/*
 * DT: boost-peak-milliamp=4000, boost-ind-nanohenry=1000, boost-cap-microfarad=15,
 *     temp-warn_threshold=3, asp-sdout-hiz=3, gpio-config2{src-select=4, output-enable}
 *  L=1.0uH -> lbst_val=0;  C=15uF -> cbst_range=0
 *  K1 = k1_table[0][0]=0x24, K2 = k2_table[0][0]=0x24, SLOPE = slope_table[0]=0x75
 *  IPK = (4000-1600)/50 + 0x10 = 0x40
 */
#define ELISH_BST_IND_NH     1000
#define ELISH_BST_CAP_UF     15
#define ELISH_BST_IPK_MA     4000
#define ELISH_BST_K1         0x24u
#define ELISH_BST_K2         0x24u
#define ELISH_BST_SLOPE      0x75u
#define ELISH_BST_LBST_VAL   0u
#define ELISH_BST_IPK_REG    0x40u
#define ELISH_TEMP_WARN_THLD 3u     /* 135 C */
#define ELISH_DOUT_HIZ       3u     /* Hi-Z in unused slots and when TX off */

/* Ordered like [K81]: irq_gpio_config + IRQ mask happen before errata;
 * here they are listed as one RMW block to run after errata+OTP. Order of
 * these RMWs among themselves does not matter. */
static const CS35L41_REG_UPDATE cs35l41_elish_static_cfg[] = {
	/* GPIO2 = INTb push-pull active low, output [K81 irq_gpio_config][DT] */
	{ CS35L41_GPIO2_CTRL1,        CS35L41_GPIO_DIR_MASK, 0 },
	{ CS35L41_GPIO_PAD_CONTROL,   CS35L41_GPIO2_CTRL_MASK,
	                              CS35L41_GPIO2_INT_PP_LOW << CS35L41_GPIO2_CTRL_SHIFT },
	/* DSP core held off [K81][ML] */
	{ CS35L41_DSP1_CCM_CORE_CTRL, 0xFFFFFFFFu, 0 },
	/* [K81 cs35l41_dsp_init] fixed DSP inputs (harmless without DSP) */
	{ CS35L41_DSP1_RX5_SRC,       CS35L41_SRC_MASK, CS35L41_INPUT_SRC_VPMON },
	{ CS35L41_DSP1_RX6_SRC,       CS35L41_SRC_MASK, CS35L41_INPUT_SRC_CLASSH },
	{ CS35L41_DSP1_RX7_SRC,       CS35L41_SRC_MASK, CS35L41_INPUT_SRC_TEMPMON },
	{ CS35L41_DSP1_RX8_SRC,       CS35L41_SRC_MASK, CS35L41_INPUT_SRC_RSVD },
	/* [K81 probe] preset 48 kHz */
	{ CS35L41_GLOBAL_CLK_CTRL,    CS35L41_GLOBAL_FS_MASK, CS35L41_GLOBAL_FS_48K },
	/* [K81 cs35l41_boost_config] */
	{ CS35L41_BSTCVRT_COEFF,      CS35L41_BST_K1_MASK | CS35L41_BST_K2_MASK,
	                              (ELISH_BST_K2 << 8) | ELISH_BST_K1 },          /* 0x2424 */
	{ CS35L41_BSTCVRT_SLOPE_LBST, CS35L41_BST_SLOPE_MASK | CS35L41_BST_LBST_VAL_MASK,
	                              (ELISH_BST_SLOPE << 8) | ELISH_BST_LBST_VAL },  /* 0x7500 */
	{ CS35L41_BSTCVRT_PEAK_CUR,   CS35L41_BST_IPK_MASK, ELISH_BST_IPK_REG },     /* 0x40   */
	/* [K81 set_pdata] */
	{ CS35L41_DTEMP_WARN_THLD,    CS35L41_TEMP_THLD_MASK, ELISH_TEMP_WARN_THLD },
	{ CS35L41_SP_HIZ_CTRL,        CS35L41_ASP_DOUT_HIZ_MASK, ELISH_DOUT_HIZ },
};

/* IRQ mask written by [K81] right after the IRQ is requested */
static const CS35L41_REG_WRITE cs35l41_irq_mask_cfg[] = {
	{ CS35L41_IRQ1_MASK1, CS35L41_INT1_MASK_DEFAULT, 0 },
};

/* ------------------------------------------------------------------------ */
/* 5. ASP / TDM: DSP_A, codec slave, NB_NF, 8 slots x 32 bit, 48 kHz        */
/*    [K81 pcm_startup for ELISH: CBS_CFS|DSP_A] [KONA 8x32, 12.288 MHz]    */
/* ------------------------------------------------------------------------ */
#define ELISH_TDM_SLOTS        8u
#define ELISH_TDM_SLOT_BITS    32u
#define ELISH_TDM_RATE         48000u
#define ELISH_TDM_BCLK         (ELISH_TDM_SLOTS * ELISH_TDM_SLOT_BITS * ELISH_TDM_RATE) /* 12288000 */
#define ELISH_ASP_WL           24u   /* S24_LE -> params_width = 24 */

static const CS35L41_REG_UPDATE cs35l41_elish_asp_cfg[] = {
	/* set_dai_fmt: FMT=DSP_A(0), SCLK/LRCLK slave(0), no inversion */
	{ CS35L41_SP_FORMAT, CS35L41_ASP_FMT_MASK | CS35L41_SCLK_MSTR_MASK | CS35L41_LRCLK_MSTR_MASK |
	                     CS35L41_LRCLK_INV_MASK | CS35L41_SCLK_INV_MASK,
	                     CS35L41_ASP_FMT_DSP_A << CS35L41_ASP_FMT_SHIFT },
	/* hw_params: slot width 32 (physical width of S24_LE) for RX and TX */
	{ CS35L41_SP_FORMAT, CS35L41_ASP_WIDTH_RX_MASK | CS35L41_ASP_WIDTH_TX_MASK,
	                     (ELISH_TDM_SLOT_BITS << CS35L41_ASP_WIDTH_RX_SHIFT) |
	                     (ELISH_TDM_SLOT_BITS << CS35L41_ASP_WIDTH_TX_SHIFT) },  /* -> 0x20200000 */
	{ CS35L41_SP_RX_WL,  CS35L41_ASP_WL_MASK, ELISH_ASP_WL },
	{ CS35L41_SP_TX_WL,  CS35L41_ASP_WL_MASK, ELISH_ASP_WL },
	{ CS35L41_GLOBAL_CLK_CTRL, CS35L41_GLOBAL_FS_MASK, CS35L41_GLOBAL_FS_48K },
};

/* PLL from SCLK = 12.288 MHz, exact [K81 component_set_sysclk] order.
 * From reset value 0x10 the register goes 0x810,0xE70,0xE60,0xE60,0x660,0x670. */
static const CS35L41_REG_UPDATE cs35l41_elish_pll_seq[] = {
	{ CS35L41_PLL_CLK_CTRL, CS35L41_PLL_OPENLOOP_MASK, CS35L41_PLL_OPENLOOP_MASK },
	{ CS35L41_PLL_CLK_CTRL, CS35L41_REFCLK_FREQ_MASK,  CS35L41_REFCLK_12288000 << CS35L41_REFCLK_FREQ_SHIFT },
	{ CS35L41_PLL_CLK_CTRL, CS35L41_PLL_CLK_EN_MASK,   0 },
	{ CS35L41_PLL_CLK_CTRL, CS35L41_PLL_CLK_SEL_MASK,  CS35L41_PLLSRC_SCLK },
	{ CS35L41_PLL_CLK_CTRL, CS35L41_PLL_OPENLOOP_MASK, 0 },
	{ CS35L41_PLL_CLK_CTRL, CS35L41_PLL_CLK_EN_MASK,   CS35L41_PLL_CLK_EN_MASK },
};

/* RX slot words for SP_FRAME_RX_SLOT (RX1 bits5:0, RX2 bits13:8) */
#define CS35L41_RX_SLOTS(rx1, rx2)   ((CS_U32)(((rx1) & 0x3F) | (((rx2) & 0x3F) << 8)))
/* TX slot word as Android sets it: ASPTX1..4 all on the same slot [MIX] */
#define CS35L41_TX_SLOTS_ALL(s)      ((CS_U32)(((s) & 0x3F) * 0x01010101u))

/* ------------------------------------------------------------------------ */
/* 6. Stage-1 (no DSP) audio path + safe levels                             */
/* ------------------------------------------------------------------------ */
/* Safe bring-up levels [ASSUMPTION: chosen conservatively, not from Android]:
 *  analog AMP_GAIN_PCM = 0 (0.5 dB) instead of Android 18 (18.5 dB),
 *  digital volume -20 dB, 4 ms soft ramp, boost limited to ~6.0 V. */
#define ELISH_STAGE1_AMP_GAIN       0u
#define ELISH_STAGE1_DIG_VOL_X8     (-20 * 8)                       /* -20 dB */
#define ELISH_STAGE1_DIG_VOL_REG    CS35L41_DIG_VOL_REG(ELISH_STAGE1_DIG_VOL_X8, CS35L41_AMP_SFT_RAMP_4MS) /* 0xBB04 */
#define ELISH_STAGE1_BST_LIMIT_MV   6000
#define ELISH_STAGE1_BST_CTL        CS35L41_BST_CTL_CODE(ELISH_STAGE1_BST_LIMIT_MV)   /* 0x46 */

static const CS35L41_REG_UPDATE cs35l41_stage1_path[] = {
	/* DAC <- ASPRX1 directly, DSP bypassed ("PCM Source" = ASP, [K81] value 0x08) */
	{ CS35L41_DAC_PCM1_SRC,  CS35L41_SRC_MASK, CS35L41_INPUT_SRC_ASPRX1 },
	/* DSP inputs as in Android (unused in stage 1) */
	{ CS35L41_DSP1_RX1_SRC,  CS35L41_SRC_MASK, CS35L41_INPUT_SRC_ASPRX1 },
	{ CS35L41_DSP1_RX2_SRC,  CS35L41_SRC_MASK, CS35L41_INPUT_SRC_ASPRX2 },
	/* no ASP TX in stage 1: sources zero, TX disabled in SP_ENABLES */
	{ CS35L41_ASP_TX1_SRC,   CS35L41_SRC_MASK, CS35L41_INPUT_SRC_ZERO },
	{ CS35L41_ASP_TX2_SRC,   CS35L41_SRC_MASK, CS35L41_INPUT_SRC_ZERO },
	{ CS35L41_ASP_TX3_SRC,   CS35L41_SRC_MASK, CS35L41_INPUT_SRC_ZERO },
	{ CS35L41_ASP_TX4_SRC,   CS35L41_SRC_MASK, CS35L41_INPUT_SRC_ZERO },
	/* levels */
	{ CS35L41_AMP_GAIN_CTRL, CS35L41_AMP_GAIN_PCM_MASK, ELISH_STAGE1_AMP_GAIN << CS35L41_AMP_GAIN_PCM_SHIFT },
	{ CS35L41_AMP_DIG_VOL_CTRL, CS35L41_AMP_PCM_VOL_MASK | CS35L41_AMP_SFT_RAMP_MASK,
	                         ELISH_STAGE1_DIG_VOL_REG & (CS35L41_AMP_PCM_VOL_MASK | CS35L41_AMP_SFT_RAMP_MASK) },
	/* boost: Class-H tracking (Android) + hard ceiling via BST_CTL_LIM_EN */
	{ CS35L41_BSTCVRT_VCTRL1, CS35L41_BST_CTL_MASK, ELISH_STAGE1_BST_CTL },
	{ CS35L41_BSTCVRT_VCTRL2, CS35L41_BST_CTL_SEL_MASK | CS35L41_BST_CTL_LIM_EN,
	                          CS35L41_BST_CTL_SEL_CLASSH | CS35L41_BST_CTL_LIM_EN },  /* 0x5 */
};
/* + per amp: SP_FRAME_RX_SLOT = CS35L41_RX_SLOTS(stage1_rx1, stage1_rx2) (table below) */

/* Android-equivalent values (DSP path, stage 2) [MIX overlay + "speaker" path] */
static const CS35L41_REG_UPDATE cs35l41_android_path[] = {
	{ CS35L41_DAC_PCM1_SRC,  CS35L41_SRC_MASK, CS35L41_INPUT_DSP_TX1 },   /* PCM Source = DSP  */
	{ CS35L41_DSP1_RX1_SRC,  CS35L41_SRC_MASK, CS35L41_INPUT_SRC_ASPRX1 },
	{ CS35L41_DSP1_RX2_SRC,  CS35L41_SRC_MASK, CS35L41_INPUT_SRC_ASPRX2 },
	{ CS35L41_ASP_TX1_SRC,   CS35L41_SRC_MASK, CS35L41_INPUT_DSP_TX1 },
	{ CS35L41_ASP_TX2_SRC,   CS35L41_SRC_MASK, CS35L41_INPUT_SRC_ZERO },
	{ CS35L41_ASP_TX3_SRC,   CS35L41_SRC_MASK, CS35L41_INPUT_SRC_ZERO },
	{ CS35L41_ASP_TX4_SRC,   CS35L41_SRC_MASK, CS35L41_INPUT_SRC_ZERO },
	{ CS35L41_SP_FRAME_RX_SLOT, CS35L41_ASP_RX1_SLOT_MASK | CS35L41_ASP_RX2_SLOT_MASK, CS35L41_RX_SLOTS(0, 1) },
	{ CS35L41_AMP_GAIN_CTRL, CS35L41_AMP_GAIN_PCM_MASK, CS35L41_AMP_GAIN_ANDROID << CS35L41_AMP_GAIN_PCM_SHIFT },
	{ CS35L41_AMP_DIG_VOL_CTRL, CS35L41_AMP_SFT_RAMP_MASK, CS35L41_AMP_SFT_RAMP_4MS },
	{ CS35L41_BSTCVRT_VCTRL1, CS35L41_BST_CTL_MASK, 0 },                          /* "Boost Target Voltage"=0 */
	{ CS35L41_BSTCVRT_VCTRL2, CS35L41_BST_CTL_SEL_MASK, CS35L41_BST_CTL_SEL_CLASSH }, /* Class-H tracking=1 */
	{ CS35L41_PWR_CTRL3,     CS35L41_DRE_EN, CS35L41_DRE_EN },                   /* "DRE Switch"=1     */
	{ CS35L41_NG_CFG,        0x00003FFFu, 16245u /* 0x3F75 */ },                  /* "Noise Gate Config" */
	{ CS35L41_VPBR_CFG,      0x07FFFFFFu, 33575688u /* 0x02005008 */ },           /* "VPBR Config"       */
};
/* + per amp: SP_FRAME_TX_SLOT = CS35L41_TX_SLOTS_ALL(android_tx_slot) (table below) */

/* ------------------------------------------------------------------------ */
/* 7. Power up / down (per amp, TDM clocks already running)                 */
/* ------------------------------------------------------------------------ */
/* K81/DAPM order: AIF + ClassH + AMP_EN, then pup_patch, then GLOBAL_EN.   */
static const CS35L41_REG_UPDATE cs35l41_stage1_power_up_pre[] = {
	{ CS35L41_SP_ENABLES, CS35L41_ASP_RX1_EN | CS35L41_ASP_RX2_EN |
	                      CS35L41_ASP_TX1_EN | CS35L41_ASP_TX2_EN | CS35L41_ASP_TX3_EN | CS35L41_ASP_TX4_EN,
	                      CS35L41_ASP_RX1_EN | CS35L41_ASP_RX2_EN },
	{ CS35L41_PWR_CTRL3,  CS35L41_CLASSH_EN, CS35L41_CLASSH_EN },
	/* AMP_EN=1, BST_EN=2 (boost), monitors off (no DSP) */
	{ CS35L41_PWR_CTRL2,  CS35L41_AMP_EN | CS35L41_BST_EN_MASK | CS35L41_VMON_EN | CS35L41_IMON_EN |
	                      CS35L41_VPMON_EN | CS35L41_VBSTMON_EN | CS35L41_TEMPMON_EN,
	                      CS35L41_AMP_EN | (CS35L41_BST_EN_DEFAULT << CS35L41_BST_EN_SHIFT) }, /* 0x21 */
};
/* then: cs35l41_pup_patch[], then PWR_CTRL1 |= GLOBAL_EN,
 * then poll IRQ1_STATUS1 & PUP_DONE (<=100 ms), write PUP_DONE to IRQ1_STATUS1 */

/* Stage 2 (DSP) additionally powers the monitors the DSP needs [K81 DAPM] */
#define CS35L41_PWR_CTRL2_DSP_MONITORS (CS35L41_VMON_EN | CS35L41_IMON_EN | CS35L41_VPMON_EN | \
                                        CS35L41_VBSTMON_EN | CS35L41_TEMPMON_EN)

/* Power down: AMP_EN=0 (DAPM write) -> GLOBAL_EN=0 -> poll PDN_DONE (<=100 ms)
 * -> clear PDN_DONE -> cs35l41_pdn_patch[] -> disable ASP RX. */
static const CS35L41_REG_UPDATE cs35l41_power_down_post[] = {
	{ CS35L41_SP_ENABLES, CS35L41_ASP_RX1_EN | CS35L41_ASP_RX2_EN |
	                      CS35L41_ASP_TX1_EN | CS35L41_ASP_TX2_EN | CS35L41_ASP_TX3_EN | CS35L41_ASP_TX4_EN, 0 },
};

/* ------------------------------------------------------------------------ */
/* 8. Error release sequence used in the IRQ handler [K81 cs35l41_irq]      */
/*    For status bit S with release bit R:                                  */
/*      if boost error: PWR_CTRL2.BST_EN = 0                                */
/*      IRQ1_STATUS1 = S (W1C); PROTECT_REL_ERR_IGN = 0;                    */
/*      PROTECT_REL_ERR_IGN |= R; PROTECT_REL_ERR_IGN &= ~R;                */
/*      if boost error: PWR_CTRL2.BST_EN = 2                                */
/* ------------------------------------------------------------------------ */
typedef struct _CS35L41_ERR_RELEASE {
	CS_U32 status_bit;   /* in IRQ1_STATUS1              */
	CS_U32 release_bit;  /* in PROTECT_REL_ERR_IGN       */
	CS_U32 boost_cycle;  /* 1 = toggle BST_EN around it  */
} CS35L41_ERR_RELEASE;

static const CS35L41_ERR_RELEASE cs35l41_err_release[] = {
	{ CS35L41_AMP_SHORT_ERR,   CS35L41_AMP_SHORT_ERR_RLS, 0 },
	{ CS35L41_TEMP_WARN,       CS35L41_TEMP_WARN_ERR_RLS, 0 },
	{ CS35L41_TEMP_ERR,        CS35L41_TEMP_ERR_RLS,      0 },
	{ CS35L41_BST_OVP_ERR,     CS35L41_BST_OVP_ERR_RLS,   1 },
	{ CS35L41_BST_DCM_UVP_ERR, CS35L41_BST_UVP_ERR_RLS,   1 },
	{ CS35L41_BST_SHORT_ERR,   CS35L41_BST_SHORT_ERR_RLS, 1 },
};

/* ------------------------------------------------------------------------ */
/* 9. Per-amp table for elish                                               */
/* ------------------------------------------------------------------------ */
typedef enum _ELISH_AMP_ID {
	ELISH_AMP_BRH = 0, ELISH_AMP_BLH, ELISH_AMP_BRL, ELISH_AMP_BLL,
	ELISH_AMP_TRH, ELISH_AMP_TLH, ELISH_AMP_TLL, ELISH_AMP_TRL,
	ELISH_AMP_COUNT
} ELISH_AMP_ID;

#define ELISH_I2C_SE1_BASE 0x00984000u   /* QUP0 SE1 (Linux i2c bus "1") */
#define ELISH_I2C_SE3_BASE 0x0098C000u   /* QUP0 SE3 (Linux i2c bus "2") */

typedef struct _ELISH_AMP_CFG {
	const char *prefix;        /* sound-name-prefix [DT]                         */
	CS_U32 i2c_base;           /* QUP SE base                                    */
	CS_U8  i2c_addr;           /* 7-bit                                          */
	CS_U16 reset_gpio;         /* TLMM, active low reset [DT reset-gpios]        */
	CS_U16 irq_gpio;           /* TLMM, IRQ_TYPE_LEVEL_LOW [DT interrupts]        */
	CS_U8  android_tx_slot;    /* ASPTX1..4 slot [MIX overlay]                   */
	CS_U8  android_tx_ref;     /* "ASPTX Ref"=Ref in "speaker" path [MIX]         */
	CS_U8  dt_right_channel;   /* cirrus,right-channel-amp [DT]; unused in TDM   */
	CS_U8  four_ch_rx1;        /* "four-channel-speaker" ASPRX1/2 slots [MIX]    */
	CS_U8  four_ch_rx2;
	CS_U8  stage1_rx1;         /* [ASSUMPTION] 0 = left (xL*), 1 = right (xR*)   */
	CS_U8  stage1_rx2;
	CS_U8  tweeter;            /* [ASSUMPTION] H = 1507 box (high), L = 2016 box  */
} ELISH_AMP_CFG;

/* Android "speaker" path: ASPRX1 slot 0, ASPRX2 slot 1 for every amp [MIX]. */
/* stage1_rx: ПРОВЕРЕНО НА СЛУХ 2026-11-02 (альбом, USB справа): имена даны для портрета с USB внизу.
 * B* = сторона USB = ПРАВЫЙ канал (RX1 = слот 1), T* = ЛЕВЫЙ (RX1 = слот 0); вторая буква R = верх, L = низ.
 * BRL справа сверху, BLL справа снизу, TLL слева снизу, TRL слева сверху. */
static const ELISH_AMP_CFG elish_amps[ELISH_AMP_COUNT] = {
	/* prefix  bus                 addr  rst  irq  tx ref rch 4ch     st1     tw */
	{ "BRH", ELISH_I2C_SE1_BASE, 0x40,   6,   7,  4,  1,  0,  3, 7,  1, 0,  1 },
	{ "BLH", ELISH_I2C_SE1_BASE, 0x41,  62,  67,  5,  0,  1,  2, 6,  1, 0,  1 },
	{ "BRL", ELISH_I2C_SE1_BASE, 0x42,  69, 100,  7,  1,  0,  3, 7,  1, 0,  0 },
	{ "BLL", ELISH_I2C_SE1_BASE, 0x43,  49, 126,  6,  0,  0,  2, 6,  1, 0,  0 },
	{ "TRH", ELISH_I2C_SE3_BASE, 0x40,  50,  27,  0,  0,  0,  1, 5,  0, 1,  1 },
	{ "TLH", ELISH_I2C_SE3_BASE, 0x41,  78,  92,  1,  1,  0,  0, 4,  0, 1,  1 },
	{ "TLL", ELISH_I2C_SE3_BASE, 0x42,  30, 112,  3,  1,  1,  0, 4,  0, 1,  0 },
	{ "TRL", ELISH_I2C_SE3_BASE, 0x43, 144, 129,  2,  0,  0,  1, 5,  0, 1,  0 },
};

/* ------------------------------------------------------------------------ */
/* 10. Stage 2 helpers (DSP firmware load) [K81 wm_adsp.c HALO]             */
/* ------------------------------------------------------------------------ */
#define WMFW_HALO                 4
#define WMFW_ABSOLUTE             0xF0
#define WMFW_ALGORITHM_DATA       0xF2
#define WMFW_METADATA             0xFC
#define WMFW_NAME_TEXT            0xFE
#define WMFW_INFO_TEXT            0xFF
#define WMFW_ADSP2_XM             5     /* unpacked 24-bit in 32-bit regs */
#define WMFW_ADSP2_YM             6
#define WMFW_HALO_PM_PACKED       0x10
#define WMFW_HALO_XM_PACKED       0x11
#define WMFW_HALO_YM_PACKED       0x12

/* wm_halo_region_to_reg(): word offset -> register address */
static __inline CS_U32 cs35l41_halo_region_to_reg(CS_U32 type, CS_U32 word_off)
{
	switch (type) {
	case WMFW_ADSP2_XM:       return CS35L41_DSP1_XMEM_UNPACK24_0 + word_off * 4u;
	case WMFW_ADSP2_YM:       return CS35L41_DSP1_YMEM_UNPACK24_0 + word_off * 4u;
	case WMFW_HALO_XM_PACKED: return (CS35L41_DSP1_XMEM_PACK_0 + word_off * 3u) & ~3u;
	case WMFW_HALO_YM_PACKED: return (CS35L41_DSP1_YMEM_PACK_0 + word_off * 3u) & ~3u;
	case WMFW_HALO_PM_PACKED: return CS35L41_DSP1_PMEM_0 + word_off * 5u;
	default:                  return 0xFFFFFFFFu;
	}
}

/* MPU unlock written right before starting the core [K81 wm_halo_configure_mpu],
 * lock_regions = 0xFFFFFFFF on CS35L41. Offsets are from DSP1_CTRL_BASE. */
#define CS35L41_HALO_MPU(off)  (CS35L41_DSP1_CTRL_BASE + (off))
static const CS35L41_REG_WRITE cs35l41_halo_mpu_cfg[] = {
	{ CS35L41_HALO_MPU(0x43140), 0x5555u, 0 },
	{ CS35L41_HALO_MPU(0x43140), 0xAAAAu, 0 },
	{ CS35L41_HALO_MPU(0x43000), 0xFFFFFFFFu, 0 }, { CS35L41_HALO_MPU(0x43004), 0xFFFFFFFFu, 0 },
	{ CS35L41_HALO_MPU(0x43008), 0xFFFFFFFFu, 0 }, { CS35L41_HALO_MPU(0x4300C), 0xFFFFFFFFu, 0 },
	{ CS35L41_HALO_MPU(0x43014), 0xFFFFFFFFu, 0 },
	{ CS35L41_HALO_MPU(0x43018), 0xFFFFFFFFu, 0 }, { CS35L41_HALO_MPU(0x4301C), 0xFFFFFFFFu, 0 },
	{ CS35L41_HALO_MPU(0x43020), 0xFFFFFFFFu, 0 }, { CS35L41_HALO_MPU(0x43024), 0xFFFFFFFFu, 0 },
	{ CS35L41_HALO_MPU(0x4302C), 0xFFFFFFFFu, 0 },
	{ CS35L41_HALO_MPU(0x43030), 0xFFFFFFFFu, 0 }, { CS35L41_HALO_MPU(0x43034), 0xFFFFFFFFu, 0 },
	{ CS35L41_HALO_MPU(0x43038), 0xFFFFFFFFu, 0 }, { CS35L41_HALO_MPU(0x4303C), 0xFFFFFFFFu, 0 },
	{ CS35L41_HALO_MPU(0x43044), 0xFFFFFFFFu, 0 },
	{ CS35L41_HALO_MPU(0x43048), 0xFFFFFFFFu, 0 }, { CS35L41_HALO_MPU(0x4304C), 0xFFFFFFFFu, 0 },
	{ CS35L41_HALO_MPU(0x43050), 0xFFFFFFFFu, 0 }, { CS35L41_HALO_MPU(0x43054), 0xFFFFFFFFu, 0 },
	{ CS35L41_HALO_MPU(0x4305C), 0xFFFFFFFFu, 0 },
	{ CS35L41_HALO_MPU(0x43140), 0x0u, 0 },
};

/* Default calibration if persist data is unavailable [K81 wm_adsp.c] */
#define CS35L41_CAL_R_DEFAULT      8392u
#define CS35L41_CAL_STATUS_DEFAULT 1u      /* CAL_CHECKSUM = CAL_R + CAL_STATUS */

#endif /* CS35L41_REGS_H */
