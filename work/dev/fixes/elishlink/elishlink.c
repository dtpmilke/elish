/*
  elishlink.exe — служба-мост USB device (GenericUSBFn) <-> команды/файлы для Xiaomi Pad 5 Pro под Windows.

  Интерфейс USBFN\GENERICUSBFN (Control\USBFN\Interfaces\GENERICUSBFN) даёт пару bulk-каналов.
  Служба открывает устройство по InterfaceGUID, активирует шину и обслуживает кадры:

    заголовок 16 байт LE: u32 magic 'ELNK', u16 type, u16 flags, u32 id, u32 len; затем len байт.
    Хост дополняет передачу одним нулевым байтом, если (16+len) % 512 == 0, чтобы она
    закончилась коротким пакетом. Устройство отвечает через TRANSFER_IN_APPEND_ZERO_PKT.

    host->dev                         dev->host
    1 PING  payload                   0x81 PONG payload
    2 EXEC  u32 timeout_ms, utf8 cmd  0x82 OUT (вывод, кусками) ... 0x83 EXIT i32 code
    3 PUT   u64 off, u32 plen, path, data   0x84 STATUS u32 win32err
    4 GET   u64 off, u32 max, path    0x85 DATA u64 size, data  | 0x84 STATUS
    5 INFO                            0x86 INFO utf8 text
    6 TIME  u64 FILETIME (UTC)        0x84 STATUS u32 win32err

  Режимы: как служба (SCM) или "elishlink.exe -console". Лог: %SystemRoot%\elishlink.log.
*/
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <winioctl.h>
#include <cfgmgr32.h>
#include <usbspec.h>
#include <usbfnbase.h>
#include <GenericUsbFnIoctl.h>
#include <stdarg.h>

int __cdecl _vsnprintf(char *Buf, size_t Count, const char *Fmt, va_list Args);
int __cdecl _snprintf(char *Buf, size_t Count, const char *Fmt, ...);
LONG WINAPI RtlGetVersion(OSVERSIONINFOW *V);

#define MAGIC        0x4B4E4C45u
#define HDR          16
#define MAXPAY       (1024 * 1024)
#define RXBUF        (HDR + MAXPAY + 4096)
#define TXBUF        (HDR + MAXPAY)

/* {A3E1B6C2-5D4F-4E8A-9C21-E115B0A7F001} — совпадает с InterfaceGUID в реестре */
static const GUID kIfGuid = { 0xA3E1B6C2, 0x5D4F, 0x4E8A, { 0x9C, 0x21, 0xE1, 0x15, 0xB0, 0xA7, 0xF0, 0x01 } };

static SERVICE_STATUS_HANDLE gSsh;
static SERVICE_STATUS        gSs;
static volatile LONG         gStop;
static HANDLE                gDone;                /* Worker завершился (для корректного STOP) */
static UCHAR                *gRx, *gTx, *gWork;   /* gWork: 1 МБ для вывода EXEC и данных GET */
static ULONG                 gLogLines;

/* ---------------- лог ---------------- */

static VOID
Log(const char *Fmt, ...)
{
    char       Line[512];
    SYSTEMTIME T;
    va_list    A;
    int        Pre, N;
    HANDLE     F;
    DWORD      W;
    WCHAR      Path[MAX_PATH];

    if (gLogLines++ > 50000) {
        return;
    }
    GetLocalTime(&T);
    Pre = 0;
    {
        static const char D[] = "0123456789";
        Line[Pre++] = D[T.wHour / 10];   Line[Pre++] = D[T.wHour % 10];   Line[Pre++] = ':';
        Line[Pre++] = D[T.wMinute / 10]; Line[Pre++] = D[T.wMinute % 10]; Line[Pre++] = ':';
        Line[Pre++] = D[T.wSecond / 10]; Line[Pre++] = D[T.wSecond % 10]; Line[Pre++] = '.';
        Line[Pre++] = D[T.wMilliseconds / 100]; Line[Pre++] = D[(T.wMilliseconds / 10) % 10];
        Line[Pre++] = D[T.wMilliseconds % 10];  Line[Pre++] = ' ';
    }
    va_start(A, Fmt);
    N = _vsnprintf(Line + Pre, sizeof(Line) - Pre - 3, Fmt, A);
    va_end(A);
    if (N < 0) {
        N = (int)sizeof(Line) - Pre - 3;
    }
    N += Pre;
    Line[N++] = '\r';
    Line[N++] = '\n';

    if (GetSystemWindowsDirectoryW(Path, MAX_PATH - 20) == 0) {
        return;
    }
    lstrcatW(Path, L"\\elishlink.log");
    F = CreateFileW(Path, FILE_APPEND_DATA, FILE_SHARE_READ | FILE_SHARE_WRITE, NULL, OPEN_ALWAYS, FILE_ATTRIBUTE_NORMAL, NULL);
    if (F != INVALID_HANDLE_VALUE) {
        WriteFile(F, Line, (DWORD)N, &W, NULL);
        CloseHandle(F);
    }
}

