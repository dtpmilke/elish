#include "a650_render_platform.h"
#include "a650_board.h"

NTSTATUS ElishOpenRenderPlatform(PDRIVER_OBJECT driver, const DXGK_DEVICE_INFO *info, const ElishRuntimeProfile *runtime,
                                const DXGKRNL_INTERFACE *dxgk, A650Engine *engine,
                                A650RenderBackend *backend, ElishA650DriverFirmware *owner)
{
    A650HardwarePort port = {0};
    if (engine->stage != A650_ENGINE_OFF && a650_engine_close(engine))
        return STATUS_IO_DEVICE_ERROR;

    /* No old image may be discarded while a failed stop still owns a stage. */
    ElishReleaseDriverFirmware(owner);
    NTSTATUS status = ElishAcquireA650Port(driver, info, runtime, dxgk, &port, owner);
    if (!NT_SUCCESS(status))
        return status;
    volatile LONG *users = runtime && runtime->native_port ? &runtime->native_port->io_users : NULL;
    const A650EngineStartResult result = a650_engine_open_guarded(engine,&port,backend,users);
    if (result == A650_START_OK)
        return STATUS_SUCCESS;
    if (engine->stage == A650_ENGINE_OFF)
        ElishReleaseDriverFirmware(owner);

    static const char *const phase[] = {
        "ok", "port", "power", "smmu", "gmu-setup", "cm3-timeout", "hfi-setup",
        "hfi-queue-timeout", "hfi-ack-timeout", "hfi-protocol", "sqe", "gmu-firmware",
        "zap-load", "zap-auth", "cp-init", "cp-secure-exit",
        "gx-hold", "gx-status-unreadable", "gx-timeout"
    };
    C_ASSERT(RTL_NUMBER_OF(phase) == A650_START_GX_TIMEOUT + 1);
    status = STATUS_IO_DEVICE_ERROR;
    if (result == A650_START_CM3_TIMEOUT || result == A650_START_HFI_QUEUE_TIMEOUT ||
        result == A650_START_HFI_ACK_TIMEOUT || result == A650_START_GX_TIMEOUT)
        status = STATUS_IO_TIMEOUT;
    if (result == A650_START_GMU_FIRMWARE)
        status = STATUS_INVALID_IMAGE_FORMAT;
    DbgPrintEx(DPFLTR_IHVVIDEO_ID, DPFLTR_ERROR_LEVEL,
               "ELISH_A650_START phase=%s status=0x%08lx remaining_stage=%u\n",
               phase[result], (ULONG)status, (unsigned)engine->stage);
    return status;
}
