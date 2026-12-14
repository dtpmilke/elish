#ifndef ELISH_QCSMMU_QUERY_H
#define ELISH_QCSMMU_QUERY_H
#include <ntddk.h>
#include <wdf.h>
typedef struct ElishQcsmmuProbe {
    USHORT version, size;
} ElishQcsmmuProbe;
/* PASSIVE_LEVEL. Caller owns an opened WDF target and serializes against
   query/remove/close; assert the pinned driver package before calling.
   This function never retains interface references or calls private methods. */
NTSTATUS ElishQueryGmuSmmuContract(WDFIOTARGET target, ElishQcsmmuProbe *result);
#endif
