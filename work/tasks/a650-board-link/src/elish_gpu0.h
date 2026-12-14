#pragma once
#include "elish_platform_owner.h"

/* Private board interface, NOT provided by ACPI.sys. One successful query
   pins the immutable grant, both PDOs, and the shared ledger until removal.
   No active votes or hardware access across STOP. The board owner must
   preserve the reservations through STOP and revalidate on restart.
   REMOVE must return without waiting for this reference. Defer destruction
   of the grant, callbacks and ledger until the final drop after detach. */
#define ELISH_GRANT_VERSION 5u
static const GUID ElishGrantGuid =
    {0x0b26c96d,0xeb29,0x47b6,{0x92,0xf5,0x9c,0x5f,0x9f,0x6e,0x14,0x37}};
typedef struct ElishGrantInterface {
    INTERFACE header;
    const ElishPlatformGrant *grant;
    const ElishGmuProvider *provider;
    ElishDdrOwner *ledger;
} ElishGrantInterface;

typedef struct ElishGpu0 {
    ElishPlatformOwner owner;
    ElishGrantInterface lease;
    EX_RUNDOWN_REF gate;
    PDEVICE_OBJECT pdo;
    volatile LONG online;
} ElishGpu0;
typedef NTSTATUS (*ElishFetchGrant)(PDEVICE_OBJECT,ElishGrantInterface *);
NTSTATUS ElishGpu0Start(ElishGpu0 *,PDEVICE_OBJECT,PDEVICE_OBJECT,const CM_RESOURCE_LIST *,
                       const CM_RESOURCE_LIST *,ElishFetchGrant);
NTSTATUS ElishGpu0Query(ElishGpu0 *,const IO_STACK_LOCATION *);
void ElishGpu0Offline(ElishGpu0 *);
NTSTATUS ElishGpu0Drain(ElishGpu0 *);
NTSTATUS ElishGpu0OptionalStartStatus(ElishGpu0 *,NTSTATUS,NTSTATUS);
