#include <stdio.h>
#include <stdlib.h>
#include <wchar.h>
#include "../src/a650_driver_firmware.h"
#include "../src/a650_windows_io.h"

#define CHECK(expr) do { if (!(expr)) { \
    fprintf(stderr, "FAIL at line %d: %s\n", __LINE__, #expr); exit(1); \
} } while (0)

enum { DIRECTORY, GMU, SQE };
enum Fault { OK, OPEN, QUERY, WRONG_SIZE, ALLOCATE, READ, SHORT_READ, CORRUPT };
static struct File {
    const char *path;
    ULONG size;
    void *pool;
    int open;
} files[3];
static enum Fault fault;
static struct File *failed_file, *current_file;
static KIRQL irql;
static BOOLEAN apcs_disabled;

static NTSTATUS get_directory(HANDLE *out)
{
    if (failed_file == &files[DIRECTORY])
        return STATUS_ACCESS_DENIED;
    CHECK(!files[DIRECTORY].open);
    files[DIRECTORY].open = 1;
    *out = &files[DIRECTORY];
    return STATUS_SUCCESS;
}

static NTSTATUS open_file(HANDLE *out, OBJECT_ATTRIBUTES *attributes)
{
    CHECK(attributes->RootDirectory == &files[DIRECTORY] && files[DIRECTORY].open);
    const WCHAR *name = attributes->ObjectName->Buffer;
    CHECK(!wcscmp(name, L"a650_gmu.bin") || !wcscmp(name, L"a650_sqe.fw"));
    current_file = &files[wcscmp(name, L"a650_gmu.bin") ? SQE : GMU];
    if (current_file == failed_file && fault == OPEN)
        return STATUS_ACCESS_DENIED;
    CHECK(!current_file->open);
    current_file->open = 1;
    *out = current_file;
    return STATUS_SUCCESS;
}

static NTSTATUS query_file(struct File *file, FILE_STANDARD_INFORMATION *info)
{
    CHECK(file->open);
    if (file == failed_file && fault == QUERY)
        return STATUS_ACCESS_DENIED;
    info->EndOfFile.QuadPart = file->size - (file == failed_file && fault == WRONG_SIZE);
    return STATUS_SUCCESS;
}

static void *allocate_pool(SIZE_T bytes)
{
    CHECK(current_file->open && bytes == current_file->size && !current_file->pool);
    if (current_file == failed_file && fault == ALLOCATE)
        return NULL;
    current_file->pool = malloc(bytes);
    CHECK(current_file->pool);
    return current_file->pool;
}

static NTSTATUS read_file(struct File *file, IO_STATUS_BLOCK *io, uint8_t *buffer, ULONG bytes)
{
    CHECK(file->open && file->pool == buffer && file->size == bytes);
    if (file == failed_file && fault == READ)
        return STATUS_ACCESS_DENIED;
    FILE *input = NULL;
    CHECK(fopen_s(&input, file->path, "rb") == 0);
    CHECK(fread(buffer, 1, bytes, input) == bytes && fgetc(input) == EOF && !ferror(input));
    CHECK(fclose(input) == 0);
    io->Information = bytes - (file == failed_file && fault == SHORT_READ);
    if (file == failed_file && fault == CORRUPT)
        memset(buffer, 0xff, bytes);
    return STATUS_SUCCESS;
}

static void free_pool(void *ptr)
{
    struct File *file = files[GMU].pool == ptr ? &files[GMU] : &files[SQE];
    CHECK(ptr && file->pool == ptr);
    free(ptr);
    file->pool = NULL;
}

static void close_handle(struct File *file)
{
    CHECK(file && file->open);
    file->open = 0;
}

