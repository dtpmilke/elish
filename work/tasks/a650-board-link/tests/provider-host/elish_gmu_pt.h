/* Host-only behavioral substitutes, never in the WDK include path.
   Not a Windows ABI or IRQL test. */
#pragma once
#include "ddr_owner.h"
#include <assert.h>
#include <pthread.h>
#include <stdatomic.h>
#include <string.h>
#include <stdlib.h>
typedef void VOID,*PVOID;
typedef int NTSTATUS,BOOLEAN,KIRQL;
typedef _Atomic int LONG;
typedef unsigned GUID;
typedef _Atomic int *PDEVICE_OBJECT;
typedef pthread_mutex_t KSPIN_LOCK;
enum { FALSE=0,TRUE=1,PASSIVE_LEVEL=0,DelayedWorkQueue=1,
    IRP_MJ_PNP=27,IRP_MN_START_DEVICE=0,IRP_MN_STOP_DEVICE=4,IRP_MN_REMOVE_DEVICE=2,
    IRP_MN_SURPRISE_REMOVAL=23,IRP_MN_QUERY_INTERFACE=8,
    STATUS_SUCCESS=0,STATUS_DEVICE_CONFIGURATION_ERROR=-10,STATUS_INVALID_PARAMETER=-11,
    STATUS_DEVICE_BUSY=-12,STATUS_DEVICE_NOT_READY=-13,STATUS_INVALID_DEVICE_STATE=-14,
    STATUS_NOT_SUPPORTED=-15,STATUS_INSUFFICIENT_RESOURCES=-16,
    ELISH_GMU_KERNEL_SID=5,ELISH_GMU_KERNEL_CB=3,ELISH_BOARD_INPUT_VERSION=1,
    ELISH_BOARD_NONBLOCKING_REMOVE=1, ELISH_BOARD_RESOLVE_MMU1=2 };
#define NT_SUCCESS(x) ((x)>=0)
#define KeGetCurrentIrql() 0
#define KeInitializeSpinLock(x) assert(!pthread_mutex_init(x,NULL))
#define KeAcquireSpinLock(x,y) do { *(y)=0; assert(!pthread_mutex_lock(x)); } while(0)
#define KeReleaseSpinLock(x,y) do { (void)(y); assert(!pthread_mutex_unlock(x)); } while(0)
#define InterlockedExchange(p,x) atomic_exchange(p,x)
static inline int nativeCompare(volatile LONG *p,int next,int prior) {
    atomic_compare_exchange_strong(p,&prior,next);
    return prior;
}
#define InterlockedCompareExchange(p,x,y) nativeCompare(p,x,y)
#define InterlockedIncrement(x) atomic_fetch_add(x,1)
#define InterlockedDecrement(x) (atomic_fetch_sub(x,1)-1)
#define ObReferenceObject(x) atomic_fetch_add(x,1)
#define ObDereferenceObject(x) assert(atomic_fetch_sub(x,1)>0)
#define RtlZeroMemory(x,n) memset(x,0,n)
#define RtlEqualMemory(x,y,n) (!memcmp(x,y,n))
#define RtlCopyMemory memcpy
#define _Use_decl_annotations_
typedef VOID IO_WORKITEM_ROUTINE(PDEVICE_OBJECT,PVOID);
typedef struct { PDEVICE_OBJECT device; IO_WORKITEM_ROUTINE *run; PVOID arg; } *PIO_WORKITEM;
extern int noWork;
extern PIO_WORKITEM waiting;
static inline PIO_WORKITEM IoAllocateWorkItem(PDEVICE_OBJECT d) {
    if(noWork) return NULL;
    PIO_WORKITEM w=calloc(1,sizeof(*w)); assert(w); w->device=d; return w;
}
static inline void IoQueueWorkItem(PIO_WORKITEM w, IO_WORKITEM_ROUTINE *run,int queue,PVOID arg) {
    assert(queue==DelayedWorkQueue && !waiting); w->arg=arg; w->run=run; waiting=w;
}
#define IoFreeWorkItem free
typedef struct { unsigned Size,Version; PVOID Context; void (*InterfaceReference)(PVOID);
    void (*InterfaceDereference)(PVOID); } INTERFACE;
typedef struct { unsigned MajorFunction,MinorFunction;
    struct { struct { const GUID *InterfaceType; unsigned Version,Size;
        INTERFACE *Interface; PVOID InterfaceSpecificData; } QueryInterface; } Parameters; } IO_STACK_LOCATION;
typedef struct { PDEVICE_OBJECT pdo,mmu1_pdo; } TestProfile;
typedef struct { TestProfile *profile; ElishDdrLock lock; unsigned sid,bank,hfi,log;
    void *reset_owner,*reset_held,*api,*stream,*domain,*clients,*applied; unsigned count;
    struct { void *owner,*pin,*unpin; unsigned active_slot; } apss; } ElishPlatformGrant;
typedef struct { PDEVICE_OBJECT pdo; void *mmu_context,*vote; BOOLEAN sclck_enabled; } ElishMmu1Binding;
typedef struct { void *context,*pin,*unpin,*observe,*resolve,*power_held,*coherentView; } ElishPtOwner;
typedef struct { PVOID context; int (*submit)(PVOID,uint64_t,BOOLEAN);
    int (*read_ack)(PVOID,unsigned,uint64_t *,unsigned *); } ElishConfigService;
typedef struct { const ElishPlatformGrant *grant; const ElishMmu1Binding *binding;
    const ElishPtOwner *owner; ElishDdrOwner *ledger; void *apss,*votes;
    const ElishConfigService *service; } ElishBoardResources;
typedef struct { INTERFACE header; const ElishBoardResources *resources; unsigned capabilities; } ElishBoardInput;
static const GUID ElishBoardInputGuid=123;

#define DbgPrintEx(...) abort()
