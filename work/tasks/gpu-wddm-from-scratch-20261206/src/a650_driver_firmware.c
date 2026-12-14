#include "a650_render_platform.h"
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

NTSTATUS ElishCheckDriverFirmware(PDRIVER_OBJECT driver)
{
    if (!driver || KeGetCurrentIrql() != PASSIVE_LEVEL || KeAreAllApcsDisabled())
        return STATUS_INVALID_DEVICE_STATE;

    HANDLE directory;
    NTSTATUS status = IoGetDriverDirectory(driver, DriverDirectoryImage, 0, &directory);
    if (!NT_SUCCESS(status))
        return status;

    UNICODE_STRING gmu = RTL_CONSTANT_STRING(L"a650_gmu.bin");
    UNICODE_STRING sqe = RTL_CONSTANT_STRING(L"a650_sqe.fw");
    uint8_t *image;
    status = ReadDriverImage(directory, &gmu, ELISH_GMU_IMAGE_BYTES, &image);
    if (NT_SUCCESS(status)) {
        A650GmuFirmwarePlan plan;
        if (a650_gmu_fw_plan(image, ELISH_GMU_IMAGE_BYTES, &plan))
            status = STATUS_INVALID_IMAGE_FORMAT;
        ExFreePoolWithTag(image, ELISH_FW_TAG);
    }
    if (NT_SUCCESS(status)) {
        status = ReadDriverImage(directory, &sqe, ELISH_SQE_IMAGE_BYTES, &image);
        if (NT_SUCCESS(status)) {
            status = ElishValidateSqeFirmware(image, ELISH_SQE_IMAGE_BYTES);
            ExFreePoolWithTag(image, ELISH_FW_TAG);
        }
    }
    ZwClose(directory);
    return status;
}
