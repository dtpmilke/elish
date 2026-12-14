// Same probe entry point, with a process-private logger around the native self-test.
#include <windows.h>
#include <evntrace.h>
#include <evntcons.h>
static void finish_test(UINT code);
#define ExitProcess finish_test
#define entry probe_entry
#include "frame-series.c"
#undef entry
#undef ExitProcess

typedef struct {
    EVENT_TRACE_PROPERTIES props;
    WCHAR name[80];
    WCHAR file[MAX_PATH];
} test_config;
static test_config config;
static TRACEHANDLE logger;
static REGHANDLE logger_registration;
static const WCHAR session_name[] = L"ElishR13ProbeSelfTest";
static const GUID session_guid = {0x023b0a42, 0xbb61, 0x422d,
                                  {0xa5,0xea,0xdd,0x70,0x3b,0xa8,0x75,0xb0}};

static WCHAR decoded_path[MAX_PATH];
static UINT events;

static void WINAPI receive_event(PEVENT_RECORD event)
{
    const BYTE *a = (const BYTE *)&event->EventHeader.ProviderId;
    const BYTE *b = (const BYTE *)&gap_provider;
    for (unsigned int i = 0; i < sizeof(GUID); ++i) if (a[i] != b[i]) return;
    if (event->EventHeader.EventDescriptor.Id != 0 ||
        event->EventHeader.EventDescriptor.Level != 4 ||
        event->EventHeader.EventDescriptor.Keyword != 1 ||
        !(event->EventHeader.Flags & EVENT_HEADER_FLAG_STRING_ONLY) || event->UserDataLength < 2) {
        ExitProcess(ERROR_INVALID_DATA);
    }
    HANDLE h = CreateFileW(decoded_path, GENERIC_WRITE, FILE_SHARE_READ, NULL, CREATE_NEW,
                           FILE_ATTRIBUTE_NORMAL, NULL);
    if (h == INVALID_HANDLE_VALUE) ExitProcess(ERROR_FILE_EXISTS);
    DWORD written;
    if (!WriteFile(h, event->UserData, event->UserDataLength, &written, NULL) ||
        written != event->UserDataLength) ExitProcess(ERROR_WRITE_FAULT);
    CloseHandle(h);
    ++events;
}

static void finish_test(UINT code)
{
    ULONG err = ControlTraceW(logger, session_name, &config.props, EVENT_TRACE_CONTROL_STOP);
    EventUnregister(logger_registration);
    if (err) ExitProcess(err);
    EVENT_TRACE_LOGFILEW file = {0};
    file.LogFileName = config.file;
    file.ProcessTraceMode = PROCESS_TRACE_MODE_EVENT_RECORD;
    file.EventRecordCallback = receive_event;
    TRACEHANDLE consumer = OpenTraceW(&file);
    if (consumer == INVALID_PROCESSTRACE_HANDLE) ExitProcess(GetLastError());
    err = ProcessTrace(&consumer, 1, NULL, NULL);
    CloseTrace(consumer);
    if (err) ExitProcess(err);
    if (events != 1) ExitProcess(ERROR_NOT_FOUND);
    ExitProcess(code);
}

void entry(void)
{
    int argc;
    WCHAR **argv = CommandLineToArgvW(GetCommandLineW(), &argc);
    if (!argv || argc != 3) ExitProcess(ERROR_INVALID_PARAMETER);
    WCHAR dir[MAX_PATH];
    const WCHAR *location = argv[1];
    if (CompareStringOrdinal(argv[1], -1, L"--resume-etw", -1, FALSE) == CSTR_EQUAL) {
        DWORD n = GetCurrentDirectoryW(MAX_PATH, dir);
        if (!n || n >= MAX_PATH) ExitProcess(ERROR_INVALID_PARAMETER);
        location = dir;
    }
    if (!join_path(config.file, location, L"gap.etl") ||
        !join_path(decoded_path, location, L"decoded-utf16.bin")) ExitProcess(ERROR_INVALID_PARAMETER);
    LocalFree(argv);
    config.props.Wnode.BufferSize = sizeof(config);
    config.props.Wnode.Guid = session_guid;
    config.props.Wnode.Flags = WNODE_FLAG_TRACED_GUID;
    config.props.Wnode.ClientContext = 1;
    config.props.BufferSize = 32;
    config.props.LogFileMode = EVENT_TRACE_PRIVATE_LOGGER_MODE | EVENT_TRACE_PRIVATE_IN_PROC |
                               EVENT_TRACE_FILE_MODE_SEQUENTIAL;
    config.props.LogFileNameOffset = FIELD_OFFSET(test_config, file);
    config.props.LoggerNameOffset = FIELD_OFFSET(test_config, name);
    ULONG err = EventRegister(&session_guid, NULL, NULL, &logger_registration);
    if (err) ExitProcess(err);
    err = StartTraceW(&logger, session_name, &config.props);
    if (err) ExitProcess(err);
    err = EnableTraceEx2(logger, &gap_provider, EVENT_CONTROL_CODE_ENABLE_PROVIDER, 4, 1, 0, 2000, NULL);
    if (err) finish_test(err);
    probe_entry();
}




