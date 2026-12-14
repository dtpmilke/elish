#include "a650_render_platform.h"
#include "a650_windows_io.h"

NTSTATUS ElishAcquireA650Port(PDRIVER_OBJECT driver, const DXGK_DEVICE_INFO *info,
                             const DXGKRNL_INTERFACE *dxgk, A650HardwarePort *port)
{
    ElishA650RegisterOps registers;
    ElishA650DmaOps dma_ops;
    UNREFERENCED_PARAMETER(port);

    NTSTATUS status = ElishGetA650RegisterOps(dxgk, info->TranslatedResourceList, &registers);
    if (!NT_SUCCESS(status))
        return status;
    /* Validate the furthest GMU readiness register before the DMA preflight. */
    ULONG offset;
    status = ElishA650GmuOffset(&registers.resources, A650_GMU_HFI_CTRL_STATUS, &offset);
    if (!NT_SUCCESS(status))
        return status;
    status = ElishGetA650DmaOps(dxgk, &dma_ops);
    if (!NT_SUCCESS(status))
        return status;
    status = ElishCheckDriverFirmware(driver);
    if (!NT_SUCCESS(status)) {
        DbgPrintEx(DPFLTR_IHVVIDEO_ID, DPFLTR_ERROR_LEVEL,
                   "ELISH_A650_START phase=driverstore-firmware status=0x%08lx\n", (ULONG)status);
        return status;
    }

    status = ElishProbeGpuSmmuInterface();
    if (!NT_SUCCESS(status)) {
        DbgPrintEx(DPFLTR_IHVVIDEO_ID, DPFLTR_ERROR_LEVEL,
                   "ELISH_A650_START phase=smmu-provider-discovery status=0x%08lx\n", (ULONG)status);
        return status;
    }

    /* A line ISR can dispatch on RBBM status. The platform must still
       supply power ownership and a mapped, synchronized GMU domain. */
    DbgPrintEx(DPFLTR_IHVVIDEO_ID, DPFLTR_ERROR_LEVEL,
               "ELISH_A650_START phase=platform-power-and-gmu-domain status=0x%08lx\n",
               (ULONG)STATUS_NOT_SUPPORTED);
    return STATUS_NOT_SUPPORTED;
}
