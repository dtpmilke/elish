/*
 * apr_msgs.h - APR packets for elish (Xiaomi Pad 5 Pro, SM8250) audio over ADSP.
 *
 * Opcodes, IDs and struct layouts come from the msm-4.19 audio-kernel as
 * shipped in LineageOS android_kernel_xiaomi_sm8250, branch lineage-22.2,
 * commit a04dba03999b36cc8f472c014063395b41fb1022:
 *   techpack/audio/include/ipc/apr.h
 *   techpack/audio/include/dsp/apr_audio-v2.h
 *   techpack/audio/include/dsp/q6core.h, q6afe-v2.h, q6asm-v2.h, q6adm-v2.h
 * File:line references are given next to each item. All structs are
 * __packed in the original, so we use pack(1). Everything is little-endian.
 *
 * Values marked "ELISH" come from the elish DT/mixer paths (see APR_PLAN.md).
 * Anything marked ASSUMPTION has not been checked against the source.
 *
 * Builds without WDK/Linux headers (MSVC kernel mode, clang, gcc).
 */
#ifndef ELISH_APR_MSGS_H
#define ELISH_APR_MSGS_H

typedef unsigned char      apr_u8;
typedef unsigned short     apr_u16;
typedef unsigned int       apr_u32;
typedef long long          apr_s64;

#define APR_STATIC_ASSERT(name, cond) typedef char apr_sa_##name[(cond) ? 1 : -1]

/* ======================================================================
 * 1. APR header and addressing            (include/ipc/apr.h:24-97)
 * ====================================================================== */
#pragma pack(push, 1)
typedef struct apr_hdr {
    apr_u16 hdr_field;     /* (msg_type<<8)|(hdr_len_words<<4)|ver           */
    apr_u16 pkt_size;      /* whole packet incl. header, bytes                */
    apr_u8  src_svc;
    apr_u8  src_domain;
    apr_u16 src_port;
    apr_u8  dest_svc;
    apr_u8  dest_domain;
    apr_u16 dest_port;
    apr_u32 token;         /* echoed back in the response                     */
    apr_u32 opcode;
} apr_hdr_t;
#pragma pack(pop)
APR_STATIC_ASSERT(apr_hdr, sizeof(apr_hdr_t) == 20);

#define APR_HDR_SIZE              20u
#define APR_HDR_LEN(bytes)        ((bytes) / 4)
#define APR_HDR_FIELD(t, l, v)    ((apr_u16)((((t) & 0x3) << 8) | (((l) & 0xF) << 4) | ((v) & 0xF)))
#define APR_PKT_VER               0x0

#define APR_MSG_TYPE_EVENT        0x0
#define APR_MSG_TYPE_CMD_RSP      0x1
#define APR_MSG_TYPE_SEQ_CMD      0x2
#define APR_MSG_TYPE_NSEQ_CMD     0x3
/* SEQ_CMD with a 20-byte header: */
#define APR_HDR_FIELD_SEQ_CMD     APR_HDR_FIELD(APR_MSG_TYPE_SEQ_CMD, APR_HDR_LEN(APR_HDR_SIZE), APR_PKT_VER) /* 0x0250 */

#define APR_BASIC_RSP_RESULT      0x000110E8u  /* payload: {u32 opcode, u32 status} apr.h:55 */
#define APR_RSP_ACCEPTED          0x000100BEu

#define APR_DOMAIN_MODEM          0x3
#define APR_DOMAIN_ADSP           0x4
#define APR_DOMAIN_APPS           0x5

#define APR_SVC_ADSP_CORE         0x3   /* AVCS / q6core */
#define APR_SVC_AFE               0x4
#define APR_SVC_ASM               0x7
#define APR_SVC_ADM               0x8

/* Max APR packet over GLINK "apr_audio_svc" (include/ipc/apr_tal.h:28). */
#define APR_MAX_BUF               8092

#pragma pack(push, 1)
typedef struct apr_basic_rsp {          /* payload of APR_BASIC_RSP_RESULT */
    apr_u32 opcode;                     /* opcode of the command being acked */
    apr_u32 status;                     /* ADSP_Exxx, 0 = OK */
} apr_basic_rsp_t;
#pragma pack(pop)

/* ADSP error codes (apr_audio-v2.h:11923..) */
#define ADSP_EOK                  0x00
#define ADSP_EFAILED              0x01
#define ADSP_EBADPARAM            0x02
#define ADSP_EUNSUPPORTED         0x03
#define ADSP_EVERSION             0x04
#define ADSP_EUNEXPECTED          0x05
#define ADSP_EPANIC               0x06
#define ADSP_ENORESOURCE          0x07
#define ADSP_EHANDLE              0x08
#define ADSP_EALREADY             0x09
#define ADSP_ENOTREADY            0x0A
#define ADSP_EPENDING             0x0B
#define ADSP_EBUSY                0x0C
#define ADSP_EABORTED             0x0D
#define ADSP_EPREEMPTED           0x0E
#define ADSP_ECONTINUE            0x0F
#define ADSP_EIMMEDIATE           0x10
#define ADSP_ENOTIMPL             0x11
#define ADSP_ENEEDMORE            0x12
#define ADSP_ENOMEMORY            0x14
#define ADSP_ENOTEXIST            0x15

