// File-mode ETW consumer. Only the first actual DxgKrnl EVENT_RECORD is reported.
#include <windows.h>
#include <evntrace.h>
#include <evntcons.h>
#include <shellapi.h>
#include <stdio.h>

#ifdef R15_TEST_PROVIDER
// Test-only decoder of the unprivileged local fixture. The deployed ARM64 build
// always checks the Microsoft DxgKrnl provider below.
#include "test-provider.h"
#define target_provider fixture_provider
#else
static const GUID target_provider = {0x802ec45a, 0x1e99, 0x4b83,
                                     {0x99, 0x20, 0x87, 0xc9, 0x82, 0x77, 0xba, 0x9d}};
#endif
static const GUID trace_header = {0x68fdd900, 0x4a3e, 0x11d1,
                                  {0x84,0xf4,0x00,0x00,0xf8,0x04,0x64,0xe3}};
static const WCHAR *expected_logger;
static BOOL verified_logger;
static ULONGLONG trace_start;

static void WINAPI on_event(PEVENT_RECORD event)
{
    const EVENT_HEADER *header = &event->EventHeader;
    if (IsEqualGUID(&header->ProviderId, &trace_header) &&
        header->EventDescriptor.Opcode == EVENT_TRACE_TYPE_INFO) {
        const TRACE_LOGFILE_HEADER *log = event->UserData;
        if (event->UserDataLength < FIELD_OFFSET(TRACE_LOGFILE_HEADER, LoggerName))
            ExitProcess(ERROR_INVALID_DATA);
        size_t offset = log->PointerSize == 8 ? sizeof(TRACE_LOGFILE_HEADER64)
                                              : sizeof(TRACE_LOGFILE_HEADER32);
        int name_size = lstrlenW(expected_logger);
        if ((log->PointerSize != 4 && log->PointerSize != 8) ||
            offset + ((size_t)name_size + 1) * sizeof(WCHAR) > event->UserDataLength)
            ExitProcess(ERROR_INVALID_DATA);
        const WCHAR *logger = (const WCHAR *)((const BYTE *)log + offset);
        if (logger[name_size] ||
            CompareStringOrdinal(logger, name_size, expected_logger, name_size, TRUE) != CSTR_EQUAL)
            ExitProcess(ERROR_INVALID_DATA);
        trace_start = log->PointerSize == 8 ? ((const TRACE_LOGFILE_HEADER64 *)log)->StartTime.QuadPart
                                            : ((const TRACE_LOGFILE_HEADER32 *)log)->StartTime.QuadPart;
        verified_logger = TRUE;
    }
    if (!verified_logger || !IsEqualGUID(&header->ProviderId, &target_provider) || !header->EventDescriptor.Id)
        return;

    char record[200];
    int size = sprintf_s(record, sizeof(record), "%u %u %u %lu %lu %llu %llu\n",
                         header->EventDescriptor.Id, header->EventDescriptor.Version,
                         header->EventDescriptor.Opcode, header->ProcessId, header->ThreadId,
                         (unsigned long long)header->TimeStamp.QuadPart, trace_start);
    DWORD written = 0;
    if (size <= 0 || !WriteFile(GetStdHandle(STD_OUTPUT_HANDLE), record, size, &written, NULL)
        || written != (DWORD)size)
        ExitProcess(ERROR_WRITE_FAULT);
    // No need to scan later buffers. The process owns only this offline handle.
    ExitProcess(ERROR_SUCCESS);
}

void entry(void)
{
    int count;
    WCHAR **args = CommandLineToArgvW(GetCommandLineW(), &count);
    if (!args || count != 3)
        ExitProcess(ERROR_INVALID_PARAMETER);
    expected_logger = args[2];
    EVENT_TRACE_LOGFILEW file = {0};
    file.LogFileName = args[1];
    file.ProcessTraceMode = PROCESS_TRACE_MODE_EVENT_RECORD;
    file.EventRecordCallback = on_event;
    TRACEHANDLE consumer = OpenTraceW(&file);
    if (consumer == INVALID_PROCESSTRACE_HANDLE)
        ExitProcess(GetLastError());
    ULONG status = ProcessTrace(&consumer, 1, NULL, NULL);
    CloseTrace(consumer);
    ExitProcess(status ? status : ERROR_NOT_FOUND);
}
