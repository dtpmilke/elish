#include "a650_render_platform.h"
#include "a650_windows_io.h"

static NTSTATUS ResourceFailure(const char *phase, NTSTATUS status)
{
    DbgPrintEx(DPFLTR_IHVVIDEO_ID, DPFLTR_ERROR_LEVEL,
               "ELISH_A650_START phase=%s status=0x%08lx\n", phase, (ULONG)status);
    return status;
}

NTSTATUS ElishAcquireA650Port(PDRIVER_OBJECT driver, const DXGK_DEVICE_INFO *info,
                             const DXGKRNL_INTERFACE *dxgk, A650HardwarePort *port,
                             ElishA650DriverFirmware *owner)
{
    ElishA650RegisterOps registers;
    ElishA650DmaOps dma_ops;
    if (!port || !owner || !info)
        return STATUS_INVALID_PARAMETER;
    RtlZeroMemory(port, sizeof(*port));

    NTSTATUS status = ElishGetA650RegisterOps(dxgk, info->TranslatedResourceList, &registers);
    if (!NT_SUCCESS(status))
        return ResourceFailure("translated-resources", status);
    ULONG gfx_index;
    status = ElishFindA650GfxInterruptCandidate(info->TranslatedResourceList, &gfx_index);
    if (!NT_SUCCESS(status))
        return ResourceFailure("gfx-resource-profile", status);
    /* Validate the furthest GMU readiness register before the DMA preflight. */
    ULONG offset;
    status = ElishA650GmuOffset(&registers.resources, A650_GMU_AHB_FENCE_STATUS, &offset);
    if (!NT_SUCCESS(status))
        return ResourceFailure("gmu-register-range", status);
    status = ElishGetA650DmaOps(dxgk, &dma_ops);
    if (!NT_SUCCESS(status))
        return ResourceFailure("dma-interface", status);
    status = ElishAcquireDriverFirmware(driver, owner);
    if (!NT_SUCCESS(status))
        return ResourceFailure("driverstore-firmware", status);

    status = ElishProbeGpuSmmuInterface();
    if (!NT_SUCCESS(status)) {
        ElishReleaseDriverFirmware(owner);
        return ResourceFailure("smmu-provider-discovery", status);
    }

    /* An index in this profile does not authorize an ISR or MMIO. */
    ElishReleaseDriverFirmware(owner);
    DbgPrintEx(DPFLTR_IHVVIDEO_ID, DPFLTR_ERROR_LEVEL,
               "ELISH_A650_START phase=platform-power-and-gmu-domain gfx_candidate=%lu status=0x%08lx\n",
               gfx_index, (ULONG)STATUS_NOT_SUPPORTED);
    return STATUS_NOT_SUPPORTED;
}
