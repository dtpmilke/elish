#include "a650_hfi.h"

#define HFI_RING_WORDS (ELISH_HFI_PAGE_BYTES / sizeof(ULONG))
#define HFI_RING_MASK (HFI_RING_WORDS - 1u)
#define HFI_HEADER_WORDS(word) (((word) >> 8) & 0xffu)

typedef struct HfiQueueHeader {
    ULONG enabled;
    ULONG iova;
    ULONG type;
    ULONG words;
    ULONG message_words;
    ULONG dropped;
    ULONG rx_watermark;
    ULONG tx_watermark;
    volatile ULONG rx_request;
    ULONG tx_request;
    volatile ULONG read;
    volatile ULONG written;
} HfiQueueHeader;

typedef struct HfiTable {
    ULONG version;
    ULONG table_words;
    ULONG first_header;
    ULONG header_words;
    ULONG queues;
    ULONG active;
    HfiQueueHeader queue[ELISH_HFI_QUEUES];
} HfiTable;

C_ASSERT(FIELD_OFFSET(HfiTable, queue) == 24);
C_ASSERT(sizeof(HfiQueueHeader) == 48);
#ifdef ELISH_DUAL_HFI
C_ASSERT(sizeof(HfiTable) == 120);
C_ASSERT(sizeof(HfiTable) <= ELISH_HFI_RING_BASE);
#else
C_ASSERT(sizeof(HfiTable) == 168);
C_ASSERT(ELISH_HFI_RING_BASE == ((sizeof(HfiTable)+15u)&~15u));
#endif
C_ASSERT(ELISH_HFI_RING_BASE + ELISH_HFI_QUEUES*ELISH_HFI_PAGE_BYTES <= ELISH_HFI_BYTES);

void ElishInitHfiQueues(PVOID memory, ULONG iova)
{
    HfiTable *table = memory;
    RtlZeroMemory(memory, ELISH_HFI_BYTES);
    table->version = ELISH_HFI_VERSION;
    table->table_words = sizeof(*table) / sizeof(ULONG);
    table->first_header = FIELD_OFFSET(HfiTable, queue) / sizeof(ULONG);
    table->header_words = sizeof(HfiQueueHeader) / sizeof(ULONG);
    table->queues = table->active = RTL_NUMBER_OF(table->queue);

    for (ULONG i = 0; i < ELISH_HFI_QUEUES; ++i) {
        HfiQueueHeader *header = &table->queue[i];
        header->enabled = 1;
        header->iova = iova + ELISH_HFI_RING_BASE + i * ELISH_HFI_PAGE_BYTES;
        header->type = ELISH_HFI_TYPE | i;
#ifdef ELISH_DUAL_HFI
        header->rx_request = 1;
#endif
        header->words = HFI_RING_WORDS;
        header->rx_watermark = header->tx_watermark = 1;
    }
    KeMemoryBarrier();
}

NTSTATUS ElishWriteHfiCommand(PVOID memory, const ULONG *words, ULONG count)
{
    if (!memory || !words || !count || count > 0xffu || HFI_HEADER_WORDS(words[0]) != count)
        return STATUS_INVALID_PARAMETER;

    HfiQueueHeader *header = &((HfiTable *)memory)->queue[0];
    const ULONG read = header->read;
    const ULONG written = header->written;
    const ULONG padded = (count + 3u) & ~3u;
    if ((read | written) >= HFI_RING_WORDS || ((read | written) & 3u))
        return STATUS_DATA_ERROR;
    if (((read - written - 1u) & HFI_RING_MASK) < padded)
        return STATUS_BUFFER_TOO_SMALL;

    KeMemoryBarrier();
    volatile ULONG *ring = (ULONG *)((UCHAR *)memory + ELISH_HFI_RING_BASE);
    for (ULONG i = 0; i < count; ++i)
        ring[(written + i) & HFI_RING_MASK] = words[i];
    for (ULONG i = count; i < padded; ++i)
        ring[(written + i) & HFI_RING_MASK] = 0xfafafafau;
    KeMemoryBarrier();
    header->written = (written + padded) & HFI_RING_MASK;
    KeMemoryBarrier();
    return STATUS_SUCCESS;
}

NTSTATUS ElishReadHfiResponse(PVOID memory, ULONG *words, ULONG capacity, ULONG *count)
{
    if (!memory || !words || !count)
        return STATUS_INVALID_PARAMETER;

    *count = 0;
    HfiQueueHeader *header = &((HfiTable *)memory)->queue[1];
    const ULONG read = header->read;
    const ULONG written = header->written;
    if ((read | written) >= HFI_RING_WORDS || ((read | written) & 3u))
        return STATUS_DATA_ERROR;
    const ULONG available = (written - read) & HFI_RING_MASK;
    if (!available) {
        header->rx_request = 1;
        KeMemoryBarrier();
        return STATUS_SUCCESS;
    }

    KeMemoryBarrier();
    const volatile ULONG *ring = (ULONG *)((UCHAR *)memory + ELISH_HFI_RING_BASE + ELISH_HFI_PAGE_BYTES);
    const ULONG first = ring[read];
    const ULONG length = HFI_HEADER_WORDS(first);
    const ULONG padded = (length + 3u) & ~3u;
    if (!length || padded > available)
        return STATUS_DATA_ERROR;
    if (length > capacity)
        return STATUS_BUFFER_TOO_SMALL;

    words[0] = first;
    for (ULONG i = 1; i < length; ++i)
        words[i] = ring[(read + i) & HFI_RING_MASK];
    KeMemoryBarrier();
    header->read = (read + padded) & HFI_RING_MASK;
    *count = length;
    return STATUS_SUCCESS;
}
