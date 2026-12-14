/*
 * aud_pkts.h — сборка APR-пакетов этапа 1a/1b (AVCS, AFE TERT TDM RX 0x9020, DTMF).
 * Чистый C без WDK: тот же файл собирается на хосте (test_pkts.c) и сверяется с hex-дампами APR_PLAN.md.
 * Каждая функция заполняет buf и возвращает длину пакета; token ставит вызывающий.
 */
#ifndef ELISH_AUD_PKTS_H
#define ELISH_AUD_PKTS_H
#include "apr_msgs.h"

#define AUD_ZERO(p, n) do { unsigned char *z_ = (unsigned char *)(p); unsigned z_n = (unsigned)(n); while (z_n--) *z_++ = 0; } while (0)

static __inline unsigned aud_hdr_only(void *buf, apr_u8 svc, apr_u32 opcode)
{
    AUD_ZERO(buf, sizeof(apr_hdr_t));
    apr_hdr_init((apr_hdr_t *)buf, svc, 0, 0, 0, opcode, sizeof(apr_hdr_t));
    return sizeof(apr_hdr_t);
}

/* B1: AFE_SVC_CMD_SET_PARAM / CLOCK_SET, TER_TDM_IBIT */
static __inline unsigned aud_clock_set(void *buf, apr_u32 freq, apr_u32 enable)
{
    afe_pkt_clock_set_t *p = (afe_pkt_clock_set_t *)buf;
    AUD_ZERO(p, sizeof(*p));
    apr_hdr_init(&p->cmd.hdr, APR_SVC_AFE, 0, 0, 0, AFE_SVC_CMD_SET_PARAM, sizeof(*p));
    p->cmd.payload_size = sizeof(p->ph) + sizeof(p->clk);
    p->ph.module_id = AFE_MODULE_CLOCK_SET;
    p->ph.param_id = AFE_PARAM_ID_CLOCK_SET;
    p->ph.param_size = sizeof(p->clk);
    p->clk.clk_set_minor_version = AFE_API_VERSION_CLOCK_SET;
    p->clk.clk_id = Q6AFE_LPASS_CLK_ID_TER_TDM_IBIT;
    p->clk.clk_freq_in_hz = freq;
    p->clk.clk_attri = Q6AFE_LPASS_CLK_ATTRIBUTE_INVERT_COUPLE_NO;
    p->clk.clk_root = Q6AFE_LPASS_CLK_ROOT_DEFAULT;
    p->clk.enable = enable;
    return sizeof(*p);
}

/* B2: AFE_SVC_CMD_SET_PARAM / GROUP_DEVICE_TDM_CONFIG */
static __inline unsigned aud_group_cfg(void *buf)
{
    afe_pkt_group_tdm_cfg_t *p = (afe_pkt_group_tdm_cfg_t *)buf;
    int i;
    AUD_ZERO(p, sizeof(*p));
    apr_hdr_init(&p->cmd.hdr, APR_SVC_AFE, 0, 0, 0, AFE_SVC_CMD_SET_PARAM, sizeof(*p));
    p->cmd.payload_size = sizeof(p->ph) + sizeof(p->cfg);
    p->ph.module_id = AFE_MODULE_GROUP_DEVICE;
    p->ph.param_id = AFE_PARAM_ID_GROUP_DEVICE_TDM_CONFIG;
    p->ph.param_size = sizeof(p->cfg);
    p->cfg.group_device_cfg_minor_version = AFE_API_VERSION_GROUP_DEVICE_TDM_CONFIG;
    p->cfg.group_id = ELISH_SPK_GROUP;
    for (i = 0; i < AFE_GROUP_DEVICE_NUM_PORTS; i++) p->cfg.port_id[i] = AFE_PORT_INVALID;
    p->cfg.port_id[0] = AFE_PORT_ID_TERTIARY_TDM_RX;
    p->cfg.port_id[1] = AFE_PORT_ID_TERTIARY_TDM_RX_1;
    p->cfg.num_channels = ELISH_TDM_SLOTS;
    p->cfg.sample_rate = ELISH_TDM_RATE;
    p->cfg.bit_width = ELISH_TDM_SLOT_WIDTH;
    p->cfg.nslots_per_frame = ELISH_TDM_SLOTS;
    p->cfg.slot_width = ELISH_TDM_SLOT_WIDTH;
    p->cfg.slot_mask = ELISH_TDM_GROUP_MASK;
    return sizeof(*p);
}

