#include <ntifs.h>
#include "a650_windows_io.h"
#include <initguid.h>
#include <devpkey.h>
#include "a650_smmu_identity.h"
#include "elish_mmu1_power.h"
#include "elish_mmu1_query.h"

static const GUID gpu_smmu_device_interface =
    {0x9833c712, 0x3292, 0x4ffb, {0xb0, 0xf4, 0x2b, 0xd2, 0x0e, 0x1f, 0x7f, 0x66}};

static NTSTATUS CheckSmmuHardwareId(PDEVICE_OBJECT device, PDEVICE_OBJECT expected_pdo)
{
    static const UNICODE_STRING expected =
        RTL_CONSTANT_STRING(L"ACPI\\VEN_QCOM&DEV_2509&SUBSYS_MTP08250&REV_0002");
    PDEVICE_OBJECT pdo = IoGetDeviceAttachmentBaseRef(device);
    if (!pdo) return STATUS_NO_SUCH_DEVICE;
    BOOLEAN same = !expected_pdo || expected_pdo == pdo;
    WCHAR ids[512];
    ULONG bytes = 0;
    DEVPROPTYPE type = 0;
    NTSTATUS status = IoGetDevicePropertyData(pdo, &DEVPKEY_Device_InstanceId, LOCALE_NEUTRAL,
                                              0, sizeof(ids), ids, &bytes, &type);
    if (status == STATUS_SUCCESS) {
        if (type != DEVPROP_TYPE_STRING || !ElishIsGpuSmmuInstance(ids, bytes))
            status = STATUS_NO_SUCH_DEVICE;
        else
            status = IoGetDeviceProperty(pdo, DevicePropertyHardwareID, sizeof(ids), ids, &bytes);
    }
    ObDereferenceObject(pdo);
    if (status != STATUS_SUCCESS)
        return status;
    if (bytes < 2 * sizeof(WCHAR) || bytes > sizeof(ids) || bytes % sizeof(WCHAR))
        return STATUS_DEVICE_CONFIGURATION_ERROR;

    const ULONG limit = bytes / sizeof(WCHAR);
    if (ids[limit - 1] || ids[limit - 2])
        return STATUS_DEVICE_CONFIGURATION_ERROR;
    for (ULONG i = 0; i < limit && ids[i];) {
        UNICODE_STRING hardware_id;
        RtlInitUnicodeString(&hardware_id, &ids[i]);
        if (RtlEqualUnicodeString(&hardware_id, &expected, TRUE))
            return same ? STATUS_SUCCESS : STATUS_DEVICE_CONFIGURATION_ERROR;
        i += hardware_id.Length / sizeof(WCHAR) + 1;
    }
    return STATUS_NO_SUCH_DEVICE;
}

static NTSTATUS FindMmu1(PDEVICE_OBJECT expected_pdo,BOOLEAN query,ElishMmu1Power *power,BOOLEAN discover)
{
    if (KeGetCurrentIrql()!=PASSIVE_LEVEL || (query && !expected_pdo))
        return STATUS_INVALID_DEVICE_STATE;
    PFILE_OBJECT held=NULL;
    PDEVICE_OBJECT target=NULL;
    PWSTR interfaces = NULL;
    NTSTATUS status = IoGetDeviceInterfaces(&gpu_smmu_device_interface, expected_pdo, 0, &interfaces);
    if (status != STATUS_SUCCESS)
        return status;
    if (!interfaces)
        return STATUS_NO_SUCH_DEVICE;

    ULONG matched = 0;
    NTSTATUS failure = STATUS_NO_SUCH_DEVICE;
    for (PWSTR link = interfaces; *link;) {
        UNICODE_STRING name;
        RtlInitUnicodeString(&name, link);
        link += name.Length / sizeof(WCHAR) + 1;

        PFILE_OBJECT file;
        PDEVICE_OBJECT device;
        status = IoGetDeviceObjectPointer(&name, FILE_READ_ATTRIBUTES, &file, &device);
        if (status == STATUS_SUCCESS) {
            status = CheckSmmuHardwareId(device, expected_pdo);
            if (status==STATUS_SUCCESS && query && !held) {
                held=file;
                target=device;
            } else ObDereferenceObject(file);
        }
        if (status == STATUS_SUCCESS)
            ++matched;
        else if (status != STATUS_NO_SUCH_DEVICE)
            failure = status;
    }
    ExFreePool(interfaces);
    if (expected_pdo && failure!=STATUS_NO_SUCH_DEVICE) status=failure;
    else if (matched!=1) status=matched ? STATUS_DEVICE_CONFIGURATION_ERROR : failure;
    else status=query ? QueryMmu1Header(target,power,discover) : STATUS_SUCCESS;
    if (power && status==STATUS_SUCCESS) {
        power->file=held;
        held=NULL;
    }
    if (held) ObDereferenceObject(held);
    return NT_SUCCESS(status) && status!=STATUS_SUCCESS ? STATUS_INVALID_DEVICE_STATE : status;
}