static __inline void apr_hdr_init(apr_hdr_t *h, apr_u8 svc, apr_u16 src_port,
                                  apr_u16 dest_port, apr_u32 token,
                                  apr_u32 opcode, apr_u16 pkt_size)
{
    h->hdr_field   = APR_HDR_FIELD_SEQ_CMD;
    h->pkt_size    = pkt_size;
    h->src_svc     = svc;              /* apr_send_pkt sets src_svc = dest_svc = svc->id (apr.c:398-401) */
    h->src_domain  = APR_DOMAIN_APPS;
    h->src_port    = src_port;
    h->dest_svc    = svc;
    h->dest_domain = APR_DOMAIN_ADSP;
    h->dest_port   = dest_port;
    h->token       = token;
    h->opcode      = opcode;
}

/* ======================================================================
 * 2. AVCS / CORE (svc 3)
 * ====================================================================== */
#define AVCS_CMD_ADSP_EVENT_GET_STATE     0x0001290Cu  /* q6core.h:13, header only            */
#define AVCS_CMDRSP_ADSP_EVENT_GET_STATE  0x0001290Du  /* q6core.h:14, payload u32: 1 = ready */
#define AVCS_CMD_GET_FWK_VERSION          0x0001292Cu  /* apr_audio-v2.h:11697, header only   */
#define AVCS_CMDRSP_GET_FWK_VERSION       0x0001292Du  /* apr_audio-v2.h:11698                */

#define APRV2_IDS_SERVICE_ID_ADSP_CORE_V  0x3
#define APRV2_IDS_SERVICE_ID_ADSP_AFE_V   0x4
#define APRV2_IDS_SERVICE_ID_ADSP_ASM_V   0x7
#define APRV2_IDS_SERVICE_ID_ADSP_ADM_V   0x8

#define AFE_API_VERSION_V3                3   /* q6afe-v2.h:43: >=3 -> slot mapping V2 */
#define ADSP_ASM_API_VERSION_V2           2   /* q6asm-v2.h:108: >=2 -> Linux uses PCM fmt V5 */
#define ADSP_ADM_API_VERSION_V3           3   /* q6adm-v2.h:56: >=3 -> Linux uses DEVICE_OPEN_V8 */

#pragma pack(push, 1)
typedef struct avcs_get_fwk_version {   /* apr_audio-v2.h:11704 */
    apr_u32 build_major_version;
    apr_u32 build_minor_version;
    apr_u32 build_branch_version;
    apr_u32 build_subbranch_version;
    apr_u32 num_services;
} avcs_get_fwk_version_t;

typedef struct avs_svc_api_info {       /* apr_audio-v2.h:11727 */
    apr_u32 service_id;
    apr_u32 api_version;
    apr_u32 api_branch_version;
} avs_svc_api_info_t;
/* AVCS_CMDRSP_GET_FWK_VERSION payload = avcs_get_fwk_version_t + num_services * avs_svc_api_info_t */
#pragma pack(pop)

/* ======================================================================
 * 3. AFE (svc 4)
 * ====================================================================== */
#define AFE_PORT_CMD_DEVICE_START         0x000100E5u  /* apr_audio-v2.h:5190 */
#define AFE_PORT_CMD_DEVICE_STOP          0x000100E6u  /* apr_audio-v2.h:5207 */
#define AFE_PORT_CMD_SET_PARAM_V2         0x000100EFu  /* :2028, param_hdr_v1 */
#define AFE_PORT_CMD_SET_PARAM_V3         0x000100FAu  /* :2050, param_hdr_v3 (instance id) */
#define AFE_SVC_CMD_SET_PARAM             0x000100F3u  /* :11835, param_hdr_v1 */
#define AFE_SVC_CMD_SET_PARAM_V2          0x000100FCu  /* :11836, param_hdr_v3 */
#define AFE_PORTS_CMD_DTMF_CTL            0x00010102u  /* :12363 tone generator */
#define AFE_CMD_REMOTE_LPASS_CORE_HW_VOTE_REQUEST     0x000100F4u /* q6afe-v2.h:557 (not needed for TDM) */
#define AFE_CMD_RSP_REMOTE_LPASS_CORE_HW_VOTE_REQUEST 0x000100F5u
#define AFE_CMD_REMOTE_LPASS_CORE_HW_DEVOTE_REQUEST   0x000100F6u

