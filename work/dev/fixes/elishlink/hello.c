/* минимальный exe для проверки тулчейна: пишет %SystemRoot%\Temp\hello_<VAR>.txt */
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#define S2(x) L#x
#define S(x) S2(x)
void __cdecl Entry(void)
{
    HANDLE F = CreateFileW(L"C:\\Windows\\Temp\\hello_" S(VAR) L".txt", GENERIC_WRITE, 0, NULL, CREATE_ALWAYS, 0, NULL);
    DWORD W;
    if (F != INVALID_HANDLE_VALUE) { WriteFile(F, "ok\r\n", 4, &W, NULL); CloseHandle(F); }
    ExitProcess(0);
}