/* B4: AFE_SVC_CMD_SET_PARAM / GROUP_DEVICE_ENABLE */
static __inline unsigned aud_group_enable(void *buf, apr_u16 enable)
{
    afe_pkt_group_enable_t *p = (afe_pkt_group_enable_t *)buf;
    AUD_ZERO(p, sizeof(*p));
    apr_hdr_init(&p->cmd.hdr, APR_SVC_AFE, 0, 0, 0, AFE_SVC_CMD_SET_PARAM, sizeof(*p));
    p->cmd.payload_size = sizeof(p->ph) + sizeof(p->en);
    p->ph.module_id = AFE_MODULE_GROUP_DEVICE;
    p->ph.param_id = AFE_PARAM_ID_GROUP_DEVICE_ENABLE;
    p->ph.param_size = sizeof(p->en);
    p->en.group_id = ELISH_SPK_GROUP;
    p->en.enable = enable;
    return sizeof(*p);
}

/* B5: AFE_PORT_CMD_SET_PARAM_V2 / TDM_CONFIG, порт 0x9020 */
static __inline unsigned aud_port_tdm_cfg(void *buf)
{
    afe_pkt_tdm_cfg_t *p = (afe_pkt_tdm_cfg_t *)buf;
    AUD_ZERO(p, sizeof(*p));
    apr_hdr_init(&p->cmd.hdr, APR_SVC_AFE, 0, 0, 0, AFE_PORT_CMD_SET_PARAM_V2, sizeof(*p));
    p->cmd.port_id = ELISH_SPK_PORT;
    p->cmd.payload_size = sizeof(p->ph) + sizeof(p->tdm);
    p->ph.module_id = AFE_MODULE_AUDIO_DEV_INTERFACE;
    p->ph.param_id = AFE_PARAM_ID_TDM_CONFIG;
    p->ph.param_size = sizeof(p->tdm);
    p->tdm.tdm_cfg_minor_version = AFE_API_VERSION_TDM_CONFIG;
    p->tdm.num_channels = ELISH_SPK_CHANNELS;
    p->tdm.sample_rate = ELISH_TDM_RATE;
    p->tdm.bit_width = ELISH_SPK_BITS;
    p->tdm.data_format = AFE_LINEAR_PCM_DATA;
    p->tdm.sync_mode = AFE_PORT_TDM_SHORT_SYNC_BIT_MODE;
    p->tdm.sync_src = AFE_PORT_TDM_SYNC_SRC_INTERNAL;
    p->tdm.nslots_per_frame = ELISH_TDM_SLOTS;
    p->tdm.ctrl_data_out_enable = AFE_PORT_TDM_CTRL_DATA_OE_DISABLE;
    p->tdm.ctrl_invert_sync_pulse = AFE_PORT_TDM_SYNC_INVERT;
    p->tdm.ctrl_sync_data_delay = AFE_PORT_TDM_DATA_DELAY_1_BCLK_CYCLE;
    p->tdm.slot_width = ELISH_TDM_SLOT_WIDTH;
    p->tdm.slot_mask = ELISH_SPK_PORT_MASK;
    return sizeof(*p);
}