/* Modules / params */
#define AFE_MODULE_AUDIO_DEV_INTERFACE    0x0001020Cu  /* :2568 */
#define AFE_PARAM_ID_TDM_CONFIG           0x0001029Du  /* :3646 */
#define AFE_MODULE_TDM                    0x0001028Au  /* :3777 */
#define AFE_PARAM_ID_PORT_SLOT_MAPPING_CONFIG 0x00010297u /* :3782 */
#define AFE_PARAM_ID_CUSTOM_TDM_HEADER_CONFIG 0x00010298u /* not used on elish */
#define AFE_MODULE_GROUP_DEVICE           0x00010254u  /* :12534 */
#define AFE_PARAM_ID_GROUP_DEVICE_ENABLE  0x00010256u  /* :12536 */
#define AFE_PARAM_ID_GROUP_DEVICE_TDM_CONFIG 0x0001029Eu /* :12585 */
#define AFE_PARAM_ID_TDM_LANE_CONFIG      0x000102C1u  /* :13361, not used (lane mask invalid) */
#define AFE_MODULE_CLOCK_SET              0x0001028Fu  /* :12286 */
#define AFE_PARAM_ID_CLOCK_SET            0x00010290u  /* :12287 */

/* Versions */
#define AFE_API_VERSION_TDM_CONFIG               1
#define AFE_API_VERSION_SLOT_MAPPING_CONFIG      1
#define AFE_API_VERSION_SLOT_MAPPING_CONFIG_V2   2
#define AFE_API_VERSION_GROUP_DEVICE_TDM_CONFIG  1
#define AFE_API_VERSION_CLOCK_SET                1   /* msm-dai-q6-v2.c:48 */

/* TDM field values (apr_audio-v2.h:3650-3664) */
#define AFE_LINEAR_PCM_DATA                0
#define AFE_PORT_TDM_SHORT_SYNC_BIT_MODE   0
#define AFE_PORT_TDM_LONG_SYNC_MODE        1
#define AFE_PORT_TDM_SHORT_SYNC_SLOT_MODE  2
#define AFE_PORT_TDM_SYNC_SRC_EXTERNAL     0
#define AFE_PORT_TDM_SYNC_SRC_INTERNAL     1
#define AFE_PORT_TDM_CTRL_DATA_OE_DISABLE  0
#define AFE_PORT_TDM_CTRL_DATA_OE_ENABLE   1
#define AFE_PORT_TDM_SYNC_NORMAL           0
#define AFE_PORT_TDM_SYNC_INVERT           1
#define AFE_PORT_TDM_DATA_DELAY_0_BCLK_CYCLE 0
#define AFE_PORT_TDM_DATA_DELAY_1_BCLK_CYCLE 1
#define AFE_PORT_TDM_DATA_DELAY_2_BCLK_CYCLE 2
#define AFE_SLOT_MAPPING_DATA_ALIGN_MSB    0
#define AFE_SLOT_MAPPING_DATA_ALIGN_LSB    1
#define AFE_SLOT_MAPPING_OFFSET_INVALID    0xFFFF
#define AFE_PORT_INVALID                   0xFFFF
#define AFE_PORT_MAX_AUDIO_CHAN_CNT        8
#define AFE_PORT_MAX_AUDIO_CHAN_CNT_V2     32
#define AFE_GROUP_DEVICE_NUM_PORTS         8

/* Port / group IDs (apr_audio-v2.h:1438, 1751-1770, 12559-12562) */
#define AFE_PORT_ID_TDM_PORT_RANGE_START   0x9000
#define AFE_PORT_ID_TERTIARY_TDM_RX        0x9020   /* ELISH speakers: TERT_TDM_RX_0 */
#define AFE_PORT_ID_TERTIARY_TDM_RX_1      0x9022   /* member of the same group (not used for speakers) */
#define AFE_PORT_ID_TERTIARY_TDM_TX        0x9021   /* V/I feedback / echo ref, not needed for playback */
#define AFE_PORT_ID_TERTIARY_TDM_TX_1      0x9023
#define AFE_GROUP_DEVICE_ID_TERTIARY_TDM_RX 0x9120
#define AFE_GROUP_DEVICE_ID_TERTIARY_TDM_TX 0x9121
#define AFE_PORT_ID_TX_CODEC_DMA_TX_3      0xB037   /* mics (later), via bolero TX macro + WCD938x */

/* LPASS clock IDs (apr_audio-v2.h:12003-12172) */
#define Q6AFE_LPASS_CLK_ID_TER_TDM_IBIT    0x204    /* internal bit clock: LPASS is master (clk-internal=1) */
#define Q6AFE_LPASS_CLK_ID_TER_TDM_EBIT    0x205
#define Q6AFE_LPASS_CLK_ATTRIBUTE_COUPLE_NO        0x1
#define Q6AFE_LPASS_CLK_ATTRIBUTE_INVERT_COUPLE_NO 0x4  /* default in msm_dai_tdm_q6_probe (msm-dai-q6-v2.c:7843) */
#define Q6AFE_LPASS_CLK_ROOT_DEFAULT       0

#pragma pack(push, 1)
typedef struct mem_mapping_hdr {        /* apr_audio-v2.h:32; all zero for in-band */
    apr_u32 data_payload_addr_lsw;
    apr_u32 data_payload_addr_msw;
    apr_u32 mem_map_handle;
} mem_mapping_hdr_t;