NTSTATUS ElishProbeGpuSmmuInterface(PDEVICE_OBJECT expected_pdo)
{
    return FindMmu1(expected_pdo,FALSE,NULL,FALSE);
}

NTSTATUS ElishProbeMmu1V1(PDEVICE_OBJECT expected_pdo)
{
    return FindMmu1(expected_pdo,TRUE,NULL,FALSE);
}

static void DropMmu1Power(ElishMmu1Power *s)
{
    RtlZeroMemory(&s->pt,sizeof(s->pt));
    s->held.InterfaceDereference(s->held.Context);
    RtlZeroMemory(&s->held,sizeof(s->held));
    ObDereferenceObject(s->file);
    s->file=NULL;
}

static NTSTATUS AcquireMmu1Power(PVOID context,ElishPowerRequest request,PVOID *token)
{
    ElishMmu1Power *s=context;
    if (!token) return STATUS_INVALID_PARAMETER;
    *token=NULL;
    if (!s || !s->ready || s->busy || KeGetCurrentIrql()!=PASSIVE_LEVEL)
        return STATUS_INVALID_DEVICE_STATE;
    NTSTATUS status=STATUS_INVALID_DEVICE_STATE;
    s->busy=TRUE;
    if (request==ElishMmu1Active && s->cx && s->cx_ready && !s->file && !s->gx) {
        status=FindMmu1(s->binding.pdo,TRUE,s,FALSE);
        if (status==STATUS_SUCCESS) {
            status=s->binding.vote(s->held.Context,TRUE);
            if (status==STATUS_SUCCESS) {
                s->active=TRUE;
                *token=s->held.Context;
            } else {
                /* In this image errors precede the counter update. */
                DropMmu1Power(s);
            }
        }
    } else if ((request==ElishCxF0 && !s->cx && !s->file && !s->gx) ||
               (request==ElishGxReference && s->active && !s->gx)) {
        status=s->rails.acquire(s->rails.context,request,token);
        if (request==ElishCxF0) {
            s->cx=*token;
            s->cx_ready=(status==STATUS_SUCCESS && *token!=NULL);
        } else {
            s->gx=*token;
            s->gx_ready=(status==STATUS_SUCCESS && *token!=NULL);
        }
        if (status==STATUS_SUCCESS && !*token) status=STATUS_INVALID_DEVICE_STATE;
    }
    s->busy=FALSE;
    return status;
}

static NTSTATUS ReleaseMmu1Power(PVOID context,ElishPowerRequest request,PVOID token)
{
    ElishMmu1Power *s=context;
    if (!s || !s->ready || s->busy || !token || KeGetCurrentIrql()!=PASSIVE_LEVEL)
        return STATUS_INVALID_DEVICE_STATE;
    NTSTATUS status=STATUS_INVALID_DEVICE_STATE;
    s->busy=TRUE;
    if (s->ptHeld) {
        status=STATUS_DEVICE_BUSY;
    } else if (request==ElishMmu1Active && s->active && !s->gx && token==s->held.Context) {
        status=s->binding.vote(s->held.Context,FALSE);
        if (status==STATUS_SUCCESS) {
            s->active=FALSE;
            DropMmu1Power(s);
        }
    } else if ((request==ElishCxF0 && token==s->cx && !s->file && !s->gx) ||
               (request==ElishGxReference && token==s->gx)) {
        if (request==ElishCxF0) s->cx_ready=FALSE;
        else s->gx_ready=FALSE;
        status=s->rails.release(s->rails.context,request,token);
        if (status==STATUS_SUCCESS) {
            if (request==ElishCxF0) s->cx=NULL;
            else s->gx=NULL;
        }
    }
    s->busy=FALSE;
    return status;
}

