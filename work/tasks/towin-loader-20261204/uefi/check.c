#include <Uefi.h>
#include <Protocol/BlockIo.h>
#include <Protocol/PartitionInfo.h>

#include "hash.h"

enum {
    ImageBytes = 2000896,
    MinBlockBytes = 512,
    MaxBlockBytes = 65536,
    MaxAlignment = 1024 * 1024,
};

static EFI_GUID PartitionInfoGuid = EFI_PARTITION_INFO_PROTOCOL_GUID
static EFI_GUID BlockIoGuid = EFI_BLOCK_IO_PROTOCOL_GUID;
static const CHAR16 ExpectedPartitionName[] = L"boot_b";
static const UINT8 ExpectedDigest[SHA256_BYTES] = {
    0xb6, 0x35, 0xaa, 0xca, 0x79, 0xb5, 0xc2, 0x5d,
    0x79, 0xbf, 0x10, 0x75, 0x88, 0x51, 0xa7, 0x0a,
    0x8e, 0xb2, 0xdb, 0x7f, 0x74, 0xbc, 0x01, 0x9f,
    0xd1, 0xe0, 0x73, 0x1e, 0x71, 0xd3, 0xfe, 0xc2,
};

static BOOLEAN IsBootB(const EFI_PARTITION_INFO_PROTOCOL *info)
{
    if (info->Revision < EFI_PARTITION_INFO_PROTOCOL_REVISION
            || info->Type != PARTITION_TYPE_GPT) {
        return FALSE;
    }
    for (UINTN i = 0; i < sizeof(ExpectedPartitionName) / sizeof(CHAR16); ++i) {
        if (info->Info.Gpt.PartitionName[i] != ExpectedPartitionName[i]) {
            return FALSE;
        }
    }
    return TRUE;
}

static EFI_STATUS FindUniqueBootB(EFI_BOOT_SERVICES *services, EFI_HANDLE *selected)
{
    UINTN handle_count;
    EFI_HANDLE *handles;
    EFI_HANDLE match = NULL;
    EFI_STATUS status = services->LocateHandleBuffer(
        ByProtocol, &PartitionInfoGuid, NULL, &handle_count, &handles);
    if (EFI_ERROR(status)) {
        return status;
    }

    for (UINTN i = 0; i < handle_count; ++i) {
        EFI_PARTITION_INFO_PROTOCOL *info = NULL;
        status = services->HandleProtocol(handles[i], &PartitionInfoGuid, (VOID **)&info);
        if (EFI_ERROR(status) || info == NULL) {
            status = EFI_ERROR(status) ? status : EFI_PROTOCOL_ERROR;
            break;
        }
        if (IsBootB(info)) {
            if (match != NULL || info->System != 0) {
                status = EFI_COMPROMISED_DATA;
                break;
            }
            match = handles[i];
        }
    }
    services->FreePool(handles);
    if (EFI_ERROR(status)) {
        return status;
    }
    if (match == NULL) {
        return EFI_NOT_FOUND;
    }
    *selected = match;
    return EFI_SUCCESS;
}

static BOOLEAN IsPowerOfTwo(UINTN value)
{
    return value != 0 && (value & (value - 1)) == 0;
}

static EFI_STATUS VerifyImage(EFI_BOOT_SERVICES *services, EFI_BLOCK_IO_PROTOCOL *block)
{
    const EFI_BLOCK_IO_MEDIA *media = block->Media;
    if (media == NULL || block->ReadBlocks == NULL
            || !media->LogicalPartition || media->RemovableMedia) {
        return EFI_UNSUPPORTED;
    }
    if (!media->MediaPresent) {
        return EFI_NO_MEDIA;
    }

    UINTN block_bytes = media->BlockSize;
    UINTN alignment = media->IoAlign > 1 ? media->IoAlign : 1;
    if (block_bytes < MinBlockBytes || block_bytes > MaxBlockBytes
            || !IsPowerOfTwo(block_bytes) || !IsPowerOfTwo(alignment)
            || alignment > MaxAlignment) {
        return EFI_UNSUPPORTED;
    }
    UINTN blocks = (ImageBytes + block_bytes - 1) / block_bytes;
    if (blocks - 1 > media->LastBlock) {
        return EFI_BAD_BUFFER_SIZE;
    }

    UINTN read_size = blocks * block_bytes;
    VOID *allocation;
    EFI_STATUS status = services->AllocatePool(
        EfiBootServicesData, read_size + alignment - 1, &allocation);
    if (EFI_ERROR(status)) {
        return status;
    }
    UINT8 *buffer = (UINT8 *)(((UINTN)allocation + alignment - 1) & ~(alignment - 1));
    status = block->ReadBlocks(block, media->MediaId, 0, read_size, buffer);
    if (!EFI_ERROR(status)) {
        UINT8 digest[SHA256_BYTES];
        Sha256(buffer, ImageBytes, digest);
        for (UINTN i = 0; i < SHA256_BYTES; ++i) {
            if (digest[i] != ExpectedDigest[i]) {
                status = EFI_SECURITY_VIOLATION;
                break;
            }
        }
    }
    services->FreePool(allocation);
    return status;
}

EFI_STATUS EFIAPI UefiMain(EFI_HANDLE image_handle, EFI_SYSTEM_TABLE *system)
{
    (void)image_handle;
    EFI_BOOT_SERVICES *services = system->BootServices;
    EFI_HANDLE partition;
    EFI_STATUS status = FindUniqueBootB(services, &partition);
    if (!EFI_ERROR(status)) {
        EFI_BLOCK_IO_PROTOCOL *block = NULL;
        status = services->HandleProtocol(partition, &BlockIoGuid, (VOID **)&block);
        if (!EFI_ERROR(status)) {
            status = block == NULL ? EFI_PROTOCOL_ERROR : VerifyImage(services, block);
        }
    }
    if (system->ConOut != NULL) {
        system->ConOut->OutputString(system->ConOut, EFI_ERROR(status)
            ? L"boot_b: bdfsid verification failed.\r\n"
            : L"boot_b: bdfsid SHA-256 matches (read only).\r\n");
    }
    return status;
}