typedef struct param_hdr_v1 {           /* apr_audio-v2.h:67 - used when instance-id is NOT supported (Linux default) */
    apr_u32 module_id;
    apr_u32 param_id;
    apr_u16 param_size;
    apr_u16 reserved;
} param_hdr_v1_t;

typedef struct param_hdr_v3 {           /* apr_audio-v2.h:92 - for *_V3 / SVC_SET_PARAM_V2 */
    apr_u32 module_id;
    apr_u16 instance_id;
    apr_u16 reserved;
    apr_u32 param_id;
    apr_u32 param_size;
} param_hdr_v3_t;

/* AFE_PORT_CMD_SET_PARAM_V2 head; followed in-band by param_hdr_v1 + data (apr_audio-v2.h:2029) */
typedef struct afe_port_cmd_set_param_v2 {
    apr_hdr_t         hdr;
    apr_u16           port_id;
    apr_u16           payload_size;     /* bytes after this struct (param_hdr + data) */
    mem_mapping_hdr_t mem_hdr;          /* zero = in-band */
} afe_port_cmd_set_param_v2_t;

/* AFE_SVC_CMD_SET_PARAM head (v1); followed by param_hdr_v1 + data (apr_audio-v2.h:12468) */
typedef struct afe_svc_cmd_set_param_v1 {
    apr_hdr_t         hdr;
    apr_u32           payload_size;
    mem_mapping_hdr_t mem_hdr;
} afe_svc_cmd_set_param_v1_t;

/* AFE_PARAM_ID_CLOCK_SET data (apr_audio-v2.h:12176) */
typedef struct afe_clk_set {
    apr_u32 clk_set_minor_version;      /* 1 */
    apr_u32 clk_id;                     /* 0x204 TER_TDM_IBIT */
    apr_u32 clk_freq_in_hz;             /* 12288000 on elish */
    apr_u16 clk_attri;                  /* 0x4 */
    apr_u16 clk_root;                   /* 0 */
    apr_u32 enable;                     /* 1 / 0 */
} afe_clk_set_t;

/* AFE_PARAM_ID_GROUP_DEVICE_TDM_CONFIG data (apr_audio-v2.h:12598) */
typedef struct afe_param_id_group_device_tdm_cfg {
    apr_u32 group_device_cfg_minor_version; /* 1 */
    apr_u16 group_id;                   /* 0x9120 */
    apr_u16 reserved;
    apr_u16 port_id[AFE_GROUP_DEVICE_NUM_PORTS]; /* {0x9020,0x9022,0xFFFF x6} */
    apr_u32 num_channels;               /* = nslots_per_frame = 8 */
    apr_u32 sample_rate;                /* 48000 */
    apr_u32 bit_width;                  /* = slot_width = 32 */
    apr_u16 nslots_per_frame;           /* 8 */
    apr_u16 slot_width;                 /* 32 */
    apr_u32 slot_mask;                  /* 0xFF */
} afe_param_id_group_device_tdm_cfg_t;

/* AFE_PARAM_ID_GROUP_DEVICE_ENABLE data (apr_audio-v2.h:12744) */
typedef struct afe_group_device_enable {
    apr_u16 group_id;
    apr_u16 enable;
} afe_group_device_enable_t;

/* AFE_PARAM_ID_TDM_CONFIG data (apr_audio-v2.h:3667) */
typedef struct afe_param_id_tdm_cfg {
    apr_u32 tdm_cfg_minor_version;      /* 1 */
    apr_u32 num_channels;               /* 2 */
    apr_u32 sample_rate;                /* 48000 */
    apr_u32 bit_width;                  /* 24 (S24_LE) */
    apr_u16 data_format;                /* 0 linear PCM */
    apr_u16 sync_mode;                  /* 0 short sync bit */
    apr_u16 sync_src;                   /* 1 internal */
    apr_u16 nslots_per_frame;           /* 8 */
    apr_u16 ctrl_data_out_enable;       /* 0 */
    apr_u16 ctrl_invert_sync_pulse;     /* 1 */
    apr_u16 ctrl_sync_data_delay;       /* 1 */
    apr_u16 slot_width;                 /* 32 */
    apr_u32 slot_mask;                  /* 0x3 = slots 0,1 */
} afe_param_id_tdm_cfg_t;

/* AFE_PARAM_ID_PORT_SLOT_MAPPING_CONFIG data, v1 (apr_audio-v2.h:3802) */
typedef struct afe_param_id_slot_mapping_cfg {
    apr_u32 minor_version;              /* 1 */
    apr_u16 num_channel;                /* 2 */
    apr_u16 bitwidth;                   /* 24 */
    apr_u32 data_align_type;            /* 0 MSB (DT data-align = 0) */
    apr_u16 offset[AFE_PORT_MAX_AUDIO_CHAN_CNT]; /* byte offsets in frame: {0,4,0xFFFF...} */
} afe_param_id_slot_mapping_cfg_t;

