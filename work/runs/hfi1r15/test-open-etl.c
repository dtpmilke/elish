// Local unprivileged fixture. Write one event and keep the file logger active
// until the parent has copied and decoded a snapshot, or until the deadline.
#include <windows.h>
#include <evntrace.h>
#include <evntprov.h>
#include <shellapi.h>
#include "test-provider.h"

static struct { EVENT_TRACE_PROPERTIES p; WCHAR name[128]; WCHAR file[MAX_PATH]; } config;
static const GUID session_guid = {0xc5dccabe,0x2d2d,0x4777,
                                  {0xb8,0xd6,0x2f,0x53,0x9b,0xee,0xe5,0x54}};

void entry(void)
{
    int argc;
    WCHAR **argv = CommandLineToArgvW(GetCommandLineW(), &argc);
    if (!argv || argc != 4 || lstrlenW(argv[1]) >= MAX_PATH || lstrlenW(argv[2]) >= 128)
        ExitProcess(ERROR_INVALID_PARAMETER);
    lstrcpyW(config.name, argv[2]);
    lstrcpyW(config.file, argv[1]);
    config.p.Wnode.BufferSize = sizeof(config);
    config.p.Wnode.Guid = session_guid;
    config.p.Wnode.Flags = WNODE_FLAG_TRACED_GUID;
    config.p.Wnode.ClientContext = 1;
    config.p.BufferSize = 64;
    config.p.LogFileMode = EVENT_TRACE_PRIVATE_LOGGER_MODE | EVENT_TRACE_PRIVATE_IN_PROC |
                           EVENT_TRACE_FILE_MODE_SEQUENTIAL;
    config.p.LoggerNameOffset = sizeof(config.p);
    config.p.LogFileNameOffset = sizeof(config.p) + sizeof(config.name);
    REGHANDLE control, provider;
    TRACEHANDLE logger;
    ULONG err = EventRegister(&session_guid, NULL, NULL, &control);
    if (err) ExitProcess(err);
    err = EventRegister(&fixture_provider, NULL, NULL, &provider);
    if (err) ExitProcess(err);
    err = StartTraceW(&logger, config.name, &config.p);
    if (err) ExitProcess(err);
    err = EnableTraceEx2(logger, &fixture_provider, EVENT_CONTROL_CODE_ENABLE_PROVIDER, 4, 1, 0, 2000, NULL);
    if (!err) {
        EVENT_DESCRIPTOR event = {123,0,0,4,0,0,1};
        err = EventWrite(provider, &event, 0, NULL);
    }
    if (!err) err = ControlTraceW(logger, config.name, &config.p, EVENT_TRACE_CONTROL_FLUSH);
    if (!err) {
        DWORD written;
        WriteFile(GetStdHandle(STD_OUTPUT_HANDLE), "READY\n", 6, &written, NULL);
        for (int i=0; i<300 && GetFileAttributesW(argv[3]) == INVALID_FILE_ATTRIBUTES; ++i) Sleep(100);
    }
    ULONG stopped = ControlTraceW(logger, config.name, &config.p, EVENT_TRACE_CONTROL_STOP);
    EventUnregister(provider);
    EventUnregister(control);
    ExitProcess(err ? err : stopped);
}