/* ---------------- утилиты ---------------- */

static ULONG  Get32(const UCHAR *P) { return P[0] | (P[1] << 8) | (P[2] << 16) | ((ULONG)P[3] << 24); }
static ULONG64 Get64(const UCHAR *P) { return Get32(P) | ((ULONG64)Get32(P + 4) << 32); }
static VOID   Put32(UCHAR *P, ULONG V) { P[0] = (UCHAR)V; P[1] = (UCHAR)(V >> 8); P[2] = (UCHAR)(V >> 16); P[3] = (UCHAR)(V >> 24); }
static VOID   Put64(UCHAR *P, ULONG64 V) { Put32(P, (ULONG)V); Put32(P + 4, (ULONG)(V >> 32)); }

/* UTF-8 (len байт) -> новая строка UTF-16 в куче */
static WCHAR *
Utf8ToW(const UCHAR *S, ULONG Len)
{
    int    N = MultiByteToWideChar(CP_UTF8, 0, (LPCCH)S, (int)Len, NULL, 0);
    WCHAR *W = (WCHAR *)HeapAlloc(GetProcessHeap(), HEAP_ZERO_MEMORY, (N + 1) * sizeof(WCHAR));

    if (W != NULL && N > 0) {
        MultiByteToWideChar(CP_UTF8, 0, (LPCCH)S, (int)Len, W, N);
    }
    return W;
}

/* ---------------- USB ---------------- */

typedef struct _LINK {
    HANDLE     Dev;
    USBFNPIPEID PipeIn, PipeOut;
    USHORT     MaxIn;
    BOOL       Up;
    OVERLAPPED OvTx;
} LINK;

static BOOL
Ioctl(HANDLE Dev, DWORD Code, PVOID In, DWORD InLen, PVOID Out, DWORD OutLen, DWORD *Ret, DWORD TimeoutMs)
{
    OVERLAPPED Ov = { 0 };
    DWORD      R = 0;
    BOOL       Ok;

    Ov.hEvent = CreateEventW(NULL, TRUE, FALSE, NULL);
    Ok = DeviceIoControl(Dev, Code, In, InLen, Out, OutLen, &R, &Ov);
    if (!Ok && GetLastError() == ERROR_IO_PENDING) {
        if (WaitForSingleObject(Ov.hEvent, TimeoutMs) != WAIT_OBJECT_0) {
            CancelIoEx(Dev, &Ov);
        }
        Ok = GetOverlappedResult(Dev, &Ov, &R, TRUE);
    }
    CloseHandle(Ov.hEvent);
    if (Ret) {
        *Ret = R;
    }
    return Ok;
}

/* отправка кадра хосту */
static BOOL
Send(LINK *L, USHORT Type, ULONG Id, const VOID *P1, ULONG N1, const VOID *P2, ULONG N2)
{
    DWORD R;

    if (!L->Up || N1 + N2 > MAXPAY) {
        return FALSE;
    }
    Put32(gTx, MAGIC);
    gTx[4] = (UCHAR)Type; gTx[5] = (UCHAR)(Type >> 8); gTx[6] = gTx[7] = 0;
    Put32(gTx + 8, Id);
    Put32(gTx + 12, N1 + N2);
    if (N1) CopyMemory(gTx + HDR, P1, N1);
    if (N2) CopyMemory(gTx + HDR + N1, P2, N2);
    if (!Ioctl(L->Dev, IOCTL_GENERICUSBFN_TRANSFER_IN_APPEND_ZERO_PKT, &L->PipeIn, sizeof(L->PipeIn),
               gTx, HDR + N1 + N2, &R, 30000)) {
        Log("tx failed: type %x len %u err %u", Type, N1 + N2, GetLastError());
        L->Up = FALSE;
        return FALSE;
    }
    return TRUE;
}

static VOID
SendStatus(LINK *L, ULONG Id, ULONG Err)
{
    UCHAR B[4];
    Put32(B, Err);
    Send(L, 0x84, Id, B, 4, NULL, 0);
}

/* ---------------- команды ---------------- */

