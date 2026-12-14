#include <ntifs.h>
#include "a650_windows_io.h"
#include <initguid.h>
#include <devpkey.h>
#include "a650_smmu_identity.h"

static const GUID gpu_smmu_device_interface =
    {0x9833c712, 0x3292, 0x4ffb, {0xb0, 0xf4, 0x2b, 0xd2, 0x0e, 0x1f, 0x7f, 0x66}};

static NTSTATUS CheckSmmuHardwareId(PDEVICE_OBJECT device, PDEVICE_OBJECT expected_pdo)
{
    static const UNICODE_STRING expected =
        RTL_CONSTANT_STRING(L"ACPI\\VEN_QCOM&DEV_2509&SUBSYS_MTP08250&REV_0002");
    PDEVICE_OBJECT pdo = IoGetDeviceAttachmentBaseRef(device);
    if (!pdo) return STATUS_NO_SUCH_DEVICE;
    BOOLEAN same = !expected_pdo || expected_pdo == pdo;
    WCHAR ids[512];
    ULONG bytes = 0;
    DEVPROPTYPE type = 0;
    NTSTATUS status = IoGetDevicePropertyData(pdo, &DEVPKEY_Device_InstanceId, LOCALE_NEUTRAL,
                                              0, sizeof(ids), ids, &bytes, &type);
    if (status == STATUS_SUCCESS) {
        if (type != DEVPROP_TYPE_STRING || !ElishIsGpuSmmuInstance(ids, bytes))
            status = STATUS_NO_SUCH_DEVICE;
        else
            status = IoGetDeviceProperty(pdo, DevicePropertyHardwareID, sizeof(ids), ids, &bytes);
    }
    ObDereferenceObject(pdo);
    if (status != STATUS_SUCCESS)
        return status;
    if (bytes < 2 * sizeof(WCHAR) || bytes > sizeof(ids) || bytes % sizeof(WCHAR))
        return STATUS_DEVICE_CONFIGURATION_ERROR;

    const ULONG limit = bytes / sizeof(WCHAR);
    if (ids[limit - 1] || ids[limit - 2])
        return STATUS_DEVICE_CONFIGURATION_ERROR;
    for (ULONG i = 0; i < limit && ids[i];) {
        UNICODE_STRING hardware_id;
        RtlInitUnicodeString(&hardware_id, &ids[i]);
        if (RtlEqualUnicodeString(&hardware_id, &expected, TRUE))
            return same ? STATUS_SUCCESS : STATUS_DEVICE_CONFIGURATION_ERROR;
        i += hardware_id.Length / sizeof(WCHAR) + 1;
    }
    return STATUS_NO_SUCH_DEVICE;
}

NTSTATUS ElishProbeGpuSmmuInterface(PDEVICE_OBJECT expected_pdo)
{
    PWSTR interfaces = NULL;
    NTSTATUS status = IoGetDeviceInterfaces(&gpu_smmu_device_interface, NULL, 0, &interfaces);
    if (status != STATUS_SUCCESS)
        return status;
    if (!interfaces)
        return STATUS_NO_SUCH_DEVICE;

    ULONG matched = 0;
    NTSTATUS failure = STATUS_NO_SUCH_DEVICE;
    for (PWSTR link = interfaces; *link;) {
        UNICODE_STRING name;
        RtlInitUnicodeString(&name, link);
        link += name.Length / sizeof(WCHAR) + 1;

        PFILE_OBJECT file;
        PDEVICE_OBJECT device;
        status = IoGetDeviceObjectPointer(&name, FILE_READ_ATTRIBUTES, &file, &device);
        if (status == STATUS_SUCCESS) {
            status = CheckSmmuHardwareId(device, expected_pdo);
            ObDereferenceObject(file);
        }
        if (status == STATUS_SUCCESS)
            ++matched;
        else if (status != STATUS_NO_SUCH_DEVICE)
            failure = status;
    }
    ExFreePool(interfaces);
    if (expected_pdo && failure != STATUS_NO_SUCH_DEVICE) return failure;
    if (matched != 1)
        return matched ? STATUS_DEVICE_CONFIGURATION_ERROR : failure;
    return STATUS_SUCCESS;
}
