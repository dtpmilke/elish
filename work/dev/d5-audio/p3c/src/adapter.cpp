/*
 * adapter.cpp — точка входа elishwav.sys: PortCls-адаптер + KMDF в miniport-режиме
 * (как SysVad/SimpleAudioSample). WDF нужен только ради IoTarget'ов GLINK и I2C (SPB).
 *
 *   DriverEntry: WdfDriverCreate(WdfDriverInitNoDispatchOverride) → PcInitializeAdapterDriver;
 *                перехват IRP_MJ_PNP (останов платформы до того, как PortCls удалит FDO).
 *   AddDevice:   PcAddAdapterDevice (наш хвост расширения — после PORT_CLASS_DEVICE_EXTENSION_SIZE).
 *   StartDevice: WdfDeviceMiniportCreate (один раз), I2C Connection ID из ресурсов, запуск платформы,
 *                подустройства "Wave"/"Topology", физическая связь Wave.1 → Topology.0.
 */
#include <initguid.h>   /* IID_/CLSID_ PortCls и GUID'ы WDM — здесь (DECLSPEC_SELECTANY) */
#include "common.h"

extern "C" NTKERNELAPI PDEVICE_OBJECT IoGetLowerDeviceObject(_In_ PDEVICE_OBJECT DeviceObject);

typedef struct _ELW_EXT {
    PELISH_PLAT Plat;
    WDFDEVICE   Wdf;
} ELW_EXT, *PELW_EXT;

static PELW_EXT Ext(PDEVICE_OBJECT d)
{
    return (PELW_EXT)((PUCHAR)d->DeviceExtension + PORT_CLASS_DEVICE_EXTENSION_SIZE);
}

static PDRIVER_UNLOAD g_PcUnload;

/* ---------- operator new/delete ---------- */
void * __cdecl operator new(size_t Size, POOL_FLAGS Flags, ULONG Tag) noexcept
{
    return ExAllocatePool2(Flags, Size, Tag);      /* память обнулена */
}
void __cdecl operator delete(void *p)
{
    if (p) ExFreePool(p);
}
void __cdecl operator delete(void *p, size_t Size)
{
    UNREFERENCED_PARAMETER(Size);
    if (p) ExFreePool(p);
}

/* чисто виртуальные методы не вызываются (интерфейсы DECLSPEC_NOVTABLE), но символ может понадобиться */
extern "C" int __cdecl _purecall(void)
{
    KeBugCheckEx(0xE15A0001, 0, 0, 0, 0);
}

/* ---------- общий обработчик BASICSUPPORT ---------- */
NTSTATUS ElwBasicSupport(PPCPROPERTY_REQUEST Req, ULONG Flags, ULONG VarType)
{
    if (Req->ValueSize >= sizeof(KSPROPERTY_DESCRIPTION)) {
        PKSPROPERTY_DESCRIPTION d = (PKSPROPERTY_DESCRIPTION)Req->Value;
        d->AccessFlags = Flags;
        d->DescriptionSize = sizeof(KSPROPERTY_DESCRIPTION);
        d->PropTypeSet.Set = KSPROPTYPESETID_General;
        d->PropTypeSet.Id = VarType;
        d->PropTypeSet.Flags = 0;
        d->MembersListCount = 0;
        d->Reserved = 0;
        Req->ValueSize = sizeof(KSPROPERTY_DESCRIPTION);
        return STATUS_SUCCESS;
    }
    if (Req->ValueSize >= sizeof(ULONG)) {
        *(PULONG)Req->Value = Flags;
        Req->ValueSize = sizeof(ULONG);
        return STATUS_SUCCESS;
    }
    if (Req->ValueSize == 0) {
        Req->ValueSize = sizeof(KSPROPERTY_DESCRIPTION);
        return STATUS_BUFFER_OVERFLOW;
    }
    return STATUS_BUFFER_TOO_SMALL;
}

/* ---------- подустройство: порт + минипорт + PcRegisterSubdevice ---------- */
static NTSTATUS InstallSubdevice(PDEVICE_OBJECT Dev, PIRP Irp, PCWSTR Name, REFGUID PortClsid,
                                 PUNKNOWN Miniport, PRESOURCELIST Res, PUNKNOWN *OutPort)
{
    PPORT port = NULL;
    NTSTATUS st;
    *OutPort = NULL;
    st = PcNewPort(&port, PortClsid);
    if (!NT_SUCCESS(st)) return st;
    st = port->Init(Dev, Irp, Miniport, NULL, Res);
    if (NT_SUCCESS(st))
        st = PcRegisterSubdevice(Dev, (PWSTR)Name, port);
    if (!NT_SUCCESS(st)) {
        port->Release();
        return st;
    }
    *OutPort = port;
    return STATUS_SUCCESS;
}