static VOID
DoExec(LINK *L, ULONG Id, const UCHAR *P, ULONG Len)
{
    ULONG               Timeout;
    WCHAR              *Cmd, *Line;
    SIZE_T              N;
    HANDLE              Rd = NULL, Wr = NULL, Nul, Job;
    SECURITY_ATTRIBUTES Sa = { sizeof(Sa), NULL, TRUE };
    STARTUPINFOW        Si = { 0 };
    PROCESS_INFORMATION Pi = { 0 };
    JOBOBJECT_EXTENDED_LIMIT_INFORMATION Jl = { 0 };
    ULONGLONG           Start;
    DWORD               Avail, Got, Code = (DWORD)-1;
    UCHAR               B[4];
    BOOL                Exited = FALSE;
    UCHAR              *Buf;

    if (Len < 4) {
        SendStatus(L, Id, ERROR_INVALID_PARAMETER);
        return;
    }
    Timeout = Get32(P);
    Cmd = Utf8ToW(P + 4, Len - 4);
    N = lstrlenW(Cmd) + 32;
    Line = (WCHAR *)HeapAlloc(GetProcessHeap(), HEAP_ZERO_MEMORY, N * sizeof(WCHAR));
    lstrcpyW(Line, L"cmd.exe /d /s /c \"");
    lstrcatW(Line, Cmd);
    lstrcatW(Line, L"\"");
    Log("exec #%u (%u ms): %S", Id, Timeout, Cmd);

    CreatePipe(&Rd, &Wr, &Sa, 1 << 16);
    SetHandleInformation(Rd, HANDLE_FLAG_INHERIT, 0);
    Nul = CreateFileW(L"NUL", GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE, &Sa, OPEN_EXISTING, 0, NULL);
    Si.cb = sizeof(Si);
    Si.dwFlags = STARTF_USESTDHANDLES;
    Si.hStdInput = Nul;
    Si.hStdOutput = Wr;
    Si.hStdError = Wr;

    Job = CreateJobObjectW(NULL, NULL);
    Jl.BasicLimitInformation.LimitFlags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE;
    SetInformationJobObject(Job, JobObjectExtendedLimitInformation, &Jl, sizeof(Jl));

    if (!CreateProcessW(NULL, Line, NULL, NULL, TRUE, CREATE_NO_WINDOW | CREATE_SUSPENDED, NULL, NULL, &Si, &Pi)) {
        DWORD E = GetLastError();
        Log("exec #%u: CreateProcess err %u", Id, E);
        Put32(B, (ULONG)-1);
        Send(L, 0x82, Id, "CreateProcess failed\r\n", 22, NULL, 0);
        Send(L, 0x83, Id, B, 4, NULL, 0);
        goto out;
    }
    AssignProcessToJobObject(Job, Pi.hProcess);
    ResumeThread(Pi.hThread);
    CloseHandle(Wr);
    Wr = NULL;

    Buf = gWork;
    Start = GetTickCount64();
    for (;;) {
        Avail = 0;
        if (!PeekNamedPipe(Rd, NULL, 0, NULL, &Avail, NULL)) {
            break;                    /* все писатели закрыли канал */
        }
        if (Avail) {
            if (!ReadFile(Rd, Buf, Avail > (1 << 16) ? (1 << 16) : Avail, &Got, NULL) || Got == 0) {
                break;
            }
            if (!Send(L, 0x82, Id, Buf, Got, NULL, 0)) {
                break;
            }
            continue;
        }
        if (!Exited && WaitForSingleObject(Pi.hProcess, 0) == WAIT_OBJECT_0) {
            Exited = TRUE;
            Start = GetTickCount64();  /* ещё 2 с на дочитывание за внуками */
            Timeout = 2000;
        }
        if (Timeout && GetTickCount64() - Start > Timeout) {
            if (!Exited) {
                Log("exec #%u: timeout, kill", Id);
                TerminateJobObject(Job, 0x102);
                Send(L, 0x82, Id, "\r\n[elishlink: timeout, killed]\r\n", 32, NULL, 0);
            }
            break;
        }
        Sleep(10);
    }
    WaitForSingleObject(Pi.hProcess, 5000);
    GetExitCodeProcess(Pi.hProcess, &Code);
    Put32(B, Code);
    Send(L, 0x83, Id, B, 4, NULL, 0);
    Log("exec #%u: exit %d", Id, (int)Code);
    CloseHandle(Pi.hProcess);
    CloseHandle(Pi.hThread);
out:
    if (Rd) CloseHandle(Rd);
    if (Wr) CloseHandle(Wr);
    if (Nul != INVALID_HANDLE_VALUE) CloseHandle(Nul);
    if (Job) CloseHandle(Job);
    HeapFree(GetProcessHeap(), 0, Line);
    HeapFree(GetProcessHeap(), 0, Cmd);
}

