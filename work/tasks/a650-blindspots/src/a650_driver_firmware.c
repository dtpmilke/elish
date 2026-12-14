#include "a650_driver_firmware.h"
#include "a650_windows_io.h"

#define ELISH_FW_TAG 'f6LE'
#define ELISH_GMU_IMAGE_BYTES 41548u

static NTSTATUS ReadDriverImage(HANDLE directory, UNICODE_STRING *name, ULONG bytes, uint8_t **out)
{
    *out = NULL;
    OBJECT_ATTRIBUTES attributes;
    InitializeObjectAttributes(&attributes, name,
                               OBJ_KERNEL_HANDLE | OBJ_CASE_INSENSITIVE | OBJ_DONT_REPARSE,
                               directory, NULL);
    IO_STATUS_BLOCK io;
    HANDLE file;
    NTSTATUS status = ZwOpenFile(&file, FILE_READ_DATA | FILE_READ_ATTRIBUTES | SYNCHRONIZE, &attributes,
                                &io, FILE_SHARE_READ, FILE_NON_DIRECTORY_FILE | FILE_SYNCHRONOUS_IO_NONALERT);
    if (!NT_SUCCESS(status))
        return status;

    FILE_STANDARD_INFORMATION info;
    status = ZwQueryInformationFile(file, &io, &info, sizeof(info), FileStandardInformation);
    if (NT_SUCCESS(status) && info.EndOfFile.QuadPart != bytes)
        status = STATUS_INVALID_IMAGE_FORMAT;
    if (NT_SUCCESS(status)) {
        uint8_t *image = ExAllocatePool2(POOL_FLAG_NON_PAGED, bytes, ELISH_FW_TAG);
        if (image) {
            LARGE_INTEGER offset = {0};
            status = ZwReadFile(file, NULL, NULL, NULL, &io, image, bytes, &offset, NULL);
            if (NT_SUCCESS(status) && io.Information != bytes)
                status = STATUS_INVALID_IMAGE_FORMAT;
            if (NT_SUCCESS(status))
                *out = image;
            else
                ExFreePoolWithTag(image, ELISH_FW_TAG);
        } else {
            status = STATUS_INSUFFICIENT_RESOURCES;
        }
    }

    ZwClose(file);
    return status;
}

void ElishReleaseDriverFirmware(ElishA650DriverFirmware *firmware)
{
    if (!firmware)
        return;
    if (firmware->sqe_image)
        ExFreePoolWithTag(firmware->sqe_image, ELISH_FW_TAG);
    if (firmware->gmu_image)
        ExFreePoolWithTag(firmware->gmu_image, ELISH_FW_TAG);
    RtlZeroMemory(firmware, sizeof(*firmware));
}

NTSTATUS ElishAcquireDriverFirmware(PDRIVER_OBJECT driver, ElishA650DriverFirmware *firmware)
{
    if (!driver || !firmware || firmware->gmu_image || firmware->sqe_image ||
        firmware->gmu_image_bytes || firmware->sqe_image_bytes ||
        KeGetCurrentIrql() != PASSIVE_LEVEL || KeAreAllApcsDisabled())
        return STATUS_INVALID_DEVICE_STATE;

    HANDLE directory;
    NTSTATUS status = IoGetDriverDirectory(driver, DriverDirectoryImage, 0, &directory);
    if (!NT_SUCCESS(status))
        return status;

    UNICODE_STRING gmu = RTL_CONSTANT_STRING(L"a650_gmu.bin");
    UNICODE_STRING sqe = RTL_CONSTANT_STRING(L"a650_sqe.fw");
    ElishA650DriverFirmware loaded = {0};
    status = ReadDriverImage(directory, &gmu, ELISH_GMU_IMAGE_BYTES, &loaded.gmu_image);
    if (NT_SUCCESS(status)) {
        A650GmuFirmwarePlan plan;
        if (a650_gmu_fw_plan(loaded.gmu_image, ELISH_GMU_IMAGE_BYTES, &plan))
            status = STATUS_INVALID_IMAGE_FORMAT;
    }
    if (NT_SUCCESS(status)) {
        status = ReadDriverImage(directory, &sqe, ELISH_SQE_IMAGE_BYTES, &loaded.sqe_image);
        if (NT_SUCCESS(status))
            status = ElishValidateSqeFirmware(loaded.sqe_image, ELISH_SQE_IMAGE_BYTES);
    }
    ZwClose(directory);
    if (NT_SUCCESS(status)) {
        loaded.gmu_image_bytes = ELISH_GMU_IMAGE_BYTES;
        loaded.sqe_image_bytes = ELISH_SQE_IMAGE_BYTES;
        *firmware = loaded;
    } else {
        ElishReleaseDriverFirmware(&loaded);
    }
    return status;
}

NTSTATUS ElishCheckDriverFirmware(PDRIVER_OBJECT driver)
{
    ElishA650DriverFirmware loaded = {0};
    NTSTATUS status = ElishAcquireDriverFirmware(driver, &loaded);
    ElishReleaseDriverFirmware(&loaded);
    return status;
}
