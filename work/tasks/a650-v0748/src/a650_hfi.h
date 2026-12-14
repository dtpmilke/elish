#ifndef ELISH_A650_HFI_H
#define ELISH_A650_HFI_H

#include <ntddk.h>

#define ELISH_HFI_PAGE_BYTES 0x1000u
#define ELISH_HFI_BYTES (4u * ELISH_HFI_PAGE_BYTES)
/* FWT4B, three 1024-word rings after the 16-byte aligned header. */
#define ELISH_HFI_RING_BASE 0xb0u

/* Access the coherent CPU view while the platform owns the GMU mapping.
   One host worker owns command production and response consumption. */
void ElishInitHfiQueues(PVOID memory, ULONG iova);
NTSTATUS ElishWriteHfiCommand(PVOID memory, const ULONG *words, ULONG count);
NTSTATUS ElishReadHfiResponse(PVOID memory, ULONG *words, ULONG capacity, ULONG *count);

#endif
