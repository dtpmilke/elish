// Offline ETW reader. TDH decodes the manifest; ETW preserves the header's raw timestamp.
#include <windows.h>
#include <evntrace.h>
#include <evntcons.h>
#include <tdh.h>
#include <shellapi.h>
#include <stdio.h>

static const GUID dxgkrnl = {0x802ec45a, 0x1e99, 0x4b83, {0x99,0x20,0x87,0xc9,0x82,0x77,0xba,0x9d}};

static void output(const char *text, int length)
{
    DWORD written = 0;
    if (length < 0 || !WriteFile(GetStdHandle(STD_OUTPUT_HANDLE), text, (DWORD)length, &written, NULL)
        || written != (DWORD)length)
        ExitProcess(ERROR_WRITE_FAULT);
}

static unsigned long long field(PEVENT_RECORD event, const WCHAR *name)
{
    PROPERTY_DATA_DESCRIPTOR descriptor = {0};
    descriptor.PropertyName = (ULONGLONG)(ULONG_PTR)name;
    descriptor.ArrayIndex = ULONG_MAX;
    DWORD size = 0;
    DWORD error = TdhGetPropertySize(event, 0, NULL, 1, &descriptor, &size);
    if (error != ERROR_SUCCESS)
        ExitProcess(error);
    unsigned long long value = 0;
    if (!size || size > sizeof(value))
        ExitProcess(ERROR_INVALID_DATA);
    error = TdhGetProperty(event, 0, NULL, 1, &descriptor, size, (PBYTE)&value);
    if (error != ERROR_SUCCESS)
        ExitProcess(error);
    return value;
}

static void WINAPI record(PEVENT_RECORD event)
{
    const EVENT_HEADER *header = &event->EventHeader;
    if (!IsEqualGUID(&header->ProviderId, &dxgkrnl))
        return;
    char row[240];
    const unsigned long long ticks = (ULONGLONG)header->TimeStamp.QuadPart;
    unsigned cpu = (header->Flags & EVENT_HEADER_FLAG_PROCESSOR_INDEX) ?
                   event->BufferContext.ProcessorIndex : event->BufferContext.ProcessorNumber;
    int length;
    switch (header->EventDescriptor.Id) {
    case 540:
        length = sprintf_s(row, sizeof(row), "540 %llu %llu %llu %llu %llu %llu %lu %u\n", ticks,
                           field(event,L"pDxgAdapter"),field(event,L"NodeOrdinal"),
                           field(event,L"EngineOrdinal"),field(event,L"LastHwCompletedFenceId"),
                           field(event,L"LastHwSubmittedFenceId"),header->ThreadId,cpu);
        break;
    case 177:
        length = sprintf_s(row, sizeof(row), "177 %llu %llu %llu %llu %llu %llu %lu %u\n", ticks,
                           field(event,L"hContext"),field(event,L"ulQueueSubmitSequence"),
                           field(event,L"PacketType"),field(event,L"uliCompletionId"),field(event,L"InterruptType"),
                           header->ThreadId,cpu);
        break;
    default:
        return;
    }
    output(row,length);
}

void entry(void)
{
    int argc = 0;
    WCHAR **argv = CommandLineToArgvW(GetCommandLineW(), &argc);
    if (!argv || argc != 2)
        ExitProcess(ERROR_INVALID_PARAMETER);
    EVENT_TRACE_LOGFILEW file = {0};
    file.LogFileName = argv[1];
    file.ProcessTraceMode = PROCESS_TRACE_MODE_EVENT_RECORD | PROCESS_TRACE_MODE_RAW_TIMESTAMP;
    file.EventRecordCallback = record;
    TRACEHANDLE trace = OpenTraceW(&file);
    if (trace == INVALID_PROCESSTRACE_HANDLE)
        ExitProcess(GetLastError());
    char row[96];
    int length = sprintf_s(row, sizeof(row), "0 %lu %llu\n", file.LogfileHeader.ReservedFlags,
                           (unsigned long long)file.LogfileHeader.PerfFreq.QuadPart);
    output(row,length);
    DWORD status = ProcessTrace(&trace, 1, NULL, NULL);
    CloseTrace(trace);
    ExitProcess(status);
}