/* v2 (AFE API >= 3), apr_audio-v2.h:3845 */
typedef struct afe_param_id_slot_mapping_cfg_v2 {
    apr_u32 minor_version;              /* 2 */
    apr_u16 num_channel;
    apr_u16 bitwidth;
    apr_u32 data_align_type;
    apr_u16 offset[AFE_PORT_MAX_AUDIO_CHAN_CNT_V2];
} afe_param_id_slot_mapping_cfg_v2_t;

/* AFE_PORT_CMD_DEVICE_START / STOP (apr_audio-v2.h:5193, 5210) */
typedef struct afe_port_cmd_device_start {
    apr_hdr_t hdr;
    apr_u16   port_id;
    apr_u16   reserved;
} afe_port_cmd_device_start_t;
typedef afe_port_cmd_device_start_t afe_port_cmd_device_stop_t;

/* AFE_PORTS_CMD_DTMF_CTL (apr_audio-v2.h:12366). Note the unaligned s64 at offset 20. */
typedef struct afe_dtmf_generation_command {
    apr_hdr_t hdr;
    apr_s64   duration_in_ms;           /* -1 continuous, 0 stop */
    apr_u16   high_freq;
    apr_u16   low_freq;
    apr_u16   gain;                     /* units undocumented, see APR_PLAN.md */
    apr_u16   num_ports;                /* 1 */
    apr_u16   port_ids;                 /* 0x9020 */
    apr_u16   reserved;
} afe_dtmf_generation_command_t;

/* ---- Ready-made in-band packets (param_hdr_v1, as in Linux without instance-id) ---- */
typedef struct afe_pkt_clock_set {      /* AFE_SVC_CMD_SET_PARAM + CLOCK_SET */
    afe_svc_cmd_set_param_v1_t cmd;
    param_hdr_v1_t             ph;
    afe_clk_set_t              clk;
} afe_pkt_clock_set_t;

typedef struct afe_pkt_group_tdm_cfg {  /* AFE_SVC_CMD_SET_PARAM + GROUP_DEVICE_TDM_CONFIG */
    afe_svc_cmd_set_param_v1_t          cmd;
    param_hdr_v1_t                      ph;
    afe_param_id_group_device_tdm_cfg_t cfg; /* param_size = sizeof(union afe_port_group_config) = 44 */
} afe_pkt_group_tdm_cfg_t;

typedef struct afe_pkt_group_enable {   /* AFE_SVC_CMD_SET_PARAM + GROUP_DEVICE_ENABLE */
    afe_svc_cmd_set_param_v1_t cmd;
    param_hdr_v1_t             ph;
    afe_group_device_enable_t  en;
} afe_pkt_group_enable_t;

typedef struct afe_pkt_tdm_cfg {        /* AFE_PORT_CMD_SET_PARAM_V2 + TDM_CONFIG */
    afe_port_cmd_set_param_v2_t cmd;
    param_hdr_v1_t              ph;
    afe_param_id_tdm_cfg_t      tdm;
} afe_pkt_tdm_cfg_t;

typedef struct afe_pkt_slot_map_v1 {    /* AFE_PORT_CMD_SET_PARAM_V2 + SLOT_MAPPING (v1) */
    afe_port_cmd_set_param_v2_t     cmd;
    param_hdr_v1_t                  ph;
    afe_param_id_slot_mapping_cfg_t map;
} afe_pkt_slot_map_v1_t;

typedef struct afe_pkt_slot_map_v2 {    /* AFE_PORT_CMD_SET_PARAM_V2 + SLOT_MAPPING (v2) */
    afe_port_cmd_set_param_v2_t        cmd;
    param_hdr_v1_t                     ph;
    afe_param_id_slot_mapping_cfg_v2_t map;
} afe_pkt_slot_map_v2_t;
#pragma pack(pop)

APR_STATIC_ASSERT(afe_set_param_v2, sizeof(afe_port_cmd_set_param_v2_t) == 36);
APR_STATIC_ASSERT(afe_svc_set_param_v1, sizeof(afe_svc_cmd_set_param_v1_t) == 36);
APR_STATIC_ASSERT(param_hdr_v1, sizeof(param_hdr_v1_t) == 12);
APR_STATIC_ASSERT(param_hdr_v3, sizeof(param_hdr_v3_t) == 16);
APR_STATIC_ASSERT(afe_clk_set, sizeof(afe_clk_set_t) == 20);
APR_STATIC_ASSERT(group_tdm_cfg, sizeof(afe_param_id_group_device_tdm_cfg_t) == 44);
APR_STATIC_ASSERT(tdm_cfg, sizeof(afe_param_id_tdm_cfg_t) == 36);
APR_STATIC_ASSERT(slot_map_v1, sizeof(afe_param_id_slot_mapping_cfg_t) == 28);
APR_STATIC_ASSERT(slot_map_v2, sizeof(afe_param_id_slot_mapping_cfg_v2_t) == 76);
APR_STATIC_ASSERT(dev_start, sizeof(afe_port_cmd_device_start_t) == 24);
APR_STATIC_ASSERT(dtmf, sizeof(afe_dtmf_generation_command_t) == 40);
APR_STATIC_ASSERT(pkt_clk, sizeof(afe_pkt_clock_set_t) == 68);
APR_STATIC_ASSERT(pkt_grp, sizeof(afe_pkt_group_tdm_cfg_t) == 92);
APR_STATIC_ASSERT(pkt_gen, sizeof(afe_pkt_group_enable_t) == 52);
APR_STATIC_ASSERT(pkt_tdm, sizeof(afe_pkt_tdm_cfg_t) == 84);
APR_STATIC_ASSERT(pkt_map1, sizeof(afe_pkt_slot_map_v1_t) == 76);
APR_STATIC_ASSERT(pkt_map2, sizeof(afe_pkt_slot_map_v2_t) == 124);