static NTSTATUS SampleMmu1Power(PVOID context,PVOID token,ElishPowerSignal signal,ULONG *value)
{
    ElishMmu1Power *s=context;
    if (!s || !s->ready || !s->active || s->busy || token!=s->held.Context ||
        !value || KeGetCurrentIrql()!=PASSIVE_LEVEL) return STATUS_INVALID_DEVICE_STATE;
    s->busy=TRUE;
    NTSTATUS status=s->rails.sample(s->rails.context,token,signal,value);
    s->busy=FALSE;
    return status;
}

static BOOLEAN ReviewedMmu1(const ElishMmu1Binding *binding)
{
    static const UCHAR expected[32]={
        0x93,0x24,0xe5,0x0e,0x1a,0x59,0x80,0xb2,0x71,0x34,0xda,0x1c,0x60,0xdc,0x4d,0x4b,
        0xd2,0xad,0xd3,0x4f,0xca,0x1f,0x8f,0x2a,0x50,0x73,0xa8,0x62,0xfd,0x86,0x74,0xad};
    return RtlEqualMemory(binding->image_sha256,expected,sizeof(expected));
}

NTSTATUS ElishResolveMmu1V1(ElishMmu1Binding *binding,ElishPtV1 *expected)
{
    if (!binding || !expected || !binding->pdo || binding->vote || binding->mmu_context ||
        binding->sclck_enabled!=TRUE || KeGetCurrentIrql()!=PASSIVE_LEVEL)
        return STATUS_INVALID_PARAMETER;
    if (!ReviewedMmu1(binding)) return STATUS_DEVICE_CONFIGURATION_ERROR;
    ElishMmu1Power probe={0};
    NTSTATUS status=FindMmu1(binding->pdo,TRUE,&probe,TRUE);
    if (status!=STATUS_SUCCESS) return status;
    if (!probe.pt.bind || !probe.pt.unbind || !probe.pt.flush || !probe.pt.banks)
        status=STATUS_DEVICE_CONFIGURATION_ERROR;
    else {
        binding->vote=probe.binding.vote;
        binding->mmu_context=probe.held.Context;
        *expected=probe.pt;
    }
    DropMmu1Power(&probe);
    return status;
}

NTSTATUS ElishInitMmu1Power(ElishMmu1Power *s,const ElishMmu1Binding *binding,
                            const ElishPowerProvider *rails,ElishPowerProvider *out)
{
    if (!s || s->ready || s->file || s->cx || s->gx || s->busy || s->active ||
        !binding || !binding->pdo || !binding->mmu_context || !binding->vote ||
        binding->sclck_enabled!=TRUE || !rails || !rails->acquire || !rails->release ||
        !rails->sample || !out || out==rails || out==&s->rails ||
        KeGetCurrentIrql()!=PASSIVE_LEVEL) return STATUS_INVALID_PARAMETER;
    if (!ReviewedMmu1(binding)) return STATUS_DEVICE_CONFIGURATION_ERROR;
    s->binding=*binding;
    s->rails=*rails;
    s->ready=TRUE;
    *out=(ElishPowerProvider){s,AcquireMmu1Power,ReleaseMmu1Power,SampleMmu1Power};
    return STATUS_SUCCESS;
}

NTSTATUS ElishRetireMmu1Power(ElishMmu1Power *s)
{
    if (!s || !s->ready || KeGetCurrentIrql()!=PASSIVE_LEVEL) return STATUS_INVALID_DEVICE_STATE;
    if (s->busy || s->active || s->file || s->cx || s->gx || s->ptHeld) return STATUS_DEVICE_BUSY;
    RtlZeroMemory(s,sizeof(*s));
    return STATUS_SUCCESS;
}