static NTSTATUS StartDevice(PDEVICE_OBJECT Dev, PIRP Irp, PRESOURCELIST Res)
{
    PELW_EXT e = Ext(Dev);
    PDEVICE_OBJECT pdo = NULL;
    PUNKNOWN mWave = NULL, mTopo = NULL, pWave = NULL, pTopo = NULL;
    LARGE_INTEGER ids[8];
    ULONG i, n = 0, cnt;
    NTSTATUS st;

    st = PcGetPhysicalDeviceObject(Dev, &pdo);
    if (!NT_SUCCESS(st)) return st;

    if (!e->Plat) {
        st = PlatCreate(&e->Plat);
        if (!NT_SUCCESS(st)) return st;
    }
    if (!e->Wdf) {
        PDEVICE_OBJECT lower = IoGetLowerDeviceObject(Dev);
        st = WdfDeviceMiniportCreate(WdfGetDriver(), WDF_NO_OBJECT_ATTRIBUTES, Dev, lower, pdo, &e->Wdf);
        if (lower) ObDereferenceObject(lower);
        if (!NT_SUCCESS(st)) { e->Wdf = NULL; return st; }
    }
    PlatSetDevice(e->Plat, e->Wdf, pdo);

    /* I2C усилителей: CmResourceTypeConnection / SERIAL / I2C в порядке ACPI */
    cnt = Res->NumberOfEntriesOfType(CmResourceTypeConnection);
    for (i = 0; i < cnt && n < RTL_NUMBER_OF(ids); i++) {
        PCM_PARTIAL_RESOURCE_DESCRIPTOR d = Res->FindTranslatedEntry(CmResourceTypeConnection, i);
        if (d && d->u.Connection.Class == CM_RESOURCE_CONNECTION_CLASS_SERIAL &&
            d->u.Connection.Type == CM_RESOURCE_CONNECTION_TYPE_SERIAL_I2C) {
            ids[n].LowPart = d->u.Connection.IdLowPart;
            ids[n].HighPart = (LONG)d->u.Connection.IdHighPart;
            n++;
        }
    }
    PlatSetConnections(e->Plat, n, ids);

    /* платформа поднимается в фоне; её ошибки не валят старт устройства (видны в Device Parameters) */
    PlatStart(e->Plat);

    st = CreateMiniportWaveRT(&mWave, e->Plat);
    if (NT_SUCCESS(st)) st = CreateMiniportTopology(&mTopo, e->Plat);
    if (NT_SUCCESS(st)) st = InstallSubdevice(Dev, Irp, L"Wave", CLSID_PortWaveRT, mWave, Res, &pWave);
    if (NT_SUCCESS(st)) st = InstallSubdevice(Dev, Irp, L"Topology", CLSID_PortTopology, mTopo, Res, &pTopo);
    if (NT_SUCCESS(st)) st = PcRegisterPhysicalConnection(Dev, pWave, WAVE_PIN_BRIDGE, pTopo, TOPO_PIN_BRIDGE);

    if (pWave) pWave->Release();
    if (pTopo) pTopo->Release();
    if (mWave) mWave->Release();
    if (mTopo) mTopo->Release();
    return st;
}

static NTSTATUS AddDevice(PDRIVER_OBJECT Drv, PDEVICE_OBJECT Pdo)
{
    return PcAddAdapterDevice(Drv, Pdo, StartDevice, 4, PORT_CLASS_DEVICE_EXTENSION_SIZE + sizeof(ELW_EXT));
}

/* PnP: платформу останавливаем до PortCls (на REMOVE он удаляет FDO), WDF-объект — до IoDeleteDevice */
static NTSTATUS PnpHandler(PDEVICE_OBJECT Dev, PIRP Irp)
{
    PIO_STACK_LOCATION s = IoGetCurrentIrpStackLocation(Irp);
    PELW_EXT e = Ext(Dev);
    PELISH_PLAT dead = NULL;
    NTSTATUS st;

    switch (s->MinorFunction) {
    case IRP_MN_STOP_DEVICE:
    case IRP_MN_SURPRISE_REMOVAL:
        if (e->Plat) PlatStop(e->Plat);
        break;
    case IRP_MN_REMOVE_DEVICE:
        if (e->Plat) PlatStop(e->Plat);
        if (e->Wdf) { WdfObjectDelete(e->Wdf); e->Wdf = NULL; }
        dead = e->Plat;
        e->Plat = NULL;
        break;
    default:
        break;
    }
    st = PcDispatchIrp(Dev, Irp);
    if (dead) PlatDestroy(dead);          /* минипорты уже отпущены PortCls */
    return st;
}

static VOID DriverUnload(PDRIVER_OBJECT Drv)
{
    if (g_PcUnload) g_PcUnload(Drv);
    if (WdfGetDriver()) WdfDriverMiniportUnload(WdfGetDriver());
}

extern "C" NTSTATUS DriverEntry(PDRIVER_OBJECT Drv, PUNICODE_STRING Reg)
{
    WDF_DRIVER_CONFIG cfg;
    NTSTATUS st;

    WDF_DRIVER_CONFIG_INIT(&cfg, WDF_NO_EVENT_CALLBACK);
    cfg.DriverInitFlags |= WdfDriverInitNoDispatchOverride;
    cfg.DriverPoolTag = ELW_TAG;
    st = WdfDriverCreate(Drv, Reg, WDF_NO_OBJECT_ATTRIBUTES, &cfg, WDF_NO_HANDLE);
    if (!NT_SUCCESS(st)) return st;

    st = PcInitializeAdapterDriver(Drv, Reg, AddDevice);
    if (!NT_SUCCESS(st)) {
        WdfDriverMiniportUnload(WdfGetDriver());
        return st;
    }
    Drv->MajorFunction[IRP_MJ_PNP] = PnpHandler;
    g_PcUnload = Drv->DriverUnload;
    Drv->DriverUnload = DriverUnload;
    return STATUS_SUCCESS;
}
