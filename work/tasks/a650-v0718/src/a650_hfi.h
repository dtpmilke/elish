#ifndef ELISH_A650_HFI_H
#define ELISH_A650_HFI_H

#include <ntddk.h>

#define ELISH_HFI_PAGE_BYTES 0x1000u
#define ELISH_HFI_BYTES (4u * ELISH_HFI_PAGE_BYTES)

/* Access the coherent CPU view while the platform owns the GMU mapping.
   One host worker owns command production and response consumption. */
void ElishInitHfiQueues(PVOID memory, ULONG iova);
NTSTATUS ElishWriteHfiCommand(PVOID memory, const ULONG *words, ULONG count);
NTSTATUS ElishReadHfiResponse(PVOID memory, ULONG *words, ULONG capacity, ULONG *count);

#endif
