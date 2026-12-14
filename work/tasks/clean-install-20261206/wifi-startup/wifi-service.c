#define WIN32_LEAN_AND_MEAN
#include <windows.h>

static const WCHAR ServiceName[] = L"ElishWifiStartup";
static SERVICE_STATUS_HANDLE StatusHandle;

static void SetState(DWORD state, DWORD result)
{
    SERVICE_STATUS status;
    status.dwServiceType = SERVICE_WIN32_OWN_PROCESS;
    status.dwCurrentState = state;
    status.dwControlsAccepted = 0;
    status.dwWin32ExitCode = result == 0 ? NO_ERROR : ERROR_SERVICE_SPECIFIC_ERROR;
    status.dwServiceSpecificExitCode = result;
    status.dwCheckPoint = state == SERVICE_START_PENDING ? 1 : 0;
    status.dwWaitHint = state == SERVICE_START_PENDING ? 2000 : 0;
    SetServiceStatus(StatusHandle, &status);
}

static DWORD WINAPI HandleControl(DWORD control, DWORD event, void *data, void *context)
{
    (void)control;
    (void)event;
    (void)data;
    (void)context;
    return ERROR_CALL_NOT_IMPLEMENTED;
}

static DWORD RunWifiRetry(void)
{
    WCHAR root[MAX_PATH];
    WCHAR executable[384];
    WCHAR command[768];
    DWORD length = GetWindowsDirectoryW(root, MAX_PATH);
    if (length == 0 || length >= MAX_PATH)
        return ERROR_PATH_NOT_FOUND;

    lstrcpyW(executable, root);
    lstrcatW(executable, L"\\System32\\WindowsPowerShell\\v1.0\\powershell.exe");
    lstrcpyW(command, L"\"");
    lstrcatW(command, executable);
    lstrcatW(command, L"\" -NoProfile -NonInteractive -ExecutionPolicy Bypass -File \"");
    lstrcatW(command, root);
    lstrcatW(command, L"\\elish-wifi-startup\\retry.ps1\"");

    STARTUPINFOW startup;
    PROCESS_INFORMATION process;
    ZeroMemory(&startup, sizeof(startup));
    startup.cb = sizeof(startup);
    if (!CreateProcessW(executable, command, NULL, NULL, FALSE, CREATE_NO_WINDOW,
                        NULL, root, &startup, &process))
        return GetLastError();

    CloseHandle(process.hThread);
    DWORD result = ERROR_GEN_FAILURE;
    if (WaitForSingleObject(process.hProcess, INFINITE) == WAIT_OBJECT_0)
        GetExitCodeProcess(process.hProcess, &result);
    CloseHandle(process.hProcess);
    return result;
}

static void WINAPI ServiceMain(DWORD argc, WCHAR **argv)
{
    (void)argc;
    (void)argv;
    StatusHandle = RegisterServiceCtrlHandlerExW(ServiceName, HandleControl, NULL);
    if (StatusHandle == NULL)
        return;
    SetState(SERVICE_START_PENDING, 0);
    SetState(SERVICE_RUNNING, 0);
    SetState(SERVICE_STOPPED, RunWifiRetry());
}

void WINAPI entry(void)
{
    SERVICE_TABLE_ENTRYW services[2];
    services[0].lpServiceName = (WCHAR *)ServiceName;
    services[0].lpServiceProc = ServiceMain;
    services[1].lpServiceName = NULL;
    services[1].lpServiceProc = NULL;
    if (!StartServiceCtrlDispatcherW(services))
        ExitProcess(GetLastError());
    ExitProcess(0);
}
