#include <ntifs.h>
#include <initguid.h>
#include <devpkey.h>
#ifndef PROBE_TEST
#include <TraceLoggingProvider.h>
TRACELOGGING_DEFINE_PROVIDER(ProbeProvider,"Elish.GpuDomainProbe",
    (0xd287ef34,0x725a,0x48d0,0xa1,0x75,0x63,0xbd,0x52,0x92,0xe8,0x03));
#endif

/* WDK ntddvdeo.h and the archived elish device-interface registrations. */
static const GUID classes[]={
    {0x5b45201d,0xf2f2,0x4f3b,{0x85,0xbb,0x30,0xff,0x1f,0x95,0x35,0x99}},
    {0x9833c712,0x3292,0x4ffb,{0xb0,0xf4,0x2b,0xd2,0x0e,0x1f,0x7f,0x66}},
    {0x99f8bbdb,0x5b65,0x444b,{0xad,0xbe,0x5b,0x87,0xef,0xed,0xd7,0x6c}}
};
static const UNICODE_STRING ids[]={
    RTL_CONSTANT_STRING(L"ACPI\\VEN_QCOM&DEV_253A&SUBSYS_MTP08250&REV_0D1E\\0"),
    RTL_CONSTANT_STRING(L"ACPI\\VEN_QCOM&DEV_2509&SUBSYS_MTP08250&REV_0002\\1"),
    RTL_CONSTANT_STRING(L"ACPI\\QCOM2519\\2&DABA3FF&0")
};
typedef struct {
    NTSTATUS found[3],hal,query;
    ULONG count,required;
    INPUT_MAPPING_ELEMENT inputs[256];
} Report;

static NTSTATUS Identity(PDEVICE_OBJECT pdo,unsigned index)
{
    WCHAR name[256];
    DEVPROPTYPE type=0;
    ULONG bytes=0;
    NTSTATUS rc=IoGetDevicePropertyData(pdo,&DEVPKEY_Device_InstanceId,LOCALE_NEUTRAL,
                                         0,sizeof(name),name,&bytes,&type);
    if (rc!=STATUS_SUCCESS) return rc;
    if (type!=DEVPROP_TYPE_STRING || bytes<sizeof(WCHAR) || bytes>sizeof(name) ||
        bytes%sizeof(WCHAR) || name[bytes/sizeof(WCHAR)-1]) return STATUS_DEVICE_CONFIGURATION_ERROR;
    UNICODE_STRING value={(USHORT)(bytes-sizeof(WCHAR)),(USHORT)bytes,name};
    return RtlEqualUnicodeString(&value,&ids[index],TRUE) ? STATUS_SUCCESS : STATUS_NO_MATCH;
}

static VOID ReadInputs(PDEVICE_OBJECT gpu,Report *r)
{
    DMA_IOMMU_INTERFACE_EX api={0};
    r->hal=IoGetIommuInterfaceEx(DMA_IOMMU_INTERFACE_EX_VERSION_2,0,&api);
    if (r->hal!=STATUS_SUCCESS) return;
    if (api.Version!=2 || api.Size<DMA_IOMMU_INTERFACE_EX_V2_SIZE || !api.V2.QueryInputMappings) {
        r->hal=STATUS_NOT_SUPPORTED;
        return;
    }
    r->query=api.V2.QueryInputMappings(gpu,r->inputs,sizeof(r->inputs),&r->required);
    if (r->query!=STATUS_SUCCESS) return;
    if (r->required>sizeof(r->inputs) || r->required%sizeof(r->inputs[0])) {
        r->query=STATUS_DEVICE_CONFIGURATION_ERROR;
        return;
    }
    r->count=(ULONG)(r->required/sizeof(r->inputs[0]));
}

/* Hold the file and PDO until enumeration finishes. An unreadable
   interface or duplicate target makes selection inconclusive. */
