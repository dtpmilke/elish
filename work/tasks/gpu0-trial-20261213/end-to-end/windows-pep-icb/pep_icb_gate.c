#include <ntifs.h>
#include "pep_icb_gate.h"
#include <initguid.h>
#include <devpkey.h>

static const GUID ElishIcbGuid={0x99f8bbdb,0x5b65,0x444b,{0xad,0xbe,0x5b,0x87,0xef,0xed,0xd7,0x6c}};
typedef NTSTATUS (*IcbCount)(PCSTR Master, PCSTR Slave, PULONG Count);
typedef struct {
    INTERFACE header;
    PVOID route_table_query;
    IcbCount count;
    PVOID reserved_function;
} IcbInterfaceV1;
C_ASSERT(sizeof(IcbInterfaceV1)==0x38);
C_ASSERT(FIELD_OFFSET(IcbInterfaceV1,count)==0x28u);

static NTSTATUS ElishCheckPepPdo(WDFIOTARGET target)
{
    static const WCHAR identity[]=L"ACPI\\QCOM2519\\2&DABA3FF&0";
    static const UNICODE_STRING expected=RTL_CONSTANT_STRING(L"ACPI\\QCOM2519\\2&DABA3FF&0");
    WCHAR id[128]={0};
    ULONG len=0;
    DEVPROPTYPE type=0;
    PDEVICE_OBJECT top=WdfIoTargetWdmGetTargetDeviceObject(target);
    if(!top)return STATUS_NO_SUCH_DEVICE;
    PDEVICE_OBJECT pdo=IoGetDeviceAttachmentBaseRef(top);
    NTSTATUS s=IoGetDevicePropertyData(pdo,&DEVPKEY_Device_InstanceId,LOCALE_NEUTRAL,
                                      0,sizeof(id),id,&len,&type);
    ObDereferenceObject(pdo);
    if(s!=STATUS_SUCCESS)return s;
    if(type!=DEVPROP_TYPE_STRING || len!=sizeof(identity) ||
       id[RTL_NUMBER_OF(identity)-1]!=0)return STATUS_NO_SUCH_DEVICE;
    UNICODE_STRING actual={sizeof(identity)-sizeof(WCHAR),sizeof(identity),id};
    return RtlEqualUnicodeString(&actual,&expected,TRUE)?STATUS_SUCCESS:STATUS_NO_SUCH_DEVICE;
}
_IRQL_requires_(PASSIVE_LEVEL)
NTSTATUS ElishPepQueryAdrenoRoutes(WDFIOTARGET target,PVOID image,ElishPepIcbRoutes *r)
{
    if(!target||!image||!r)return STATUS_INVALID_PARAMETER;
    if(KeGetCurrentIrql()!=PASSIVE_LEVEL)return STATUS_INVALID_DEVICE_STATE;
    RtlZeroMemory(r,sizeof(*r));
    r->cfg_status=r->ddr_status=STATUS_DEVICE_NOT_READY;
    NTSTATUS s=ElishCheckPepPdo(target);
    if(s!=STATUS_SUCCESS){r->open_status=s;return s;}
    IcbInterfaceV1 b;
    RtlZeroMemory(&b,sizeof(b));
    s=WdfIoTargetQueryForInterface(target,&ElishIcbGuid,&b.header,sizeof(b),1,NULL);
    r->open_status=s;
    if(s!=STATUS_SUCCESS)return s;
    if(!b.header.InterfaceDereference)return STATUS_DEVICE_PROTOCOL_ERROR;
    /* Count is a query, not a vote. Enforce the pinned function entry to
       reject any incompatible implementation even if GUID/size match. */
    if(b.header.Size!=sizeof(b)||b.header.Version!=1||!b.header.InterfaceReference ||
       (ULONG_PTR)b.count!=(ULONG_PTR)image+0x454e0u) {
        b.header.InterfaceDereference(b.header.Context);
        return STATUS_DEVICE_PROTOCOL_ERROR;
    }
    r->cfg_status=b.count("ICBID_MASTER_GFX3D","ICBID_SLAVE_GFX3D_CFG",&r->cfg_nodes);
    r->ddr_status=b.count("ICBID_MASTER_GFX3D","ICBID_SLAVE_EBI1",&r->ddr_nodes);
    b.header.InterfaceDereference(b.header.Context);
    if(r->cfg_status!=STATUS_SUCCESS)return r->cfg_status;
    if(r->ddr_status!=STATUS_SUCCESS)return r->ddr_status;
    if(!r->cfg_nodes||!r->ddr_nodes || r->cfg_nodes>6u || r->ddr_nodes>8u)
        return STATUS_DEVICE_PROTOCOL_ERROR;
    return STATUS_SUCCESS;
}

