#include <ntddk.h>
#include <dispmprt.h>
const ULONG layout[] = {
    FIELD_OFFSET(DRIVER_INITIALIZATION_DATA, DxgkDdiSetPowerComponentFState),
    FIELD_OFFSET(DXGKRNL_INTERFACE, DxgkCbSetPowerComponentActive),
    FIELD_OFFSET(DXGKRNL_INTERFACE, DxgkCbSetPowerComponentIdle),
    FIELD_OFFSET(DXGKRNL_INTERFACE, DxgkCbCompleteFStateTransition)
};