static VOID
DoPut(LINK *L, ULONG Id, const UCHAR *P, ULONG Len)
{
    ULONG64       Off;
    ULONG         PLen, DLen;
    WCHAR        *Path;
    HANDLE        F;
    LARGE_INTEGER Li;
    DWORD         W, Err = 0;

    if (Len < 12 || (PLen = Get32(P + 8)) > Len - 12) {
        SendStatus(L, Id, ERROR_INVALID_PARAMETER);
        return;
    }
    Off = Get64(P);
    DLen = Len - 12 - PLen;
    Path = Utf8ToW(P + 12, PLen);
    F = CreateFileW(Path, GENERIC_WRITE, FILE_SHARE_READ, NULL, Off ? OPEN_EXISTING : CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, NULL);
    if (F == INVALID_HANDLE_VALUE) {
        Err = GetLastError();
    } else {
        Li.QuadPart = (LONGLONG)Off;
        if (!SetFilePointerEx(F, Li, NULL, FILE_BEGIN) || !WriteFile(F, P + 12 + PLen, DLen, &W, NULL) || W != DLen) {
            Err = GetLastError();
            if (Err == 0) Err = ERROR_WRITE_FAULT;
        }
        CloseHandle(F);
    }
    if (Off == 0 || Err) {
        Log("put #%u %S off %I64u len %u -> %u", Id, Path, Off, DLen, Err);
    }
    HeapFree(GetProcessHeap(), 0, Path);
    SendStatus(L, Id, Err);
}

static VOID
DoGet(LINK *L, ULONG Id, const UCHAR *P, ULONG Len)
{
    ULONG64       Off;
    ULONG         Max;
    WCHAR        *Path;
    HANDLE        F;
    LARGE_INTEGER Li, Size;
    DWORD         Got = 0;
    UCHAR         S[8];
    UCHAR        *Buf = gWork;

    if (Len < 12) {
        SendStatus(L, Id, ERROR_INVALID_PARAMETER);
        return;
    }
    Off = Get64(P);
    Max = Get32(P + 8);
    if (Max > MAXPAY - 8) {
        Max = MAXPAY - 8;
    }
    Path = Utf8ToW(P + 12, Len - 12);
    F = CreateFileW(Path, GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE, NULL, OPEN_EXISTING,
                    FILE_ATTRIBUTE_NORMAL, NULL);
    if (F == INVALID_HANDLE_VALUE) {
        DWORD E = GetLastError();
        Log("get #%u %S -> %u", Id, Path, E);
        SendStatus(L, Id, E);
    } else {
        GetFileSizeEx(F, &Size);
        Li.QuadPart = (LONGLONG)Off;
        SetFilePointerEx(F, Li, NULL, FILE_BEGIN);
        if (!ReadFile(F, Buf, Max, &Got, NULL)) {
            Got = 0;
        }
        CloseHandle(F);
        Put64(S, (ULONG64)Size.QuadPart);
        Send(L, 0x85, Id, S, 8, Buf, Got);
    }
    HeapFree(GetProcessHeap(), 0, Path);
}

static VOID
DoInfo(LINK *L, ULONG Id)
{
    char  T[512];
    WCHAR Host[64];
    char  H8[192];
    DWORD N = 64;
    OSVERSIONINFOW V = { sizeof(V) };
    int   Len;

    GetComputerNameW(Host, &N);
    WideCharToMultiByte(CP_UTF8, 0, Host, -1, H8, sizeof(H8), NULL, NULL);
    RtlGetVersion(&V);
    Len = _snprintf(T, sizeof(T), "elishlink 1.0 host %s build %u pid %u maxin %u", H8, V.dwBuildNumber, GetCurrentProcessId(), L->MaxIn);
    Send(L, 0x86, Id, T, (ULONG)Len, NULL, 0);
}

static VOID
DoTime(LINK *L, ULONG Id, const UCHAR *P, ULONG Len)
{
    ULONG64    Ft;
    SYSTEMTIME St;
    DWORD      Err = ERROR_INVALID_PARAMETER;

    if (Len >= 8) {
        Ft = Get64(P);
        Err = (FileTimeToSystemTime((const FILETIME *)&Ft, &St) && SetSystemTime(&St)) ? 0 : GetLastError();
    }
    Log("settime -> %u", Err);
    SendStatus(L, Id, Err);
}

static VOID
Dispatch(LINK *L, const UCHAR *F)
{
    USHORT Type = (USHORT)(F[4] | (F[5] << 8));
    ULONG  Id = Get32(F + 8), Len = Get32(F + 12);
    const UCHAR *P = F + HDR;

    switch (Type) {
    case 1: Send(L, 0x81, Id, P, Len, NULL, 0); break;
    case 2: DoExec(L, Id, P, Len); break;
    case 3: DoPut(L, Id, P, Len); break;
    case 4: DoGet(L, Id, P, Len); break;
    case 5: DoInfo(L, Id); break;
    case 6: DoTime(L, Id, P, Len); break;
    default:
        Log("unknown frame type %u", Type);
        SendStatus(L, Id, ERROR_NOT_SUPPORTED);
    }
}