/* ======================================================================
 * 4. ADM (svc 8)
 * ====================================================================== */
#define ADM_CMD_MATRIX_MAP_ROUTINGS_V5    0x00010325u  /* apr_audio-v2.h:135 */
#define ADM_CMD_DEVICE_OPEN_V5            0x00010326u  /* :199 */
#define ADM_CMD_DEVICE_CLOSE_V5           0x00010327u  /* :611, hdr only, dest_port = copp_id */
#define ADM_CMD_SET_PP_PARAMS_V5          0x00010328u  /* :614 */
#define ADM_CMDRSP_DEVICE_OPEN_V5         0x00010329u  /* :718 */
#define ADM_CMD_DEVICE_OPEN_V8            0x0001036Au  /* :219 */
#define ADM_CMDRSP_DEVICE_OPEN_V8         0x0001036Bu  /* :739 */

#define ADM_MATRIX_ID_AUDIO_RX            0
#define ADM_LEGACY_DEVICE_SESSION         0x0000
#define ADM_LOW_LATENCY_DEVICE_SESSION    0x2000
#define ADM_CMD_COPP_OPEN_MODE_OF_OPERATION_RX_PATH_COPP 1   /* = ADM_PATH_PLAYBACK */

#define NULL_COPP_TOPOLOGY                0x00010312u  /* :5516, used by Linux when ACDB has no topology */
#define DEFAULT_COPP_TOPOLOGY             0x00010314u  /* :5517 */

#define PCM_CHANNEL_FL                    1
#define PCM_CHANNEL_FR                    2
#define PCM_CHANNEL_FC                    3

#pragma pack(push, 1)
typedef struct adm_cmd_device_open_v5 { /* apr_audio-v2.h:293; src_port = dest_port = AFE port id */
    apr_hdr_t hdr;
    apr_u16   flags;                    /* ADM_LEGACY_DEVICE_SESSION */
    apr_u16   mode_of_operation;        /* 1 = RX */
    apr_u16   endpoint_id_1;            /* 0x9020 */
    apr_u16   endpoint_id_2;            /* 0xFFFF */
    apr_u32   topology_id;              /* NULL_COPP_TOPOLOGY */
    apr_u16   dev_num_channel;          /* 2 */
    apr_u16   bit_width;                /* 24 */
    apr_u32   sample_rate;              /* 48000 */
    apr_u8    dev_channel_mapping[8];   /* {FL, FR, 0...} */
} adm_cmd_device_open_v5_t;

typedef struct adm_cmd_rsp_device_open_v5 { /* :724, payload of ADM_CMDRSP_DEVICE_OPEN_V5 */
    apr_u32 status;
    apr_u16 copp_id;
    apr_u16 reserved;
} adm_cmd_rsp_device_open_v5_t;

typedef struct adm_cmd_matrix_map_routings_v5 { /* :179 */
    apr_hdr_t hdr;
    apr_u32   matrix_id;                /* 0 = AUDIO_RX */
    apr_u32   num_sessions;             /* 1 */
} adm_cmd_matrix_map_routings_v5_t;

typedef struct adm_session_map_node_v5 { /* :161, followed by u16 copp_id[num_copps], padded to 4 */
    apr_u16 session_id;                 /* ASM session (1..15) */
    apr_u16 num_copps;
} adm_session_map_node_v5_t;

/* Ready-made matrix map for 1 session -> 1 COPP. Linux allocates 4 bytes per COPP (q6adm.c:3677-3679). */
typedef struct adm_pkt_matrix_map_1 {
    adm_cmd_matrix_map_routings_v5_t route;
    adm_session_map_node_v5_t        node;
    apr_u16                          copp_id[2];   /* [0] = copp_id, [1] = 0 (padding) */
} adm_pkt_matrix_map_1_t;
#pragma pack(pop)

APR_STATIC_ASSERT(adm_open_v5, sizeof(adm_cmd_device_open_v5_t) == 48);
APR_STATIC_ASSERT(adm_map, sizeof(adm_pkt_matrix_map_1_t) == 36);

