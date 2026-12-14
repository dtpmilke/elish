#include <ntifs.h>
#include "elish_qcsmmu_query.h"
#include <initguid.h>
#include <devpkey.h>

static const GUID qcsmmu_v1 =
    {0xfbf4f730,0x5d06,0x4b12,{0xa3,0xe3,0x83,0xbd,0x94,0xed,0x1a,0x45}};
static const GUID qcsmmu_v2 =
    {0xc178bd17,0x15dc,0x4145,{0xa9,0x07,0x61,0x32,0x7e,0xc6,0x28,0x4d}};
static const WCHAR mmu1[] = L"ACPI\\VEN_QCOM&DEV_2509&SUBSYS_MTP08250&REV_0002\\1";
enum { QUERY_V1=0x198, QUERY_V2=0x1a0 };
typedef union ElishQcsmmuInterfaceBuffer {
    INTERFACE header;
    UCHAR bytes[QUERY_V2];
} ElishQcsmmuInterfaceBuffer;

static NTSTATUS CheckMmu1(WDFIOTARGET target)
{
    PDEVICE_OBJECT fdo=WdfIoTargetWdmGetTargetDeviceObject(target);
    if (!fdo) return STATUS_NO_SUCH_DEVICE;
    PDEVICE_OBJECT pdo=IoGetDeviceAttachmentBaseRef(fdo);
    WCHAR id[128]={0};
    ULONG written=0;
    DEVPROPTYPE type=0;
    NTSTATUS st=IoGetDevicePropertyData(pdo,&DEVPKEY_Device_InstanceId,LOCALE_NEUTRAL,0,
                                        sizeof(id),id,&written,&type);
    ObDereferenceObject(pdo);
    if (st!=STATUS_SUCCESS) return st;
    if (type!=DEVPROP_TYPE_STRING || written!=sizeof(mmu1) ||
        id[RTL_NUMBER_OF(mmu1)-1]!=0) return STATUS_NO_SUCH_DEVICE;
    UNICODE_STRING actual={sizeof(mmu1)-sizeof(WCHAR),sizeof(mmu1),id};
    static const UNICODE_STRING expected=RTL_CONSTANT_STRING(L"ACPI\\VEN_QCOM&DEV_2509&SUBSYS_MTP08250&REV_0002\\1");
    return RtlEqualUnicodeString(&actual,&expected,TRUE) ? STATUS_SUCCESS : STATUS_NO_SUCH_DEVICE;
}
static NTSTATUS Query(WDFIOTARGET target,const GUID *guid,USHORT size,USHORT version,
                       ElishQcsmmuProbe *result)
{
    ElishQcsmmuInterfaceBuffer b;
    RtlZeroMemory(&b,sizeof(b));
    NTSTATUS st=WdfIoTargetQueryForInterface(target,guid,&b.header,size,version,NULL);
    if (st!=STATUS_SUCCESS) return st;
    /* WDF has already obtained a reference on successful completion. */
    if (!b.header.InterfaceDereference) return STATUS_DEVICE_PROTOCOL_ERROR;
    BOOLEAN valid=b.header.Size==size && b.header.Version==version && b.header.InterfaceReference;
    b.header.InterfaceDereference(b.header.Context);
    if (!valid) return STATUS_DEVICE_PROTOCOL_ERROR;
    result->size=size;
    result->version=version;
    return STATUS_SUCCESS;
}
NTSTATUS ElishQueryGmuSmmuContract(WDFIOTARGET target, ElishQcsmmuProbe *result)
{
    if (!target || !result) return STATUS_INVALID_PARAMETER;
    RtlZeroMemory(result,sizeof(*result));
    if (KeGetCurrentIrql()!=PASSIVE_LEVEL) return STATUS_INVALID_DEVICE_STATE;
    NTSTATUS st=CheckMmu1(target);
    if (st!=STATUS_SUCCESS) return st;
    st=Query(target,&qcsmmu_v2,QUERY_V2,2,result);
    if (st==STATUS_NOT_SUPPORTED || st==STATUS_NOINTERFACE)
        st=Query(target,&qcsmmu_v1,QUERY_V1,1,result);
    return st;
}

