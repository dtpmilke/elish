#include "a650_render_platform.h"
#include "a650_windows_io.h"
#include "a650_board.h"

const ElishRuntimeProfile *ElishRuntimeForPdo(PDEVICE_OBJECT pdo)
{
    /* PMCL identities do not establish runtime dependencies, render-only
       node mappings or a working transition provider. */
    UNREFERENCED_PARAMETER(pdo);
    return NULL;
}

/* Both classes were registered by PEP0 in archived elish installations.
   Count enabled links only. Neither class establishes a power or DMA ABI. */
static const GUID pep_candidates[] = {
    {0x55beca03, 0xba2c, 0x4fbc, {0x9e,0xfc,0xee,0x8e,0xca,0x56,0xf0,0xc7}},
    {0x99f8bbdb, 0x5b65, 0x444b, {0xad,0xbe,0x5b,0x87,0xef,0xed,0xd7,0x6c}}
};

static NTSTATUS CountPepLinks(const GUID *class_id, ULONG *count)
{
    PWSTR links = NULL;
    *count = 0;
    NTSTATUS status = IoGetDeviceInterfaces(class_id, NULL, 0, &links);
    if (!NT_SUCCESS(status))
        return status;
    if (!links)
        return STATUS_NO_SUCH_DEVICE;
    for (PCWSTR link = links; *link; ++link) {
        ++*count;
        while (*link)
            ++link;
    }
    ExFreePool(links);
    return STATUS_SUCCESS;
}

static void ReportPepLinks(void)
{
    for (ULONG i = 0; i < RTL_NUMBER_OF(pep_candidates); ++i) {
        ULONG count;
        NTSTATUS status = CountPepLinks(&pep_candidates[i], &count);
        DbgPrintEx(DPFLTR_IHVVIDEO_ID, DPFLTR_ERROR_LEVEL,
                   "ELISH_A650_START phase=pep-discovery class=%08lx status=0x%08lx enabled=%lu\n",
                   pep_candidates[i].Data1, (ULONG)status, count);
    }
}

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
    ElishA650CpInterrupt probe;
    const NTSTATUS pair_status = ElishProbeAssignedGfx(info, IoGetDeviceProperty, &probe);
    DbgPrintEx(DPFLTR_IHVVIDEO_ID, DPFLTR_ERROR_LEVEL,
               "ELISH_A650_START phase=gfx-assigned status=0x%08lx index=%lu vector=%lu level=%lu group=%u affinity=%I64x diagnostic=1\n",
               (ULONG)pair_status, probe.descriptor_index, probe.vector, probe.level,
               (unsigned)probe.group, (ULONGLONG)probe.affinity);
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
    ReportPepLinks();
    if (!NT_SUCCESS(status)) {
        ElishReleaseDriverFirmware(owner);
        return ResourceFailure("smmu-provider-discovery", status);
    }

    if (pair_status != STATUS_SUCCESS || probe.descriptor_index != gfx_index) {
        ElishReleaseDriverFirmware(owner);
        return ResourceFailure("gfx-assigned-unconfirmed", pair_status == STATUS_SUCCESS ?
                               STATUS_DEVICE_CONFIGURATION_ERROR : pair_status);
    }
    status = ElishResolveBoardPort(info->PhysicalDeviceObject, &registers, &dma_ops,
                                   &probe, owner, port);
    if (status != STATUS_SUCCESS) {
        ElishReleaseDriverFirmware(owner);
        return ResourceFailure("platform-power-and-gmu-domain", status);
    }
    return STATUS_SUCCESS;
}