/* ======================================================================
 * 5. ASM (svc 7)
 *    Session port = (session_id << 8) | stream_id, session 1..15, stream 1.
 * ====================================================================== */
#define ASM_STREAM_CMD_CLOSE              0x00010BCDu  /* :8411 */
#define ASM_STREAM_CMD_FLUSH              0x00010BCEu  /* :8412 */
#define ASM_SESSION_CMD_PAUSE             0x00010BD3u  /* :7745 */
#define ASM_DATA_CMD_EOS                  0x00010BDBu  /* :7405 */
#define ASM_SESSION_EVENT_RX_UNDERFLOW    0x00010C17u  /* :7779 */
#define ASM_SESSION_EVENTX_OVERFLOW       0x00010C18u  /* :7780 */
#define ASM_DATA_EVENT_RENDERED_EOS       0x00010C1Cu  /* :7406 */
#define ASM_CMD_SHARED_MEM_MAP_REGIONS    0x00010D92u  /* :7680 */
#define ASM_CMDRSP_SHARED_MEM_MAP_REGIONS 0x00010D93u  /* :7681, payload u32 mem_map_handle */
#define ASM_CMD_SHARED_MEM_UNMAP_REGIONS  0x00010D94u  /* :7682 */
#define ASM_DATA_CMD_MEDIA_FMT_UPDATE_V2  0x00010D98u  /* :5972 */
#define ASM_DATA_EVENT_WRITE_DONE_V2      0x00010D99u  /* :7409 */
#define ASM_SESSION_CMD_RUN_V2            0x00010DAAu  /* :7693 */
#define ASM_DATA_CMD_WRITE_V2             0x00010DABu  /* :7271 */
#define ASM_STREAM_CMD_OPEN_WRITE_V3      0x00010DB3u  /* :7896 */

#define ASM_MEDIA_FMT_MULTI_CHANNEL_PCM_V2 0x00010DA5u /* :5956 */
#define ASM_MEDIA_FMT_MULTI_CHANNEL_PCM_V3 0x00010DDCu
#define ASM_MEDIA_FMT_MULTI_CHANNEL_PCM_V4 0x0001320Cu

#define ASM_LEGACY_STREAM_SESSION         0x00000000u
#define ASM_LOW_LATENCY_STREAM_SESSION    0x10000000u
#define ASM_END_POINT_DEVICE_MATRIX       0
#define ASM_STREAM_POSTPROCOPO_ID_NONE    0x00010C68u  /* :9087 = NULL_POPP_TOPOLOGY */
#define DEFAULT_POPP_TOPOLOGY             0x00010BE4u  /* :5518, Linux default without ACDB */
#define ASM_SESSION_CMD_RUN_STARTIME_RUN_IMMEDIATE 0

#define ADSP_MEMORY_MAP_EBI_POOL          0
#define ADSP_MEMORY_MAP_SHMEM8_4K_POOL    3            /* :5506, used by Linux for ASM buffers */
#define ADSP_MEMORY_MAP_PHYSICAL_MEMORY   0            /* property_flag bit0 */
#define ADSP_MEMORY_MAP_VIRTUAL_MEMORY    1

/* msm_audio_ion: address for ADSP = IOVA | (SID << 32), SID = 0x1801 & 0xF = 1 (msm_audio_ion.c:29,203,776-779). */
#define ELISH_AUDIO_SMMU_SID              0x1801
#define ELISH_AUDIO_SID_BITS_MSW          0x1          /* goes into *_addr_msw */

#pragma pack(push, 1)
typedef struct avs_cmd_shared_mem_map_regions { /* :5543, dest_port 0, followed by regions */
    apr_hdr_t hdr;
    apr_u16   mem_pool_id;              /* 3 */
    apr_u16   num_regions;              /* 1 */
    apr_u32   property_flag;            /* 0 */
} avs_cmd_shared_mem_map_regions_t;

typedef struct avs_shared_map_region_payload { /* :5590 */
    apr_u32 shm_addr_lsw;               /* 4K aligned */
    apr_u32 shm_addr_msw;               /* SID bits (1) or PA[35:32] */
    apr_u32 mem_size_bytes;             /* multiple of 4K */
} avs_shared_map_region_payload_t;

typedef struct asm_pkt_mmap_1 {
    avs_cmd_shared_mem_map_regions_t cmd;
    avs_shared_map_region_payload_t  region;
} asm_pkt_mmap_1_t;

typedef struct avs_cmd_shared_mem_unmap_regions { /* :5614 */
    apr_hdr_t hdr;
    apr_u32   mem_map_handle;
} avs_cmd_shared_mem_unmap_regions_t;

typedef struct asm_stream_cmd_open_write_v3 { /* :7907 */
    apr_hdr_t hdr;
    apr_u32   mode_flags;               /* ASM_LEGACY_STREAM_SESSION */
    apr_u16   sink_endpointype;         /* 0 = device matrix */
    apr_u16   bits_per_sample;          /* 16 or 24 */
    apr_u32   postprocopo_id;           /* ASM_STREAM_POSTPROCOPO_ID_NONE */
    apr_u32   dec_fmt_id;               /* ASM_MEDIA_FMT_MULTI_CHANNEL_PCM_V2 */
} asm_stream_cmd_open_write_v3_t;

