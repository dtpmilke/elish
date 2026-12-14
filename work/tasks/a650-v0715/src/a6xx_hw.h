#ifndef ELISH_A6XX_HW_H
#define ELISH_A6XX_HW_H

#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

typedef enum A6xxGpuId {
    A6XX_GPU_A640 = 640,
    A6XX_GPU_A650 = 650,
    A6XX_GPU_A660 = 660,
    A6XX_GPU_A690 = 690,
} A6xxGpuId;

typedef enum A6xxRegisterFamily {
    A6XX_REGFAMILY_A640 = 1,
    A6XX_REGFAMILY_A650 = 2,
    A6XX_REGFAMILY_A660 = 3,
    A6XX_REGFAMILY_A690 = 4,
} A6xxRegisterFamily;

typedef struct A6xxProfile {
    A6xxGpuId gpu_id;
    A6xxRegisterFamily register_family;
    const char *gmu_firmware;
    const char *sqe_firmware;
    const char *zap_firmware;
    uint8_t has_dedicated_hwcg;
    uint8_t has_dedicated_protected_regs;
} A6xxProfile;

#define A6XX_RING_MAX_SUBMISSIONS 64

typedef struct A6xxSubmission {
    uint64_t fence;
    size_t word_count;
} A6xxSubmission;

typedef struct A6xxRing {
    uint32_t *words;
    size_t capacity;
    size_t read_pos;
    size_t write_pos;
    size_t used_words;
    uint64_t next_fence;
    uint64_t last_submitted_fence;
    uint64_t completed_fence;
    A6xxSubmission submissions[A6XX_RING_MAX_SUBMISSIONS];
    size_t submission_count;
} A6xxRing;

typedef struct A6xxDevice {
    const A6xxProfile *profile;
    A6xxRing ring;
} A6xxDevice;

const A6xxProfile *a6xx_profile_for_gpu(A6xxGpuId gpu_id);
int a6xx_device_init(A6xxDevice *device, A6xxGpuId gpu_id,
                     uint32_t *ring_words, size_t ring_capacity);
int a6xx_ring_submit(A6xxDevice *device, const uint32_t *commands,
                     size_t command_count, uint64_t *fence_out);
int a6xx_ring_retire(A6xxDevice *device, uint64_t completed_fence);
int a6xx_fence_is_complete(const A6xxDevice *device, uint64_t completed_fence,
                           uint64_t fence);

#ifdef __cplusplus
}

#endif

#endif
