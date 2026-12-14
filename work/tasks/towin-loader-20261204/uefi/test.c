#include <Uefi.h>
#include <Protocol/BlockIo.h>
#include <Protocol/PartitionInfo.h>

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "hash.h"

enum { IMAGE_BYTES = 2000896, BUFFER_BYTES = IMAGE_BYTES + 65536 };

static const EFI_GUID partition_guid = EFI_PARTITION_INFO_PROTOCOL_GUID
static const EFI_GUID block_guid = EFI_BLOCK_IO_PROTOCOL_GUID;
static const CHAR16 boot_b[] = L"boot_b";
static const CHAR16 boot_a[] = L"boot_a";
static EFI_PARTITION_INFO_PROTOCOL partition[2];
static EFI_BLOCK_IO_PROTOCOL block;
static EFI_BLOCK_IO_MEDIA media;
static UINT8 image[BUFFER_BYTES];
static UINTN reads;
static UINTN allocations;
static BOOLEAN read_fails;

EFI_STATUS EFIAPI UefiMain(EFI_HANDLE image_handle, EFI_SYSTEM_TABLE *system);

static void Require(int condition, const char *message)
{
    if (!condition) {
        fprintf(stderr, "%s\n", message);
        exit(EXIT_FAILURE);
    }
}

static EFI_STATUS EFIAPI Allocate(EFI_MEMORY_TYPE type, UINTN size, VOID **buffer)
{
    Require(type == EfiBootServicesData, "unexpected allocation type");
    *buffer = malloc(size);
    if (*buffer == NULL) {
        return EFI_OUT_OF_RESOURCES;
    }
    ++allocations;
    return EFI_SUCCESS;
}

static EFI_STATUS EFIAPI Free(VOID *allocation)
{
    Require(allocation != NULL && allocations != 0, "unexpected free");
    free(allocation);
    --allocations;
    return EFI_SUCCESS;
}

static EFI_STATUS EFIAPI Locate(EFI_LOCATE_SEARCH_TYPE search, EFI_GUID *guid,
    VOID *key, UINTN *count, EFI_HANDLE **handles)
{
    Require(search == ByProtocol && key == NULL
        && memcmp(guid, &partition_guid, sizeof(*guid)) == 0,
        "unexpected locate request");
    *count = 2;
    EFI_STATUS status = Allocate(EfiBootServicesData, 2 * sizeof(**handles), (VOID **)handles);
    if (EFI_ERROR(status)) {
        return status;
    }
    (*handles)[0] = &partition[0];
    (*handles)[1] = &partition[1];
    return EFI_SUCCESS;
}

static EFI_STATUS EFIAPI Handle(EFI_HANDLE handle, EFI_GUID *guid, VOID **interface)
{
    Require(handle == &partition[0] || handle == &partition[1], "unexpected handle");
    if (memcmp(guid, &partition_guid, sizeof(*guid)) == 0) {
        *interface = handle;
        return EFI_SUCCESS;
    }
    Require(memcmp(guid, &block_guid, sizeof(*guid)) == 0 && handle == &partition[1],
        "BlockIo selected the wrong partition");
    *interface = &block;
    return EFI_SUCCESS;
}

static EFI_STATUS EFIAPI Read(EFI_BLOCK_IO_PROTOCOL *protocol,
    UINT32 media_id, EFI_LBA lba, UINTN size, VOID *buffer)
{
    ++reads;
    Require(protocol == &block && media_id == media.MediaId && lba == 0,
        "wrong read target");
    Require(size == ((IMAGE_BYTES + media.BlockSize - 1) / media.BlockSize) * media.BlockSize,
        "wrong read length");
    Require(media.IoAlign <= 1 || (UINTN)buffer % media.IoAlign == 0,
        "buffer alignment violated");
    if (read_fails) {
        return EFI_DEVICE_ERROR;
    }
    memcpy(buffer, image, size);
    return EFI_SUCCESS;
}

static EFI_STATUS EFIAPI Write(EFI_BLOCK_IO_PROTOCOL *protocol,
    UINT32 media_id, EFI_LBA lba, UINTN size, VOID *buffer)
{
    (void)protocol;
    (void)media_id;
    (void)lba;
    (void)size;
    (void)buffer;
    Require(FALSE, "unexpected block write");
    return EFI_UNSUPPORTED;
}