/* выбор bulk IN/OUT из описания интерфейса для данной скорости */
static BOOL
PickPipes(LINK *L, const USBFN_CLASS_INTERFACE *Ci)
{
    UCHAR i;

    L->PipeIn = L->PipeOut = 0;
    for (i = 0; i < Ci->PipeCount && i < MAX_NUM_USBFN_PIPES; i++) {
        const USBFN_PIPE_INFORMATION *Pi = &Ci->PipeArr[i];
        if ((Pi->EpDesc.bmAttributes & 3) != 2) {
            continue;
        }
        if (Pi->EpDesc.bEndpointAddress & 0x80) {
            L->PipeIn = Pi->PipeId;
            L->MaxIn = Pi->EpDesc.wMaxPacketSize;
        } else {
            L->PipeOut = Pi->PipeId;
        }
    }
    return L->PipeIn != 0 && L->PipeOut != 0;
}

static WCHAR *
FindDevice(VOID)
{
    ULONG  Len = 0;
    WCHAR *List;

    if (CM_Get_Device_Interface_List_SizeW(&Len, (LPGUID)&kIfGuid, NULL, CM_GET_DEVICE_INTERFACE_LIST_PRESENT) != CR_SUCCESS ||
        Len <= 1) {
        return NULL;
    }
    List = (WCHAR *)HeapAlloc(GetProcessHeap(), HEAP_ZERO_MEMORY, (Len + 1) * sizeof(WCHAR));
    if (CM_Get_Device_Interface_ListW((LPGUID)&kIfGuid, NULL, List, Len, CM_GET_DEVICE_INTERFACE_LIST_PRESENT) != CR_SUCCESS ||
        List[0] == 0) {
        HeapFree(GetProcessHeap(), 0, List);
        return NULL;
    }
    return List;
}

static const char *kEv[] = { "min", "attach", "reset", "detach", "suspend", "resume", "setup", "configured",
                             "unconfigured", "porttype", "teardown", "setinterface" };