static NTSTATUS Observe(unsigned index,Report *r)
{
    PWSTR links=NULL;
    NTSTATUS rc=IoGetDeviceInterfaces(&classes[index],NULL,0,&links);
    if (rc!=STATUS_SUCCESS) return rc;
    if (!links) return STATUS_NO_SUCH_DEVICE;
    PFILE_OBJECT held=NULL;
    PDEVICE_OBJECT selected=NULL;
    for (PWSTR link=links;*link;) {
        UNICODE_STRING path;
        RtlInitUnicodeString(&path,link);
        if (!path.Length || path.Length>=0xfffcu) {rc=STATUS_NAME_TOO_LONG; break;}
        link+=path.Length/sizeof(WCHAR)+1;
        PFILE_OBJECT file=NULL;
        PDEVICE_OBJECT target=NULL;
        rc=IoGetDeviceObjectPointer(&path,FILE_READ_ATTRIBUTES,&file,&target);
        if (rc!=STATUS_SUCCESS) break;
        PDEVICE_OBJECT pdo=IoGetDeviceAttachmentBaseRef(target);
        rc=pdo ? Identity(pdo,index) : STATUS_NO_SUCH_DEVICE;
        if (rc==STATUS_SUCCESS && !selected) {
            selected=pdo;
            held=file;
            continue;
        }
        if (pdo) ObDereferenceObject(pdo);
        ObDereferenceObject(file);
        if (rc==STATUS_SUCCESS) {rc=STATUS_OBJECT_NAME_COLLISION; break;}
        if (rc!=STATUS_NO_MATCH) break;
        rc=STATUS_SUCCESS;
    }
    ExFreePool(links);
    if (rc==STATUS_SUCCESS && !selected) rc=STATUS_NO_SUCH_DEVICE;
    if (rc==STATUS_SUCCESS && !index && selected) ReadInputs(selected,r);
    if (selected) ObDereferenceObject(selected);
    if (held) ObDereferenceObject(held);
    return rc;
}

static VOID Collect(Report *r)
{
    RtlZeroMemory(r,sizeof(*r));
    r->hal=r->query=STATUS_DEVICE_NOT_READY;
    for (unsigned i=0;i<RTL_NUMBER_OF(classes);++i) r->found[i]=Observe(i,r);
}

#ifndef PROBE_TEST
DRIVER_INITIALIZE DriverEntry;
static DRIVER_UNLOAD ProbeUnload;
_Use_decl_annotations_
static VOID ProbeUnload(PDRIVER_OBJECT driver)
{
    UNREFERENCED_PARAMETER(driver);
}
_Use_decl_annotations_
NTSTATUS DriverEntry(PDRIVER_OBJECT driver,PUNICODE_STRING path)
{
    UNREFERENCED_PARAMETER(path);
    if (KeGetCurrentIrql()!=PASSIVE_LEVEL) return STATUS_INVALID_DEVICE_STATE;
    NTSTATUS status=TraceLoggingRegister(ProbeProvider);
    if (status!=STATUS_SUCCESS) return status;
    if (!TraceLoggingProviderEnabled(ProbeProvider,4,1)) {
        TraceLoggingUnregister(ProbeProvider);
        return STATUS_DEVICE_NOT_READY;
    }
    Report r;
    Collect(&r);
    TraceLoggingWrite(ProbeProvider,"Summary",TraceLoggingLevel(4),TraceLoggingKeyword(1),
        TraceLoggingHexUInt32((ULONG)r.found[0],"Gpu0"),
        TraceLoggingHexUInt32((ULONG)r.found[1],"Mmu1"),
        TraceLoggingHexUInt32((ULONG)r.found[2],"PepIcb"),
        TraceLoggingHexUInt32((ULONG)r.hal,"HalV2"),
        TraceLoggingHexUInt32((ULONG)r.query,"Query"),
        TraceLoggingUInt32(r.required,"Bytes"),
        TraceLoggingUInt32(r.count,"Count"));
    for (ULONG i=0;i<r.count;++i) {
        TraceLoggingWrite(ProbeProvider,"Input",TraceLoggingLevel(4),TraceLoggingKeyword(1),
            TraceLoggingUInt32(i,"Index"),TraceLoggingUInt32(r.inputs[i].InputMappingId,"Id"));
    }
    TraceLoggingWrite(ProbeProvider,"Complete",TraceLoggingLevel(4),TraceLoggingKeyword(1),
        TraceLoggingUInt32(r.count,"Count"));
    TraceLoggingUnregister(ProbeProvider);
    driver->DriverUnload=ProbeUnload;
    return STATUS_SUCCESS;
}
#endif