static void SetPartition(UINTN i, const CHAR16 *name)
{
    memset(&partition[i], 0, sizeof(partition[i]));
    partition[i].Revision = EFI_PARTITION_INFO_PROTOCOL_REVISION;
    partition[i].Type = PARTITION_TYPE_GPT;
    for (UINTN j = 0; j <= 6; ++j) {
        partition[i].Info.Gpt.PartitionName[j] = name[j];
    }
}

static void TestCase(UINT32 block_size, UINT32 alignment, UINTN last_block,
    EFI_STATUS expected, UINTN expected_reads, const char *label)
{
    EFI_BOOT_SERVICES services = {
        .AllocatePool = Allocate,
        .FreePool = Free,
        .HandleProtocol = Handle,
        .LocateHandleBuffer = Locate,
    };
    EFI_SYSTEM_TABLE system = { .BootServices = &services };
    media.BlockSize = block_size;
    media.IoAlign = alignment;
    media.LastBlock = last_block;
    reads = 0;
    EFI_STATUS result = UefiMain(NULL, &system);
    Require(result == expected, label);
    Require(reads == expected_reads, "wrong read count");
    Require(allocations == 0, "allocation leaked");
    puts(label);
}

int main(int argc, char **argv)
{
    Require(argc == 2, "pass the local bdfsid image, never a device");
    FILE *file = fopen(argv[1], "rb");
    Require(file != NULL, "failed to open image");
    Require(fread(image, 1, IMAGE_BYTES, file) == IMAGE_BYTES && fgetc(file) == EOF,
        "wrong fixture size");
    Require(fclose(file) == 0, "failed to close fixture");
    memset(image + IMAGE_BYTES, 0xa5, BUFFER_BYTES - IMAGE_BYTES);

    static const UINT8 abc_digest[SHA256_BYTES] = {
        0xba, 0x78, 0x16, 0xbf, 0x8f, 0x01, 0xcf, 0xea,
        0x41, 0x41, 0x40, 0xde, 0x5d, 0xae, 0x22, 0x23,
        0xb0, 0x03, 0x61, 0xa3, 0x96, 0x17, 0x7a, 0x9c,
        0xb4, 0x10, 0xff, 0x61, 0xf2, 0x00, 0x15, 0xad,
    };
    UINT8 digest[SHA256_BYTES];
    Sha256((const UINT8 *)"abc", 3, digest);
    Require(memcmp(digest, abc_digest, SHA256_BYTES) == 0, "SHA-256 vector mismatch");
    puts("PASS SHA256 abc vector");

    SetPartition(0, boot_a);
    SetPartition(1, boot_b);
    media.MediaId = 71;
    media.MediaPresent = TRUE;
    media.LogicalPartition = TRUE;
    block.Media = &media;
    block.ReadBlocks = Read;
    block.WriteBlocks = Write;
    TestCase(4096, 4096, 488, EFI_SUCCESS, 1, "PASS bdfsid with 4 KiB sectors");
    TestCase(512, 0, 3907, EFI_SUCCESS, 1, "PASS bdfsid with 512-byte sectors");
    TestCase(4096, 4096, 487, EFI_BAD_BUFFER_SIZE, 0, "PASS short partition refused");
    TestCase(4096, 3, 488, EFI_UNSUPPORTED, 0, "PASS invalid IoAlign refused");
    TestCase(3072, 4096, 488, EFI_UNSUPPORTED, 0, "PASS invalid sector size refused");
    media.RemovableMedia = TRUE;
    TestCase(4096, 4096, 488, EFI_UNSUPPORTED, 0, "PASS removable media refused");
    media.RemovableMedia = FALSE;

    read_fails = TRUE;
    TestCase(4096, 4096, 488, EFI_DEVICE_ERROR, 1, "PASS read failure refused");
    read_fails = FALSE;
    image[IMAGE_BYTES - 1] ^= 1;
    TestCase(4096, 4096, 488, EFI_SECURITY_VIOLATION, 1, "PASS corrupted bdfsid refused");
    image[IMAGE_BYTES - 1] ^= 1;

    SetPartition(0, boot_b);
    TestCase(4096, 4096, 488, EFI_COMPROMISED_DATA, 0, "PASS duplicate boot_b refused");
    SetPartition(0, boot_a);
    SetPartition(1, boot_a);
    TestCase(4096, 4096, 488, EFI_NOT_FOUND, 0, "PASS missing boot_b refused");
    SetPartition(1, boot_b);
    partition[1].System = 1;
    TestCase(4096, 4096, 488, EFI_COMPROMISED_DATA, 0, "PASS boot_b marked EFI system refused");
    return EXIT_SUCCESS;
}
