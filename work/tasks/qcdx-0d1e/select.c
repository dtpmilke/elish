#define UNICODE
#define _UNICODE
#include <windows.h>
#include <setupapi.h>
#include <newdev.h>
#include <cfgmgr32.h>
#include <stdio.h>
#include <wchar.h>

static const WCHAR node[] = L"ACPI\\VEN_QCOM&DEV_253A&SUBSYS_MTP08250&REV_0D1E\\0";
static int fail(const char *at) {
    DWORD e = GetLastError();
    printf("FAIL %s error=0x%08lx\n", at, e);
    return 2;
}

static int run(HDEVINFO set, SP_DEVINFO_DATA *dev, int mode) {
    ULONG status = 0, problem = 0;
    WCHAR service[128] = {0};
    if (CM_Get_DevNode_Status(&status, &problem, dev->DevInst, 0) != CR_SUCCESS) return 3;
    if (!SetupDiGetDeviceRegistryProperty(set,dev,SPDRP_SERVICE,NULL,(PBYTE)service,sizeof service,NULL)) {
        if (mode!=2 || GetLastError()!=ERROR_INVALID_DATA) return fail("service");
        service[0]=0;
    }
    wprintf(L"node=%ls service=%ls problem=%lu status=%08lx\n",node,service,problem,status);
    if (mode == 1 && (_wcsicmp(service,L"BasicDisplay") || problem || !(status & DN_STARTED))) return 4;
    if (mode == 2 && service[0] && _wcsicmp(service,L"QCDX") && _wcsicmp(service,L"BasicDisplay")) return 5;
    SP_DEVINSTALL_PARAMS install = {0};
    install.cbSize = sizeof install;
    if (!SetupDiGetDeviceInstallParams(set,dev,&install)) return fail("params");
    install.Flags |= DI_QUIETINSTALL;
    if (!SetupDiSetDeviceInstallParams(set,dev,&install)) return fail("quiet");
    if (!SetupDiBuildDriverInfoList(set,dev,SPDIT_COMPATDRIVER)) return fail("build");
    SP_DRVINFO_DATA basic = {0}, qc = {0};
    int nb = 0, nq = 0;
    for (DWORD i=0;;++i) {
        SP_DRVINFO_DATA item = {0};
        item.cbSize = sizeof item;
        if (!SetupDiEnumDriverInfo(set,dev,SPDIT_COMPATDRIVER,i,&item)) {
            if (GetLastError()!=ERROR_NO_MORE_ITEMS) return fail("enum");
            break;
        }
        SP_DRVINFO_DETAIL_DATA detail = {0};
        detail.cbSize = sizeof detail;
        if (!SetupDiGetDriverInfoDetail(set,dev,&item,&detail,sizeof detail,NULL) &&
            GetLastError()!=ERROR_INSUFFICIENT_BUFFER) return fail("detail");
        SP_DRVINSTALL_PARAMS params = {0};
        params.cbSize = sizeof params;
        if (!SetupDiGetDriverInstallParams(set,dev,&item,&params)) return fail("rank");
        wprintf(L"candidate=%ls section=%ls rank=%08lx provider=%ls\n",
                detail.InfFileName,detail.SectionName,params.Rank,item.ProviderName);
        if (!_wcsicmp(detail.InfFileName,L"C:\\Windows\\INF\\display.inf") &&
            !_wcsicmp(detail.SectionName,L"MSBDA") && params.Rank==0x00fb2006) { basic=item; ++nb; }
        if (!_wcsicmp(detail.InfFileName,L"C:\\Windows\\INF\\oem7.inf") &&
            !_wcsicmp(detail.SectionName,L"QCDX_Inst_MTP_8250") && params.Rank==0x80d10001) { qc=item; ++nq; }
    }
    if (nb!=1 || (mode!=2 && nq!=1)) {printf("STOP basic=%d qc=%d\n",nb,nq);return 6;}
    if (!SetupDiSetSelectedDriver(set,dev,&basic)) return fail("select fallback in memory");
    if (!mode) {puts("PROBE_OK");return 0;}
    if (mode==1 && !SetupDiSetSelectedDriver(set,dev,&qc)) return fail("select Qualcomm");
    BOOL reboot=FALSE;
    fflush(stdout);
    if (!DiInstallDevice(NULL,set,dev,mode==1?&qc:&basic,DIIDFLAG_NOFINISHINSTALLUI,&reboot))
        return fail("DiInstallDevice");
    printf("INSTALL_OK mode=%d reboot=%d\n",mode,reboot);
    return reboot?7:0;
}
int wmain(int argc,WCHAR **argv) {
    if (argc!=2) return 1;
    int mode=!wcscmp(argv[1],L"probe")?0:!wcscmp(argv[1],L"qualcomm")?1:!wcscmp(argv[1],L"restore")?2:-1;
    if (mode<0) return 1;
    HDEVINFO set=SetupDiCreateDeviceInfoList(NULL,NULL);
    if (set==INVALID_HANDLE_VALUE) return fail("set");
    SP_DEVINFO_DATA dev={0};
    dev.cbSize=sizeof dev;
    int rc=SetupDiOpenDeviceInfo(set,node,NULL,0,&dev)?run(set,&dev,mode):fail("open");
    SetupDiDestroyDeviceInfoList(set);
    return rc;
}
