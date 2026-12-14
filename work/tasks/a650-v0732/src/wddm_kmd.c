#include <ntddk.h>
#include <dispmprt.h>
#include <d3dkmddi.h>
#include "a6xx_pnp.h"

#if defined(ELISH_QEMU_PCI_LIFECYCLE) && !defined(_AMD64_)
#error The QEMU PCI lifecycle fixture requires an AMD64 guest build.
#endif

typedef struct ElishMiniport {
    ElishAdapter adapter;
    PDEVICE_OBJECT pdo;
    DXGKCB_GET_DEVICE_INFORMATION get_device_information;
    HANDLE device_handle;
    NTSTATUS probe_status;
#if defined(ELISH_QEMU_PCI_LIFECYCLE)
    ULONG vm_memory_ranges;
#endif
} ElishMiniport;

static NTSTATUS ElishTraceStatus(const char *callback, NTSTATUS status);

#if !defined(ELISH_QEMU_PCI_LIFECYCLE)
static ElishPnpResult ElishProbeResources(void *context, ElishResources *resources)
{
    ElishMiniport *miniport = context;
    DXGK_DEVICE_INFO info = {0};
    UNREFERENCED_PARAMETER(resources);
    if (miniport->get_device_information == NULL)
        return ELISH_PNP_BACKEND;
    miniport->probe_status = miniport->get_device_information(
        miniport->device_handle, &info);
    ElishTraceStatus("StartProbeDeviceInformation", miniport->probe_status);
    if (!NT_SUCCESS(miniport->probe_status))
        return ELISH_PNP_BACKEND;
    if (info.PhysicalDeviceObject != miniport->pdo)
        return ELISH_PNP_RESOURCES;
    /* A translated resource list alone cannot identify an A650 revision.
     * Keep native Start closed until platform discovery is implemented. */
    ElishTraceStatus("StartProbeA650Platform", STATUS_NOT_SUPPORTED);
    return ELISH_PNP_BACKEND;
}

static ElishPnpResult ElishEnable(void *context, const ElishResources *resources)
{
    UNREFERENCED_PARAMETER(context);
    UNREFERENCED_PARAMETER(resources);
    return ELISH_PNP_BACKEND;
}

static void ElishDisable(void *context)
{
    ElishMiniport *miniport = context;
    miniport->get_device_information = NULL;
    miniport->device_handle = NULL;
}
#endif

static DXGKDDI_ADD_DEVICE ElishAddDevice;
static DXGKDDI_START_DEVICE ElishStartDevice;
static DXGKDDI_STOP_DEVICE ElishStopDevice;
static DXGKDDI_REMOVE_DEVICE ElishRemoveDevice;
static DXGKDDI_UNLOAD ElishUnload;
static DXGKDDI_DISPATCH_IO_REQUEST ElishDispatchIo;
static DXGKDDI_INTERRUPT_ROUTINE ElishInterrupt;
static DXGKDDI_DPC_ROUTINE ElishDpc;
static DXGKDDI_QUERY_CHILD_RELATIONS ElishQueryChildren;
static DXGKDDI_QUERY_CHILD_STATUS ElishQueryChildStatus;
static DXGKDDI_QUERY_DEVICE_DESCRIPTOR ElishQueryDescriptor;
static DXGKDDI_SET_POWER_STATE ElishSetPower;
static DXGKDDI_RESET_DEVICE ElishReset;
static DXGKDDI_QUERYADAPTERINFO ElishQueryAdapterInfo;
DRIVER_INITIALIZE DriverEntry;

static NTSTATUS ElishTraceStatus(const char *callback, NTSTATUS status)
{
#if defined(_AMD64_)
    DbgPrintEx(DPFLTR_IHVVIDEO_ID, DPFLTR_ERROR_LEVEL,
               "ELISH_WDDM %s 0x%08lX\n", callback, (ULONG)status);
#else
    UNREFERENCED_PARAMETER(callback);
#endif
    return status;
}

