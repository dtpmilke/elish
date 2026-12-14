#pragma once
/* Caller pins the file for this exact PDO stack until dereference returns. */
static NTSTATUS QueryMmu1Header(PDEVICE_OBJECT target,ElishMmu1Power *power,BOOLEAN discover)
{
    static const GUID id={0xfbf4f730,0x5d06,0x4b12,{0xa3,0xe3,0x83,0xbd,0x94,0xed,0x1a,0x45}};
    if (!target || KeGetCurrentIrql()!=PASSIVE_LEVEL) return STATUS_INVALID_DEVICE_STATE;
    ElishMmu1Header result={0};
    KEVENT done;
    IO_STATUS_BLOCK iosb={0};
    iosb.Status=STATUS_NOT_SUPPORTED;
    KeInitializeEvent(&done,NotificationEvent,FALSE);
    PIRP irp=IoBuildSynchronousFsdRequest(IRP_MJ_PNP,target,NULL,0,NULL,&done,&iosb);
    if (!irp) return STATUS_INSUFFICIENT_RESOURCES;
    irp->IoStatus.Status=STATUS_NOT_SUPPORTED;
    irp->IoStatus.Information=0;
    PIO_STACK_LOCATION s=IoGetNextIrpStackLocation(irp);
    s->MinorFunction=IRP_MN_QUERY_INTERFACE;
    s->Parameters.QueryInterface.InterfaceType=&id;
    s->Parameters.QueryInterface.Size=(USHORT)sizeof(result);
    s->Parameters.QueryInterface.Version=1;
    s->Parameters.QueryInterface.Interface=&result.header;
    s->Parameters.QueryInterface.InterfaceSpecificData=NULL;
    NTSTATUS status=IoCallDriver(target,irp);
    if (status==STATUS_PENDING) {
        KeWaitForSingleObject(&done,Executive,KernelMode,FALSE,NULL);
        status=iosb.Status;
    }
    if (status!=STATUS_SUCCESS) return NT_SUCCESS(status) ? STATUS_INVALID_DEVICE_STATE : status;
    INTERFACE h=result.header;
    if (!h.InterfaceDereference) return STATUS_DEVICE_CONFIGURATION_ERROR;
    status=(h.Size==sizeof(result) && h.Version==1 && h.InterfaceReference && h.Context &&
            result.signature==0x49554d4du && result.vote)
        ? STATUS_SUCCESS : STATUS_DEVICE_CONFIGURATION_ERROR;
    if (power && status==STATUS_SUCCESS) {
        if (discover) {
            power->binding.vote=result.vote;
            power->binding.mmu_context=h.Context;
        }
        const ElishPtV1 api={result.bind,result.unbind,result.flush,result.banks,
                result.create,result.destroy,result.attach,result.detach,
                {result.dropChild,result.address,result.parent,result.dynamicChild,
                 result.fixedChild,result.dropParent,result.base,result.length}};
        if (result.vote==power->binding.vote && h.Context==power->binding.mmu_context &&
            (!power->resolved_api || RtlEqualMemory(&api,power->resolved_api,sizeof(api)))) {
            power->held=h;
            power->pt=api;
            return STATUS_SUCCESS;
        }
        status=STATUS_DEVICE_CONFIGURATION_ERROR;
    }
    h.InterfaceDereference(h.Context);
    return status;
}
