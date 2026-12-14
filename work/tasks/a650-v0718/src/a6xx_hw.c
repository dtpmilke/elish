#include "a6xx_hw.h"

#include <limits.h>
#include <string.h>

static const A6xxProfile g_profiles[] = {
    { A6XX_GPU_A640, A6XX_REGFAMILY_A640, "qcom/a640_gmu.bin", "qcom/a630_sqe.fw", "qcom/a640_zap.mdt", 0, 0 },
    { A6XX_GPU_A650, A6XX_REGFAMILY_A650, "qcom/a650_gmu.bin", "qcom/a650_sqe.fw", "qcom/a650_zap.mdt", 0, 0 },
    { A6XX_GPU_A660, A6XX_REGFAMILY_A660, "qcom/a660_gmu.bin", "qcom/a660_sqe.fw", "qcom/a660_zap.mdt", 0, 0 },
    { A6XX_GPU_A690, A6XX_REGFAMILY_A690, "qcom/a660_gmu.bin", "qcom/a660_sqe.fw", "qcom/a690_zap.mdt", 1, 1 },
};

const A6xxProfile *a6xx_profile_for_gpu(A6xxGpuId gpu_id)
{
    size_t i;
    for (i = 0; i < sizeof(g_profiles) / sizeof(g_profiles[0]); ++i) {
        if (g_profiles[i].gpu_id == gpu_id)
            return &g_profiles[i];
    }
    return NULL;
}

int a6xx_device_init(A6xxDevice *device, A6xxGpuId gpu_id,
                     uint32_t *ring_words, size_t ring_capacity)
{
    const A6xxProfile *profile;
    if (device == NULL || ring_words == NULL || ring_capacity < 2)
        return -1;
    profile = a6xx_profile_for_gpu(gpu_id);
    if (profile == NULL)
        return -2;
    memset(device, 0, sizeof(*device));
    device->profile = profile;
    device->ring.words = ring_words;
    device->ring.capacity = ring_capacity;
    device->ring.next_fence = 1;
    return 0;
}

int a6xx_ring_submit(A6xxDevice *device, const uint32_t *commands,
                     size_t command_count, uint64_t *fence_out)
{
    size_t first_part;
    uint64_t fence;
    if (device == NULL || commands == NULL || fence_out == NULL ||
        device->ring.words == NULL || device->ring.capacity < 2 ||
        device->ring.write_pos >= device->ring.capacity ||
        device->ring.read_pos >= device->ring.capacity ||
        device->ring.used_words > device->ring.capacity ||
        device->ring.submission_count > A6XX_RING_MAX_SUBMISSIONS)
        return -1;
    if (command_count == 0 || command_count > device->ring.capacity -
                               device->ring.used_words ||
        device->ring.submission_count == A6XX_RING_MAX_SUBMISSIONS)
        return -2;
    if (device->ring.next_fence == UINT64_MAX)
        return -3;
    first_part = device->ring.capacity - device->ring.write_pos;
    if (first_part > command_count)
        first_part = command_count;
    memcpy(device->ring.words + device->ring.write_pos,
           commands, first_part * sizeof(uint32_t));
    if (first_part != command_count) {
        memcpy(device->ring.words, commands + first_part,
               (command_count - first_part) * sizeof(uint32_t));
    }
    device->ring.write_pos = (device->ring.write_pos + command_count) %
                             device->ring.capacity;
    device->ring.used_words += command_count;
    fence = device->ring.next_fence++;
    device->ring.last_submitted_fence = fence;
    device->ring.submissions[device->ring.submission_count].fence = fence;
    device->ring.submissions[device->ring.submission_count].word_count = command_count;
    ++device->ring.submission_count;
    *fence_out = fence;
    return 0;
}

int a6xx_ring_retire(A6xxDevice *device, uint64_t completed_fence)
{
    if (device == NULL || device->ring.words == NULL ||
        device->ring.capacity < 2 || device->ring.write_pos >= device->ring.capacity ||
        device->ring.read_pos >= device->ring.capacity ||
        device->ring.used_words > device->ring.capacity ||
        device->ring.submission_count > A6XX_RING_MAX_SUBMISSIONS)
        return -1;
    if (completed_fence < device->ring.completed_fence ||
        completed_fence > device->ring.last_submitted_fence)
        return -2;

    device->ring.completed_fence = completed_fence;
    while (device->ring.submission_count != 0 &&
           device->ring.submissions[0].fence <= completed_fence) {
        const size_t words = device->ring.submissions[0].word_count;
        if (words == 0 || words > device->ring.used_words)
            return -1;
        device->ring.read_pos = (device->ring.read_pos + words) %
                                device->ring.capacity;
        device->ring.used_words -= words;
        --device->ring.submission_count;
        if (device->ring.submission_count != 0) {
            memmove(&device->ring.submissions[0],
                    &device->ring.submissions[1],
                    device->ring.submission_count * sizeof(device->ring.submissions[0]));
        }
    }
    return 0;
}

int a6xx_fence_is_complete(const A6xxDevice *device, uint64_t completed_fence,
                           uint64_t fence)
{
    uint64_t effective_completed;
    if (device == NULL || fence == 0 ||
        completed_fence > device->ring.last_submitted_fence ||
        fence > device->ring.last_submitted_fence)
        return 0;
    effective_completed = completed_fence > device->ring.completed_fence ?
                          completed_fence : device->ring.completed_fence;
    return effective_completed >= fence;
}