/* B6: AFE_PORT_CMD_SET_PARAM_V2 / PORT_SLOT_MAPPING_CONFIG; v2 = AFE API >= 3 */
static __inline unsigned aud_slot_map(void *buf, int v2)
{
    int i;
    if (!v2) {
        afe_pkt_slot_map_v1_t *p = (afe_pkt_slot_map_v1_t *)buf;
        AUD_ZERO(p, sizeof(*p));
        apr_hdr_init(&p->cmd.hdr, APR_SVC_AFE, 0, 0, 0, AFE_PORT_CMD_SET_PARAM_V2, sizeof(*p));
        p->cmd.port_id = ELISH_SPK_PORT;
        p->cmd.payload_size = sizeof(p->ph) + sizeof(p->map);
        p->ph.module_id = AFE_MODULE_TDM;
        p->ph.param_id = AFE_PARAM_ID_PORT_SLOT_MAPPING_CONFIG;
        p->ph.param_size = sizeof(p->map);
        p->map.minor_version = AFE_API_VERSION_SLOT_MAPPING_CONFIG;
        p->map.num_channel = ELISH_SPK_CHANNELS;
        p->map.bitwidth = ELISH_SPK_BITS;
        p->map.data_align_type = AFE_SLOT_MAPPING_DATA_ALIGN_MSB;
        for (i = 0; i < AFE_PORT_MAX_AUDIO_CHAN_CNT; i++) p->map.offset[i] = AFE_SLOT_MAPPING_OFFSET_INVALID;
        p->map.offset[0] = 0; p->map.offset[1] = 4;
        return sizeof(*p);
    } else {
        afe_pkt_slot_map_v2_t *p = (afe_pkt_slot_map_v2_t *)buf;
        AUD_ZERO(p, sizeof(*p));
        apr_hdr_init(&p->cmd.hdr, APR_SVC_AFE, 0, 0, 0, AFE_PORT_CMD_SET_PARAM_V2, sizeof(*p));
        p->cmd.port_id = ELISH_SPK_PORT;
        p->cmd.payload_size = sizeof(p->ph) + sizeof(p->map);
        p->ph.module_id = AFE_MODULE_TDM;
        p->ph.param_id = AFE_PARAM_ID_PORT_SLOT_MAPPING_CONFIG;
        p->ph.param_size = sizeof(p->map);
        p->map.minor_version = AFE_API_VERSION_SLOT_MAPPING_CONFIG_V2;
        p->map.num_channel = ELISH_SPK_CHANNELS;
        p->map.bitwidth = ELISH_SPK_BITS;
        p->map.data_align_type = AFE_SLOT_MAPPING_DATA_ALIGN_MSB;
        for (i = 0; i < AFE_PORT_MAX_AUDIO_CHAN_CNT_V2; i++) p->map.offset[i] = AFE_SLOT_MAPPING_OFFSET_INVALID;
        p->map.offset[0] = 0; p->map.offset[1] = 4;
        return sizeof(*p);
    }
}

/* B8 / D: AFE_PORT_CMD_DEVICE_START / STOP */
static __inline unsigned aud_port_cmd(void *buf, apr_u32 opcode)
{
    afe_port_cmd_device_start_t *p = (afe_port_cmd_device_start_t *)buf;
    AUD_ZERO(p, sizeof(*p));
    apr_hdr_init(&p->hdr, APR_SVC_AFE, 0, 0, 0, opcode, sizeof(*p));
    p->port_id = ELISH_SPK_PORT;
    return sizeof(*p);
}

/* 1b: AFE_PORTS_CMD_DTMF_CTL; ms = -1 непрерывно, 0 стоп */
static __inline unsigned aud_dtmf(void *buf, apr_s64 ms, apr_u16 hi, apr_u16 lo, apr_u16 gain)
{
    afe_dtmf_generation_command_t *p = (afe_dtmf_generation_command_t *)buf;
    AUD_ZERO(p, sizeof(*p));
    apr_hdr_init(&p->hdr, APR_SVC_AFE, 0, 0, 0, AFE_PORTS_CMD_DTMF_CTL, sizeof(*p));
    p->duration_in_ms = ms;
    p->high_freq = hi;
    p->low_freq = lo;
    p->gain = gain;
    p->num_ports = 1;
    p->port_ids = ELISH_SPK_PORT;
    return sizeof(*p);
}

/* ===================== этап 2: ASM/ADM ===================== */
#define AUD_ASM_SESSION   1
#define AUD_ASM_PORT      ((AUD_ASM_SESSION << 8) | 1)