static VOID
Session(HANDLE Dev)
{
    LINK   L = { 0 };
    USBFN_CLASS_INFORMATION_PACKET *Cip;
    USBFN_NOTIFICATION Nt;
    OVERLAPPED OvEv = { 0 }, OvRx = { 0 };
    HANDLE     W[2];
    DWORD      R, Got;
    BOOL       EvPend = FALSE, RxPend = FALSE;
    ULONG      Have = 0, Speed = UsbfnBusSpeedHigh, i;

    L.Dev = Dev;
    Cip = (USBFN_CLASS_INFORMATION_PACKET *)HeapAlloc(GetProcessHeap(), HEAP_ZERO_MEMORY, sizeof(*Cip));
    if (!Ioctl(Dev, IOCTL_GENERICUSBFN_GET_CLASS_INFO, NULL, 0, Cip, sizeof(*Cip), &R, 5000)) {
        Log("GET_CLASS_INFO err %u", GetLastError());
        goto out;
    }
    Log("class info: fs %u pipes, hs %u, ss %u; name %S guid %S", Cip->FullSpeedClassInterface.PipeCount,
        Cip->HighSpeedClassInterface.PipeCount, Cip->SuperSpeedClassInterface.PipeCount, Cip->InterfaceName, Cip->InterfaceGuid);
    for (i = 0; i < Cip->HighSpeedClassInterface.PipeCount && i < MAX_NUM_USBFN_PIPES; i++) {
        Log("  hs pipe %u: ep %02x attr %u mps %u", Cip->HighSpeedClassInterface.PipeArr[i].PipeId,
            Cip->HighSpeedClassInterface.PipeArr[i].EpDesc.bEndpointAddress,
            Cip->HighSpeedClassInterface.PipeArr[i].EpDesc.bmAttributes,
            Cip->HighSpeedClassInterface.PipeArr[i].EpDesc.wMaxPacketSize);
    }
    if (!Ioctl(Dev, IOCTL_GENERICUSBFN_ACTIVATE_USB_BUS, NULL, 0, NULL, 0, &R, 5000)) {
        Log("ACTIVATE_USB_BUS err %u", GetLastError());
        goto out;
    }
    Log("bus activated");

    OvEv.hEvent = CreateEventW(NULL, TRUE, FALSE, NULL);
    OvRx.hEvent = CreateEventW(NULL, TRUE, FALSE, NULL);
    W[0] = OvEv.hEvent;
    W[1] = OvRx.hEvent;

    while (!gStop) {
        if (!EvPend) {
            ResetEvent(OvEv.hEvent);
            ZeroMemory(&Nt, sizeof(Nt));
            if (!DeviceIoControl(Dev, IOCTL_GENERICUSBFN_BUS_EVENT_NOTIFICATION, NULL, 0, &Nt, sizeof(Nt), &R, &OvEv) &&
                GetLastError() != ERROR_IO_PENDING) {
                Log("BUS_EVENT err %u", GetLastError());
                break;
            }
            EvPend = TRUE;
        }
        if (L.Up && !RxPend) {
            ResetEvent(OvRx.hEvent);
            if (!DeviceIoControl(Dev, IOCTL_GENERICUSBFN_TRANSFER_OUT, &L.PipeOut, sizeof(L.PipeOut), gRx + Have,
                                 RXBUF - Have, &R, &OvRx) && GetLastError() != ERROR_IO_PENDING) {
                Log("rx submit err %u", GetLastError());
                L.Up = FALSE;
            } else {
                RxPend = TRUE;
            }
        }

        switch (WaitForMultipleObjects(RxPend ? 2 : 1, W, FALSE, 1000)) {
        case WAIT_OBJECT_0:
            EvPend = FALSE;
            if (!GetOverlappedResult(Dev, &OvEv, &R, FALSE)) {
                Log("BUS_EVENT result err %u", GetLastError());
                goto out;
            }
            Log("event %s (%u) arg %u", Nt.Event < 12 ? kEv[Nt.Event] : "?", Nt.Event, Nt.u.ConfigurationValue);
            if (Nt.Event == UsbfnEventReset) {
                Speed = Nt.u.BusSpeed;
            }
            if (Nt.Event == UsbfnEventConfigured) {
                const USBFN_CLASS_INTERFACE *Ci = Speed == UsbfnBusSpeedSuper ? &Cip->SuperSpeedClassInterface :
                                                  Speed == UsbfnBusSpeedFull  ? &Cip->FullSpeedClassInterface :
                                                                                &Cip->HighSpeedClassInterface;
                if (!PickPipes(&L, Ci) && !PickPipes(&L, &Cip->HighSpeedClassInterface)) {
                    Log("no bulk pipes");
                } else {
                    Log("link up: speed %u pipe in %u out %u mps %u", Speed, L.PipeIn, L.PipeOut, L.MaxIn);
                    L.Up = TRUE;
                    Have = 0;
                }
            } else if (Nt.Event == UsbfnEventDetach || Nt.Event == UsbfnEventUnConfigured ||
                       Nt.Event == UsbfnEventReset || Nt.Event == UsbfnEventBusTearDown) {
                if (L.Up) {
                    Log("link down");
                }
                L.Up = FALSE;
                if (RxPend) {
                    CancelIoEx(Dev, &OvRx);
                    GetOverlappedResult(Dev, &OvRx, &R, TRUE);
                    RxPend = FALSE;
                }
                if (Nt.Event == UsbfnEventBusTearDown) {
                    goto out;
                }
            }
            break;

        case WAIT_OBJECT_0 + 1:
            RxPend = FALSE;
            if (!GetOverlappedResult(Dev, &OvRx, &Got, FALSE)) {
                Log("rx err %u", GetLastError());
                L.Up = FALSE;
                Have = 0;
                break;
            }
            Have += Got;
            /* разбор целых кадров; хвост короче заголовка — выравнивающий байт хоста */
            for (;;) {
                ULONG Len;
                if (Have < HDR) {
                    Have = 0;
                    break;
                }
                if (Get32(gRx) != MAGIC || (Len = Get32(gRx + 12)) > MAXPAY) {
                    Log("bad frame (magic %08x), drop %u bytes", Get32(gRx), Have);
                    Have = 0;
                    break;
                }
                if (Have < HDR + Len) {
                    break;            /* ждём остаток */
                }
                Dispatch(&L, gRx);
                if (Have > HDR + Len) {
                    MoveMemory(gRx, gRx + HDR + Len, Have - HDR - Len);
                }
                Have -= HDR + Len;
            }
            break;

        default:
            break;
        }
    }
out:
    if (RxPend) { CancelIoEx(Dev, &OvRx); GetOverlappedResult(Dev, &OvRx, &R, TRUE); }
    if (EvPend) { CancelIoEx(Dev, &OvEv); GetOverlappedResult(Dev, &OvEv, &R, TRUE); }
    Ioctl(Dev, IOCTL_GENERICUSBFN_DEACTIVATE_USB_BUS, NULL, 0, NULL, 0, &R, 2000);
    if (OvEv.hEvent) CloseHandle(OvEv.hEvent);
    if (OvRx.hEvent) CloseHandle(OvRx.hEvent);
    HeapFree(GetProcessHeap(), 0, Cip);
}