typedef struct asm_multi_channel_pcm_fmt_blk_v2 { /* :6039, opcode ASM_DATA_CMD_MEDIA_FMT_UPDATE_V2 */
    apr_hdr_t hdr;
    apr_u32   fmt_blk_size;             /* = sizeof - 20 - 4 = 20 */
    apr_u16   num_channels;             /* 2 */
    apr_u16   bits_per_sample;          /* 16 (or 24 = MSB-aligned in 32-bit word) */
    apr_u32   sample_rate;              /* 48000 */
    apr_u16   is_signed;                /* 1 */
    apr_u16   reserved;
    apr_u8    channel_mapping[8];       /* {1,2,0,...} */
} asm_multi_channel_pcm_fmt_blk_v2_t;

typedef struct asm_session_cmd_run_v2 { /* :7706 */
    apr_hdr_t hdr;
    apr_u32   flags;                    /* 0 = run immediate */
    apr_u32   time_lsw;
    apr_u32   time_msw;
} asm_session_cmd_run_v2_t;

typedef struct asm_data_cmd_write_v2 {  /* :7273 */
    apr_hdr_t hdr;
    apr_u32   buf_addr_lsw;             /* same address space as the mapped region */
    apr_u32   buf_addr_msw;
    apr_u32   mem_map_handle;           /* from ASM_CMDRSP_SHARED_MEM_MAP_REGIONS */
    apr_u32   buf_size;                 /* bytes of valid data */
    apr_u32   seq_id;
    apr_u32   timestamp_lsw;
    apr_u32   timestamp_msw;
    apr_u32   flags;                    /* 0 = no timestamp (q6asm.c:9747) */
} asm_data_cmd_write_v2_t;

typedef struct asm_data_event_write_done_v2 { /* :7410, payload of ASM_DATA_EVENT_WRITE_DONE_V2 */
    apr_u32 buf_addr_lsw;
    apr_u32 buf_addr_msw;
    apr_u32 mem_map_handle;
    apr_u32 status;
} asm_data_event_write_done_v2_t;
#pragma pack(pop)

APR_STATIC_ASSERT(asm_mmap, sizeof(asm_pkt_mmap_1_t) == 40);
APR_STATIC_ASSERT(asm_open, sizeof(asm_stream_cmd_open_write_v3_t) == 36);
APR_STATIC_ASSERT(asm_fmt, sizeof(asm_multi_channel_pcm_fmt_blk_v2_t) == 44);
APR_STATIC_ASSERT(asm_run, sizeof(asm_session_cmd_run_v2_t) == 32);
APR_STATIC_ASSERT(asm_write, sizeof(asm_data_cmd_write_v2_t) == 52);

/* ======================================================================
 * 6. elish constants (see APR_PLAN.md section 1)
 * ====================================================================== */
#define ELISH_SPK_PORT          AFE_PORT_ID_TERTIARY_TDM_RX        /* 0x9020 */
#define ELISH_SPK_GROUP         AFE_GROUP_DEVICE_ID_TERTIARY_TDM_RX /* 0x9120 */
#define ELISH_TDM_RATE          48000
#define ELISH_TDM_SLOTS         8            /* kona.c TDM_MAX_SLOTS (not PSYCHE/DAGU) */
#define ELISH_TDM_SLOT_WIDTH    32           /* kona.c TDM_SLOT_WIDTH_BITS */
#define ELISH_TDM_BCLK_HZ       (ELISH_TDM_RATE * ELISH_TDM_SLOTS * ELISH_TDM_SLOT_WIDTH) /* 12288000 */
#define ELISH_TDM_GROUP_MASK    0xFF
#define ELISH_SPK_CHANNELS      2            /* mixer_paths: TERT_TDM_RX_0 Channels = Two */
#define ELISH_SPK_BITS          24           /* S24_LE */
#define ELISH_SPK_PORT_MASK     0x3          /* slot offsets {0,4} -> slots 0,1 */

/* TLMM (WEST tile), pinctrl-kona.c:20-26,1684-1693 */
#define ELISH_TLMM_BASE         0x0F000000u
#define ELISH_TLMM_GPIO_CFG(n)  (ELISH_TLMM_BASE + 0x00100000u + 0x1000u * (n))
#define ELISH_TLMM_GPIO_IO(n)   (ELISH_TLMM_GPIO_CFG(n) + 4)
/* CFG bits: [1:0] pull (0 none,1 down,2 keeper,3 up), [5:2] func, [8:6] drv (mA/2-1), [9] OE */
#define ELISH_TLMM_CFG(func, drv_ma, oe) ((((func) & 0xF) << 2) | ((((drv_ma) / 2 - 1) & 0x7) << 6) | ((oe) ? (1u << 9) : 0))

#endif /* ELISH_APR_MSGS_H */