#if defined(ELISH_QEMU_PCI_LIFECYCLE)
static NTSTATUS ElishStartQemuPci(ElishMiniport *miniport, const DXGKRNL_INTERFACE *dxgk)
{
    DXGK_DEVICE_INFO info = {0};
    PCI_COMMON_CONFIG pci = {0};
    ULONG bytes_read = 0;
    ULONG memory_ranges = 0;
    NTSTATUS status;
    PCM_PARTIAL_RESOURCE_LIST partial;

    if (miniport->vm_memory_ranges != 0)
        return STATUS_INVALID_DEVICE_STATE;
    if (dxgk->DxgkCbGetDeviceInformation == NULL || dxgk->DxgkCbReadDeviceSpace == NULL)
        return STATUS_NOT_SUPPORTED;

    status = dxgk->DxgkCbGetDeviceInformation(dxgk->DeviceHandle, &info);
    ElishTraceStatus("StartProbeDeviceInformation", status);
    if (!NT_SUCCESS(status))
        return status;
    if (info.PhysicalDeviceObject != miniport->pdo || info.TranslatedResourceList == NULL ||
        info.TranslatedResourceList->Count != 1)
        return STATUS_DEVICE_CONFIGURATION_ERROR;

    status = dxgk->DxgkCbReadDeviceSpace(dxgk->DeviceHandle, DXGK_WHICHSPACE_CONFIG,
                                          &pci, 0, PCI_COMMON_HDR_LENGTH, &bytes_read);
    ElishTraceStatus("StartProbePciConfig", status);
    if (!NT_SUCCESS(status))
        return status;
    if (bytes_read != PCI_COMMON_HDR_LENGTH || PCI_CONFIGURATION_TYPE(&pci) != PCI_DEVICE_TYPE ||
        pci.VendorID != 0x1af4 || pci.DeviceID != 0x1050 || pci.RevisionID != 1 ||
        pci.BaseClass != PCI_CLASS_DISPLAY_CTLR || pci.SubClass != 0x80 ||
        pci.u.type0.SubVendorID != 0x1af4 || pci.u.type0.SubSystemID != 0x1100)
        return STATUS_NO_SUCH_DEVICE;

    partial = &info.TranslatedResourceList->List[0].PartialResourceList;
    for (ULONG i = 0; i < partial->Count; ++i) {
        const CM_PARTIAL_RESOURCE_DESCRIPTOR *resource = &partial->PartialDescriptors[i];
        if (resource->Type == CmResourceTypeMemory && resource->u.Memory.Length != 0)
            ++memory_ranges;
    }
    if (memory_ranges == 0)
        return STATUS_DEVICE_CONFIGURATION_ERROR;

    /* No VidPn, command queues, or MMIO access are needed for this fixture. */
    miniport->vm_memory_ranges = memory_ranges;
    DbgPrintEx(DPFLTR_IHVVIDEO_ID, DPFLTR_ERROR_LEVEL,
               "ELISH_WDDM QemuPci %04x:%04x translated-memory-ranges=%lu\n",
               (ULONG)pci.VendorID, (ULONG)pci.DeviceID, memory_ranges);
    return STATUS_SUCCESS;
}
#endif

_Use_decl_annotations_
static NTSTATUS
ElishAddDevice(
    CONST PDEVICE_OBJECT PhysicalDeviceObject,
    PVOID *MiniportDeviceContext
    )
{
    ElishMiniport *miniport;
    *MiniportDeviceContext = NULL;
    if (a6xx_profile_for_gpu(A6XX_GPU_A650) == NULL)
        return STATUS_NOT_SUPPORTED;
    miniport = ExAllocatePool2(POOL_FLAG_NON_PAGED, sizeof(*miniport), '65LE');
    if (miniport == NULL)
        return STATUS_INSUFFICIENT_RESOURCES;
    miniport->pdo = PhysicalDeviceObject;
    if (elish_add(&miniport->adapter) != ELISH_PNP_OK) {
        ExFreePoolWithTag(miniport, '65LE');
        return STATUS_INVALID_DEVICE_STATE;
    }
    *MiniportDeviceContext = miniport;
    return ElishTraceStatus("AddDevice", STATUS_SUCCESS);
}