/* диагностика при старте: команда cmd с дописыванием вывода в %SystemRoot%\elishdiag.txt */
static VOID
Run(const WCHAR *Cmd, DWORD WaitMs)
{
    WCHAR               Line[1024];
    STARTUPINFOW        Si = { sizeof(Si) };
    PROCESS_INFORMATION Pi;

    lstrcpyW(Line, L"cmd.exe /d /c \"(echo ---- ");
    lstrcatW(Line, Cmd);
    lstrcatW(Line, L" & ");
    lstrcatW(Line, Cmd);
    lstrcatW(Line, L") >> C:\\Windows\\elishdiag.txt 2>&1\"");
    if (CreateProcessW(NULL, Line, NULL, NULL, FALSE, CREATE_NO_WINDOW, NULL, NULL, &Si, &Pi)) {
        if (WaitForSingleObject(Pi.hProcess, WaitMs) == WAIT_TIMEOUT) {
            Log("run: timeout %u ms, kill", WaitMs);
            TerminateProcess(Pi.hProcess, 1);
            WaitForSingleObject(Pi.hProcess, 2000);   /* дать умереть до закрытия хендлов */
        }
        CloseHandle(Pi.hProcess);
        CloseHandle(Pi.hThread);
    }
}

#define FDEV L"\"URS\\VEN_QCOM&DEV_0597&SUBSYS_MTP08250&FUNCTION\\3&4281cf3&0&0\""

/* разовая диагностика USB (logman/restart-device/tracerpt) — только по явному ключу DiagEnable=1 */
static BOOL
DiagEnabled(VOID)
{
    HKEY  K;
    DWORD V = 0, N = sizeof(V), T = 0;

    if (RegOpenKeyExW(HKEY_LOCAL_MACHINE, L"SYSTEM\\CurrentControlSet\\Services\\elishlink", 0,
                      KEY_QUERY_VALUE, &K) != 0) {
        return FALSE;
    }
    if (RegQueryValueExW(K, L"DiagEnable", NULL, &T, (LPBYTE)&V, &N) != 0 || T != REG_DWORD) {
        V = 0;
    }
    RegCloseKey(K);
    return V != 0;
}

static VOID
Diag(VOID)
{
    Log("diag start");
    /* без драйверов пробуждения Modern Standby не возвращает экран: гасить ничего не даём */
    Run(L"powercfg /change monitor-timeout-ac 0 & powercfg /change monitor-timeout-dc 0", 20000);
    Run(L"powercfg /change standby-timeout-ac 0 & powercfg /change standby-timeout-dc 0", 20000);
    Run(L"powercfg /change hibernate-timeout-ac 0 & powercfg /change hibernate-timeout-dc 0", 20000);
    Run(L"powercfg /setacvalueindex SCHEME_CURRENT SUB_VIDEO VIDEOCONLOCK 0 & powercfg /setdcvalueindex SCHEME_CURRENT SUB_VIDEO VIDEOCONLOCK 0 & powercfg /setactive SCHEME_CURRENT", 20000);
    Run(L"sc query elishusb", 10000);
    if (!DiagEnabled()) {
        Log("diag: usb trace/restart skipped (set DiagEnable=1 to run)");
        return;
    }
    Run(L"logman start elishtr -p Microsoft-WindowsPhone-Ufx 0xffffffffffffffff 0xff -o C:\\Windows\\elishtr.etl -ets", 20000);
    Run(L"logman update elishtr -p Microsoft-WindowsPhone-UfxSynopsys 0xffffffffffffffff 0xff -ets", 20000);
    Run(L"pnputil /restart-device " FDEV, 30000);
    Sleep(15000);
    Run(L"logman stop elishtr -ets", 20000);
    Run(L"tracerpt C:\\Windows\\elishtr.etl -o C:\\Windows\\elishtr.xml -of XML -y", 60000);
    Run(L"pnputil /enum-devices /instanceid " FDEV L" /properties", 30000);
    Run(L"pnputil /enum-devices /problem", 30000);
    Run(L"pnputil /enum-devices /class USBFunctionController", 30000);
    Log("diag done");
}

