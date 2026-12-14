#ifndef ELISH_A650_HFI_H
#define ELISH_A650_HFI_H

#include <ntddk.h>

#define ELISH_HFI_PAGE_BYTES 0x1000u
#define ELISH_HFI_BYTES (4u * ELISH_HFI_PAGE_BYTES)
/* Fixed before CM3 starts. Never derive CPU offsets from shared memory. */
#ifdef ELISH_DUAL_HFI
#define ELISH_HFI_RING_BASE ELISH_HFI_PAGE_BYTES
#define ELISH_HFI_QUEUES 2u
#define ELISH_HFI_VERSION 0u
#define ELISH_HFI_TYPE 0xa00u
#else
#define ELISH_HFI_RING_BASE 0xb0u
#define ELISH_HFI_QUEUES 3u
#define ELISH_HFI_VERSION 0x20u
#define ELISH_HFI_TYPE 0x100u
#endif

/* Access the coherent CPU view while the platform owns the GMU mapping.
   One host worker owns command production and response consumption. */
void ElishInitHfiQueues(PVOID memory, ULONG iova);
NTSTATUS ElishWriteHfiCommand(PVOID memory, const ULONG *words, ULONG count);
NTSTATUS ElishReadHfiResponse(PVOID memory, ULONG *words, ULONG capacity, ULONG *count);

#endif