#define IoGetDriverDirectory(driver, kind, flags, out) get_directory(out)
#define KeGetCurrentIrql() irql
#define KeAreAllApcsDisabled() apcs_disabled
#define ZwOpenFile(out, access, attributes, io, share, opts) open_file(out, attributes)
#define ZwQueryInformationFile(file, io, info, len, kind) query_file(file, info)
#define ZwReadFile(file, event, apc, ctx, io, dest, bytes, off, key) ((void)(off), read_file(file, io, dest, bytes))
#define ExAllocatePool2(flags, bytes, tag) allocate_pool(bytes)
#define ExFreePoolWithTag(ptr, tag) free_pool(ptr)
#define ZwClose(file) close_handle(file)
#include "../src/a650_driver_firmware.c"

static void expect_clean(const ElishA650DriverFirmware *owner)
{
    CHECK(!owner->gmu_image && !owner->gmu_image_bytes && !owner->sqe_image && !owner->sqe_image_bytes);
    CHECK(!files[GMU].pool && !files[SQE].pool);
    CHECK(!files[DIRECTORY].open && !files[GMU].open && !files[SQE].open);
}

int main(int argc, char **argv)
{
    CHECK(argc == 3);
    files[GMU].path = argv[1];
    files[GMU].size = ELISH_GMU_IMAGE_BYTES;
    files[SQE].path = argv[2];
    files[SQE].size = ELISH_SQE_IMAGE_BYTES;
    DRIVER_OBJECT driver = {0};
    ElishA650DriverFirmware owner = {0};
    CHECK(ElishAcquireDriverFirmware(NULL, &owner) == STATUS_INVALID_DEVICE_STATE);
    CHECK(ElishAcquireDriverFirmware(&driver, NULL) == STATUS_INVALID_DEVICE_STATE);
    irql = DISPATCH_LEVEL;
    CHECK(ElishAcquireDriverFirmware(&driver, &owner) == STATUS_INVALID_DEVICE_STATE);
    irql = PASSIVE_LEVEL;
    apcs_disabled = TRUE;
    CHECK(ElishAcquireDriverFirmware(&driver, &owner) == STATUS_INVALID_DEVICE_STATE);
    apcs_disabled = FALSE;
    failed_file = &files[DIRECTORY];
    CHECK(ElishAcquireDriverFirmware(&driver, &owner) == STATUS_ACCESS_DENIED);
    expect_clean(&owner);
    for (unsigned file = GMU; file <= SQE; ++file) {
        failed_file = &files[file];
        for (fault = OPEN; fault <= CORRUPT; ++fault) {
            NTSTATUS expected = fault == OPEN || fault == QUERY || fault == READ ? STATUS_ACCESS_DENIED :
                                fault == ALLOCATE ? STATUS_INSUFFICIENT_RESOURCES : STATUS_INVALID_IMAGE_FORMAT;
            CHECK(ElishAcquireDriverFirmware(&driver, &owner) == expected);
            expect_clean(&owner);
        }
    }
    failed_file = NULL;
    CHECK(ElishAcquireDriverFirmware(&driver, &owner) == STATUS_SUCCESS);
    CHECK(ElishAcquireDriverFirmware(&driver, &owner) == STATUS_INVALID_DEVICE_STATE);
    CHECK(owner.gmu_image == files[GMU].pool && owner.gmu_image_bytes == ELISH_GMU_IMAGE_BYTES);
    CHECK(owner.sqe_image == files[SQE].pool && owner.sqe_image_bytes == ELISH_SQE_IMAGE_BYTES);
    CHECK(!files[DIRECTORY].open && !files[GMU].open && !files[SQE].open);
    ElishReleaseDriverFirmware(&owner);
    ElishReleaseDriverFirmware(&owner);
    expect_clean(&owner);
    CHECK(ElishCheckDriverFirmware(&driver) == STATUS_SUCCESS);
    expect_clean(&owner);
    puts("PASS: GMU/SQE retained, duplicate acquire, idempotent release, legacy probe");
    puts("PASS: 14 injected image failures, directory failure, IRQL/APC and null guards");
    return 0;
}