static DWORD WINAPI
Worker(LPVOID Ctx)
{
    ULONG Miss = 0;

    (VOID)Ctx;
    gRx = (UCHAR *)VirtualAlloc(NULL, RXBUF, MEM_COMMIT | MEM_RESERVE, PAGE_READWRITE);
    gTx = (UCHAR *)VirtualAlloc(NULL, TXBUF, MEM_COMMIT | MEM_RESERVE, PAGE_READWRITE);
    gWork = (UCHAR *)VirtualAlloc(NULL, MAXPAY, MEM_COMMIT | MEM_RESERVE, PAGE_READWRITE);
    Log("elishlink start, pid %u", GetCurrentProcessId());
    Diag();

    while (!gStop) {
        WCHAR *Path = FindDevice();
        HANDLE Dev;

        if (Path == NULL) {
            if (Miss++ % 60 == 0) {
                Log("GenericUSBFn interface not present yet");
            }
            Sleep(1000);
            continue;
        }
        Miss = 0;
        Log("open %S", Path);
        Dev = CreateFileW(Path, GENERIC_READ | GENERIC_WRITE, FILE_SHARE_READ | FILE_SHARE_WRITE, NULL, OPEN_EXISTING,
                          FILE_FLAG_OVERLAPPED, NULL);
        HeapFree(GetProcessHeap(), 0, Path);
        if (Dev == INVALID_HANDLE_VALUE) {
            Log("open err %u", GetLastError());
            Sleep(2000);
            continue;
        }
        Session(Dev);
        CloseHandle(Dev);
        Log("session ended");
        Sleep(1000);
    }
    if (gDone != NULL) {
        SetEvent(gDone);   /* Session() гарантированно дошла до DEACTIVATE_USB_BUS в out: */
    }
    return 0;
}

/* ---------------- служба ---------------- */

static DWORD WINAPI
Handler(DWORD Ctl, DWORD Type, LPVOID Data, LPVOID Ctx)
{
    (VOID)Type; (VOID)Data; (VOID)Ctx;
    if (Ctl == SERVICE_CONTROL_STOP || Ctl == SERVICE_CONTROL_SHUTDOWN) {
        gStop = 1;
        gSs.dwCurrentState = SERVICE_STOP_PENDING;
        gSs.dwControlsAccepted = 0;
        gSs.dwWaitHint = 15000;
        SetServiceStatus(gSsh, &gSs);
        if (gDone != NULL && WaitForSingleObject(gDone, 10000) == WAIT_OBJECT_0) {
            /* Worker вышел: сессия закрыта (DEACTIVATE) — процесс завершит Entry после dispatcher */
            gSs.dwCurrentState = SERVICE_STOPPED;
            gSs.dwWin32ExitCode = 0;
            SetServiceStatus(gSsh, &gSs);
            return NO_ERROR;
        }
        Log("handler: worker did not stop in 10 s, force exit");
        gSs.dwCurrentState = SERVICE_STOPPED;
        SetServiceStatus(gSsh, &gSs);
        ExitProcess(0);   /* крайний случай */
    }
    return NO_ERROR;
}

static VOID WINAPI
SvcMain(DWORD Argc, LPWSTR *Argv)
{
    (VOID)Argc; (VOID)Argv;
    gSsh = RegisterServiceCtrlHandlerExW(L"elishlink", Handler, NULL);
    gSs.dwServiceType = SERVICE_WIN32_OWN_PROCESS;
    gSs.dwCurrentState = SERVICE_RUNNING;
    gSs.dwControlsAccepted = SERVICE_ACCEPT_STOP | SERVICE_ACCEPT_SHUTDOWN;
    SetServiceStatus(gSsh, &gSs);
    Worker(NULL);
    gSs.dwCurrentState = SERVICE_STOPPED;
    SetServiceStatus(gSsh, &gSs);
}

void __cdecl
Entry(void)
{
    static SERVICE_TABLE_ENTRYW Tbl[] = { { L"elishlink", SvcMain }, { NULL, NULL } };
    LPWSTR Cl = GetCommandLineW();
    int    i;
    HKEY   K;
    DWORD  One = 1;

    Log("entry: %S", Cl);
    gDone = CreateEventW(NULL, TRUE, FALSE, NULL);
    if (RegCreateKeyExW(HKEY_LOCAL_MACHINE, L"SYSTEM\\CurrentControlSet\\Services\\elishlink", 0, NULL, 0, KEY_SET_VALUE, NULL, &K, NULL) == 0) {
        RegSetValueExW(K, L"EntryCalled", 0, REG_DWORD, (const BYTE *)&One, 4);
        RegFlushKey(K);
        RegCloseKey(K);
    }

    for (i = 0; Cl[i]; i++) {
        if (Cl[i] == L'-' && Cl[i + 1] == L'p') {
            Log("probe ok");
            ExitProcess(0);
        }
        if (Cl[i] == L'-' && (Cl[i + 1] == L'c' || Cl[i + 1] == L'C')) {
            Worker(NULL);
            ExitProcess(0);
        }
    }
    if (!StartServiceCtrlDispatcherW(Tbl)) {
        Log("dispatcher failed %u, console mode", GetLastError());
        Worker(NULL);
    }
    ExitProcess(0);
}