_Use_decl_annotations_
static NTSTATUS
ElishStartDevice(
    CONST PVOID MiniportDeviceContext,
    PDXGK_START_INFO DxgkStartInfo,
    PDXGKRNL_INTERFACE DxgkInterface,
    PULONG NumberOfVideoPresentSources,
    PULONG NumberOfChildren
    )
{
    ElishMiniport *miniport = MiniportDeviceContext;
#if !defined(ELISH_QEMU_PCI_LIFECYCLE)
    const ElishBackend backend = {
        ElishProbeResources, ElishEnable, ElishDisable, miniport
    };
    ElishPnpResult result;
#endif
    UNREFERENCED_PARAMETER(DxgkStartInfo);
    *NumberOfVideoPresentSources = 0;
    *NumberOfChildren = 0;
#if defined(ELISH_QEMU_PCI_LIFECYCLE)
    return ElishTraceStatus("StartDevice", ElishStartQemuPci(miniport, DxgkInterface));
#else
    if (miniport->adapter.state != ELISH_PNP_ADDED)
        return ElishTraceStatus("StartDevice", STATUS_INVALID_DEVICE_STATE);
    miniport->get_device_information = DxgkInterface->DxgkCbGetDeviceInformation;
    miniport->device_handle = DxgkInterface->DeviceHandle;
    miniport->probe_status = STATUS_SUCCESS;
    result = elish_start(&miniport->adapter, &backend);
    if (result == ELISH_PNP_OK)
        return ElishTraceStatus("StartDevice", STATUS_SUCCESS);
    miniport->get_device_information = NULL;
    miniport->device_handle = NULL;
    if (!NT_SUCCESS(miniport->probe_status))
        return ElishTraceStatus("StartDevice", miniport->probe_status);
    if (result == ELISH_PNP_STATE)
        return ElishTraceStatus("StartDevice", STATUS_INVALID_DEVICE_STATE);
    if (result == ELISH_PNP_RESOURCES)
        return ElishTraceStatus("StartDevice", STATUS_DEVICE_CONFIGURATION_ERROR);
    return ElishTraceStatus("StartDevice", STATUS_NOT_SUPPORTED);
#endif
}

_Use_decl_annotations_
static NTSTATUS
ElishStopDevice(CONST PVOID MiniportDeviceContext)
{
    ElishMiniport *miniport = MiniportDeviceContext;
#if defined(ELISH_QEMU_PCI_LIFECYCLE)
    miniport->vm_memory_ranges = 0;
#endif
    return ElishTraceStatus("StopDevice", elish_stop(&miniport->adapter) == ELISH_PNP_OK
        ? STATUS_SUCCESS : STATUS_INVALID_DEVICE_STATE);
}

_Use_decl_annotations_
static NTSTATUS
ElishRemoveDevice(CONST PVOID MiniportDeviceContext)
{
    ElishMiniport *miniport = MiniportDeviceContext;
#if defined(ELISH_QEMU_PCI_LIFECYCLE)
    miniport->vm_memory_ranges = 0;
#endif
    if (elish_remove(&miniport->adapter) != ELISH_PNP_OK)
        return STATUS_INVALID_DEVICE_STATE;
    ExFreePoolWithTag(miniport, '65LE');
    return ElishTraceStatus("RemoveDevice", STATUS_SUCCESS);
}

static VOID
ElishUnload(VOID)
{
}

/* This adapter currently exposes no interrupts, child targets, adapter
 * capabilities, power transitions, or recoverable hardware state. */
_Use_decl_annotations_
static NTSTATUS ElishDispatchIo(CONST PVOID context, ULONG source, PVIDEO_REQUEST_PACKET request)
{
    UNREFERENCED_PARAMETER(context);
    UNREFERENCED_PARAMETER(source);
    UNREFERENCED_PARAMETER(request);
    return STATUS_NOT_SUPPORTED;
}

_Use_decl_annotations_
static BOOLEAN ElishInterrupt(CONST PVOID context, ULONG message)
{
    UNREFERENCED_PARAMETER(context);
    UNREFERENCED_PARAMETER(message);
    return FALSE;
}

static VOID ElishDpc(CONST PVOID context)
{
    UNREFERENCED_PARAMETER(context);
}

_Use_decl_annotations_
static NTSTATUS ElishQueryChildren(CONST PVOID context, PDXGK_CHILD_DESCRIPTOR relations, ULONG bytes)
{
    UNREFERENCED_PARAMETER(context);
    if (bytes < sizeof(*relations) || relations == NULL)
        return STATUS_BUFFER_TOO_SMALL;
    RtlZeroMemory(relations, sizeof(*relations));
    return STATUS_SUCCESS;
}

_Use_decl_annotations_
static NTSTATUS ElishQueryChildStatus(CONST PVOID context, PDXGK_CHILD_STATUS child, BOOLEAN nonDestructive)
{
    UNREFERENCED_PARAMETER(context);
    UNREFERENCED_PARAMETER(child);
    UNREFERENCED_PARAMETER(nonDestructive);
    return STATUS_NO_SUCH_DEVICE;
}

