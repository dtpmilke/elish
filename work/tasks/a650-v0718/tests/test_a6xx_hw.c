#include "../src/a6xx_hw.h"

#include <stdio.h>
#include <string.h>

#define CHECK(expr) do { \
    if (!(expr)) { \
        fprintf(stderr, "FAIL: %s:%d: %s\n", __FILE__, __LINE__, #expr); \
        return 1; \
    } \
} while (0)

static int test_profiles(void)
{
    const A6xxProfile *a640 = a6xx_profile_for_gpu(A6XX_GPU_A640);
    const A6xxProfile *a650 = a6xx_profile_for_gpu(A6XX_GPU_A650);
    const A6xxProfile *a660 = a6xx_profile_for_gpu(A6XX_GPU_A660);
    const A6xxProfile *a690 = a6xx_profile_for_gpu(A6XX_GPU_A690);
    CHECK(a640 != NULL && a640->register_family == A6XX_REGFAMILY_A640);
    CHECK(a650 != NULL && a650->register_family == A6XX_REGFAMILY_A650);
    CHECK(a660 != NULL && a660->register_family == A6XX_REGFAMILY_A660);
    CHECK(a690 != NULL && a690->register_family == A6XX_REGFAMILY_A690);
    CHECK(strcmp(a650->gmu_firmware, "qcom/a650_gmu.bin") == 0);
    CHECK(strcmp(a650->sqe_firmware, "qcom/a650_sqe.fw") == 0);
    CHECK(strcmp(a650->zap_firmware, "qcom/a650_zap.mdt") == 0);
    CHECK(strcmp(a640->gmu_firmware, "qcom/a640_gmu.bin") == 0);
    CHECK(strcmp(a640->sqe_firmware, "qcom/a630_sqe.fw") == 0);
    CHECK(strcmp(a640->zap_firmware, "qcom/a640_zap.mdt") == 0);
    CHECK(strcmp(a660->gmu_firmware, "qcom/a660_gmu.bin") == 0);
    CHECK(strcmp(a660->sqe_firmware, "qcom/a660_sqe.fw") == 0);
    CHECK(strcmp(a660->zap_firmware, "qcom/a660_zap.mdt") == 0);
    CHECK(strcmp(a690->gmu_firmware, "qcom/a660_gmu.bin") == 0);
    CHECK(a690->has_dedicated_hwcg != 0);
    CHECK(a690->has_dedicated_protected_regs != 0);
    CHECK(a6xx_profile_for_gpu((A6xxGpuId)999) == NULL);
    return 0;
}

static int test_ring(void)
{
    uint32_t storage[8] = {0};
    uint32_t first[] = {1, 2, 3, 4, 5};
    uint32_t second[] = {6, 7, 8, 9};
    uint32_t too_big[9] = {0};
    A6xxDevice device;
    uint64_t fence1 = 0;
    uint64_t fence2 = 0;
    CHECK(a6xx_device_init(&device, A6XX_GPU_A650, storage, 8) == 0);
    CHECK(a6xx_ring_submit(&device, first, 5, &fence1) == 0);
    CHECK(fence1 == 1 && device.ring.write_pos == 5);
    CHECK(a6xx_ring_submit(&device, second, 4, &fence2) == -2);
    CHECK(a6xx_ring_retire(&device, fence1) == 0);
    CHECK(a6xx_ring_submit(&device, second, 4, &fence2) == 0);
    CHECK(fence2 == 2 && device.ring.write_pos == 1);
    CHECK(a6xx_fence_is_complete(&device, 1, fence1) != 0);
    CHECK(a6xx_fence_is_complete(&device, 1, fence2) == 0);
    CHECK(a6xx_fence_is_complete(&device, 2, fence2) != 0);
    CHECK(a6xx_ring_retire(&device, fence2) == 0);
    CHECK(a6xx_ring_submit(&device, too_big, 9, &fence2) == -2);
    CHECK(storage[0] == 9 && storage[5] == 6 && storage[6] == 7 && storage[7] == 8);
    CHECK(a6xx_ring_retire(&device, fence1) == -2);
    CHECK(a6xx_ring_retire(&device, fence2 + 1) == -2);
    CHECK(a6xx_fence_is_complete(&device, fence2 + 1, fence2) == 0);

    {
        A6xxDevice exhausted = device;
        exhausted.ring.next_fence = UINT64_MAX;
        CHECK(a6xx_ring_submit(&exhausted, first, 1, &fence2) == -3);
    }

    {
        A6xxDevice invalid = device;
        invalid.ring.words = NULL;
        CHECK(a6xx_ring_submit(&invalid, first, 1, &fence2) == -1);
        invalid = device;
        invalid.ring.write_pos = invalid.ring.capacity;
        CHECK(a6xx_ring_submit(&invalid, first, 1, &fence2) == -1);
    }

    {
        uint32_t partial_storage[8] = {0};
        uint32_t short_cmd[] = {10, 11, 12, 13};
        uint32_t wrapped_cmd[] = {14, 15};
        uint32_t final_cmd[] = {16, 17, 18, 19};
        A6xxDevice partial;
        uint64_t first_partial = 0;
        uint64_t second_partial = 0;
        uint64_t third_partial = 0;
        CHECK(a6xx_device_init(&partial, A6XX_GPU_A650, partial_storage, 8) == 0);
        CHECK(a6xx_ring_submit(&partial, short_cmd, 4, &first_partial) == 0);
        CHECK(a6xx_ring_submit(&partial, wrapped_cmd, 2, &second_partial) == 0);
        CHECK(partial.ring.used_words == 6 && partial.ring.submission_count == 2);
        CHECK(a6xx_ring_retire(&partial, first_partial) == 0);
        CHECK(partial.ring.read_pos == 4 && partial.ring.used_words == 2);
        CHECK(partial.ring.submission_count == 1);
        CHECK(a6xx_ring_submit(&partial, final_cmd, 4, &third_partial) == 0);
        CHECK(partial.ring.write_pos == 2 && partial.ring.used_words == 6);
        CHECK(a6xx_ring_retire(&partial, second_partial) == 0);
        CHECK(partial.ring.read_pos == 6 && partial.ring.used_words == 4);
        CHECK(a6xx_ring_retire(&partial, third_partial) == 0);
        CHECK(partial.ring.read_pos == 2 && partial.ring.used_words == 0);
        CHECK(partial.ring.submission_count == 0);
        CHECK(a6xx_fence_is_complete(&partial, first_partial, third_partial) != 0);
        CHECK(a6xx_ring_retire(&partial, first_partial) == -2);
    }
    return 0;
}

int main(void)
{
    CHECK(test_profiles() == 0);
    CHECK(test_ring() == 0);
    puts("PASS: A6xx profile and ring tests");
    return 0;
}