/* C1: ASM_CMD_SHARED_MEM_MAP_REGIONS, порты 0/0, один регион */
static __inline unsigned aud_asm_mmap(void *buf, apr_u32 lsw, apr_u32 msw, apr_u32 size)
{
    asm_pkt_mmap_1_t *p = (asm_pkt_mmap_1_t *)buf;
    AUD_ZERO(p, sizeof(*p));
    apr_hdr_init(&p->cmd.hdr, APR_SVC_ASM, 0, 0, 0, ASM_CMD_SHARED_MEM_MAP_REGIONS, sizeof(*p));
    p->cmd.mem_pool_id = ADSP_MEMORY_MAP_SHMEM8_4K_POOL;
    p->cmd.num_regions = 1;
    p->cmd.property_flag = ADSP_MEMORY_MAP_PHYSICAL_MEMORY;
    p->region.shm_addr_lsw = lsw;
    p->region.shm_addr_msw = msw;
    p->region.mem_size_bytes = size;
    return sizeof(*p);
}
static __inline unsigned aud_asm_unmap(void *buf, apr_u32 handle)
{
    avs_cmd_shared_mem_unmap_regions_t *p = (avs_cmd_shared_mem_unmap_regions_t *)buf;
    AUD_ZERO(p, sizeof(*p));
    apr_hdr_init(&p->hdr, APR_SVC_ASM, 0, 0, 0, ASM_CMD_SHARED_MEM_UNMAP_REGIONS, sizeof(*p));
    p->mem_map_handle = handle;
    return sizeof(*p);
}
/* C2: ASM_STREAM_CMD_OPEN_WRITE_V3 */
static __inline unsigned aud_asm_open_write(void *buf, apr_u16 bits, apr_u32 popp)
{
    asm_stream_cmd_open_write_v3_t *p = (asm_stream_cmd_open_write_v3_t *)buf;
    AUD_ZERO(p, sizeof(*p));
    apr_hdr_init(&p->hdr, APR_SVC_ASM, AUD_ASM_PORT, AUD_ASM_PORT, 0, ASM_STREAM_CMD_OPEN_WRITE_V3, sizeof(*p));
    p->mode_flags = ASM_LEGACY_STREAM_SESSION;
    p->sink_endpointype = ASM_END_POINT_DEVICE_MATRIX;
    p->bits_per_sample = bits;
    p->postprocopo_id = popp;
    p->dec_fmt_id = ASM_MEDIA_FMT_MULTI_CHANNEL_PCM_V2;
    return sizeof(*p);
}
/* C3: ADM_CMD_DEVICE_OPEN_V5, src = dest = AFE-порт */
static __inline unsigned aud_adm_open(void *buf)
{
    adm_cmd_device_open_v5_t *p = (adm_cmd_device_open_v5_t *)buf;
    AUD_ZERO(p, sizeof(*p));
    apr_hdr_init(&p->hdr, APR_SVC_ADM, ELISH_SPK_PORT, ELISH_SPK_PORT, 0, ADM_CMD_DEVICE_OPEN_V5, sizeof(*p));
    p->flags = ADM_LEGACY_DEVICE_SESSION;
    p->mode_of_operation = ADM_CMD_COPP_OPEN_MODE_OF_OPERATION_RX_PATH_COPP;
    p->endpoint_id_1 = ELISH_SPK_PORT;
    p->endpoint_id_2 = AFE_PORT_INVALID;
    p->topology_id = NULL_COPP_TOPOLOGY;
    p->dev_num_channel = ELISH_SPK_CHANNELS;
    p->bit_width = ELISH_SPK_BITS;
    p->sample_rate = ELISH_TDM_RATE;
    p->dev_channel_mapping[0] = PCM_CHANNEL_FL;
    p->dev_channel_mapping[1] = PCM_CHANNEL_FR;
    return sizeof(*p);
}
static __inline unsigned aud_adm_close(void *buf, apr_u16 copp)
{
    apr_hdr_t *h = (apr_hdr_t *)buf;
    AUD_ZERO(h, sizeof(*h));
    apr_hdr_init(h, APR_SVC_ADM, ELISH_SPK_PORT, copp, 0, ADM_CMD_DEVICE_CLOSE_V5, sizeof(*h));
    return sizeof(*h);
}
/* C4: ADM_CMD_MATRIX_MAP_ROUTINGS_V5, сессия ASM → COPP */
static __inline unsigned aud_adm_map(void *buf, apr_u16 copp)
{
    adm_pkt_matrix_map_1_t *p = (adm_pkt_matrix_map_1_t *)buf;
    AUD_ZERO(p, sizeof(*p));
    apr_hdr_init(&p->route.hdr, APR_SVC_ADM, 0, 0, 0, ADM_CMD_MATRIX_MAP_ROUTINGS_V5, sizeof(*p));
    p->route.matrix_id = ADM_MATRIX_ID_AUDIO_RX;
    p->route.num_sessions = 1;
    p->node.session_id = AUD_ASM_SESSION;
    p->node.num_copps = 1;
    p->copp_id[0] = copp;
    return sizeof(*p);
}
/* C5: ASM_DATA_CMD_MEDIA_FMT_UPDATE_V2 (PCM v2) */
static __inline unsigned aud_asm_fmt(void *buf, apr_u16 bits)
{
    asm_multi_channel_pcm_fmt_blk_v2_t *p = (asm_multi_channel_pcm_fmt_blk_v2_t *)buf;
    AUD_ZERO(p, sizeof(*p));
    apr_hdr_init(&p->hdr, APR_SVC_ASM, AUD_ASM_PORT, AUD_ASM_PORT, 0, ASM_DATA_CMD_MEDIA_FMT_UPDATE_V2, sizeof(*p));
    p->fmt_blk_size = sizeof(*p) - sizeof(apr_hdr_t) - 4;
    p->num_channels = 2;
    p->bits_per_sample = bits;
    p->sample_rate = ELISH_TDM_RATE;
    p->is_signed = 1;
    p->channel_mapping[0] = PCM_CHANNEL_FL;
    p->channel_mapping[1] = PCM_CHANNEL_FR;
    return sizeof(*p);
}
/* C6: ASM_SESSION_CMD_RUN_V2 immediate */
static __inline unsigned aud_asm_run(void *buf)
{
    asm_session_cmd_run_v2_t *p = (asm_session_cmd_run_v2_t *)buf;
    AUD_ZERO(p, sizeof(*p));
    apr_hdr_init(&p->hdr, APR_SVC_ASM, AUD_ASM_PORT, AUD_ASM_PORT, 0, ASM_SESSION_CMD_RUN_V2, sizeof(*p));
    p->flags = ASM_SESSION_CMD_RUN_STARTIME_RUN_IMMEDIATE;
    return sizeof(*p);
}
/* C7: ASM_DATA_CMD_WRITE_V2 */
static __inline unsigned aud_asm_write(void *buf, apr_u32 lsw, apr_u32 msw, apr_u32 handle, apr_u32 size, apr_u32 seq)
{
    asm_data_cmd_write_v2_t *p = (asm_data_cmd_write_v2_t *)buf;
    AUD_ZERO(p, sizeof(*p));
    apr_hdr_init(&p->hdr, APR_SVC_ASM, AUD_ASM_PORT, AUD_ASM_PORT, 0, ASM_DATA_CMD_WRITE_V2, sizeof(*p));
    p->buf_addr_lsw = lsw;
    p->buf_addr_msw = msw;
    p->mem_map_handle = handle;
    p->buf_size = size;
    p->seq_id = seq;
    return sizeof(*p);
}
/* D: ASM_STREAM_CMD_CLOSE */
static __inline unsigned aud_asm_close(void *buf)
{
    apr_hdr_t *h = (apr_hdr_t *)buf;
    AUD_ZERO(h, sizeof(*h));
    apr_hdr_init(h, APR_SVC_ASM, AUD_ASM_PORT, AUD_ASM_PORT, 0, ASM_STREAM_CMD_CLOSE, sizeof(*h));
    return sizeof(*h);
}

#endif
