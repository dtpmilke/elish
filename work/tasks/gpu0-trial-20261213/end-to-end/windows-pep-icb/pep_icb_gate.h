#ifndef ELISH_PEP_ICB_GATE_H
#define ELISH_PEP_ICB_GATE_H
#include <ntddk.h>
#include <wdf.h>
#include "ddr_owner.h"

typedef struct {
    NTSTATUS open_status, cfg_status, ddr_status;
    ULONG cfg_nodes, ddr_nodes;
} ElishPepIcbRoutes;

/* PinnedImageBase must come from a trusted, independently verified loaded
 * copy of qcpep8250-lpi. This only checks route discovery. It cannot grant
 * the caller a TCS slot or ownership of the shared BCM values. */
_IRQL_requires_(PASSIVE_LEVEL)
NTSTATUS ElishPepQueryAdrenoRoutes(WDFIOTARGET Target,PVOID PinnedImageBase,
                                 ElishPepIcbRoutes *Routes);
#endif