_Use_decl_annotations_
static NTSTATUS ElishQueryDescriptor(CONST PVOID context, ULONG child, PDXGK_DEVICE_DESCRIPTOR descriptor)
{
    UNREFERENCED_PARAMETER(context);
    UNREFERENCED_PARAMETER(child);
    UNREFERENCED_PARAMETER(descriptor);
    return STATUS_MONITOR_NO_DESCRIPTOR;
}

_Use_decl_annotations_
static NTSTATUS ElishSetPower(CONST PVOID context, ULONG device, DEVICE_POWER_STATE state, POWER_ACTION action)
{
    UNREFERENCED_PARAMETER(context);
    UNREFERENCED_PARAMETER(device);
    UNREFERENCED_PARAMETER(state);
    UNREFERENCED_PARAMETER(action);
    return STATUS_NOT_SUPPORTED;
}

static VOID ElishReset(CONST PVOID context)
{
    UNREFERENCED_PARAMETER(context);
}

_Use_decl_annotations_
static NTSTATUS APIENTRY ElishQueryAdapterInfo(CONST HANDLE adapter, CONST DXGKARG_QUERYADAPTERINFO *query)
{
    NTSTATUS status = STATUS_NOT_SUPPORTED;
    UNREFERENCED_PARAMETER(adapter);
#if defined(ELISH_QEMU_PCI_LIFECYCLE)
#if defined(ELISH_QEMU_REPORT_CAPS)
    if (query->Type == DXGKQAITYPE_DRIVERCAPS) {
        if (query->pOutputData == NULL || query->OutputDataSize < sizeof(DXGK_DRIVERCAPS)) {
            status = STATUS_BUFFER_TOO_SMALL;
        } else {
            DXGK_DRIVERCAPS *caps = query->pOutputData;
            RtlZeroMemory(caps, sizeof(*caps));
            caps->WDDMVersion = DXGKDDI_WDDMv3_2;
            caps->HighestAcceptableAddress.QuadPart = -1;
            caps->SupportNonVGA = TRUE;
            status = STATUS_SUCCESS;
        }
    }
#endif
    DbgPrintEx(DPFLTR_IHVVIDEO_ID, DPFLTR_ERROR_LEVEL,
               "ELISH_WDDM QueryAdapterInfo type=%lu input=%lu output=%lu status=0x%08lX\n",
               (ULONG)query->Type, query->InputDataSize, query->OutputDataSize, (ULONG)status);
#else
    UNREFERENCED_PARAMETER(query);
#endif
    return status;
}

NTSTATUS
DriverEntry(
    _In_ PDRIVER_OBJECT DriverObject,
    _In_ PUNICODE_STRING RegistryPath
    )
{
    DRIVER_INITIALIZATION_DATA initializationData;

    RtlZeroMemory(&initializationData, sizeof(initializationData));
    initializationData.Version = DXGKDDI_INTERFACE_VERSION_WDDM3_2;
    initializationData.DxgkDdiAddDevice = ElishAddDevice;
    initializationData.DxgkDdiStartDevice = ElishStartDevice;
    initializationData.DxgkDdiStopDevice = ElishStopDevice;
    initializationData.DxgkDdiRemoveDevice = ElishRemoveDevice;
    initializationData.DxgkDdiUnload = ElishUnload;
    initializationData.DxgkDdiDispatchIoRequest = ElishDispatchIo;
    initializationData.DxgkDdiInterruptRoutine = ElishInterrupt;
    initializationData.DxgkDdiDpcRoutine = ElishDpc;
    initializationData.DxgkDdiQueryChildRelations = ElishQueryChildren;
    initializationData.DxgkDdiQueryChildStatus = ElishQueryChildStatus;
    initializationData.DxgkDdiQueryDeviceDescriptor = ElishQueryDescriptor;
    initializationData.DxgkDdiSetPowerState = ElishSetPower;
    initializationData.DxgkDdiResetDevice = ElishReset;
    initializationData.DxgkDdiQueryAdapterInfo = ElishQueryAdapterInfo;

    return ElishTraceStatus("DriverEntry", DxgkInitialize(DriverObject, RegistryPath, &initializationData));
}
