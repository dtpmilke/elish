/* Read current PnP resource lists only. Neither installation nor driver I/O. */
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <cfgmgr32.h>
#include <stdio.h>
#include <string.h>
#include <wchar.h>

typedef struct {
    DEVINST dev;
    WCHAR id[MAX_DEVICE_ID_LEN], pdo[256], service[128];
    ULONG status, problem;
} Identity;

typedef struct {
    DWORD length;
    BYTE data[65536];
} Snapshot;

static Snapshot raw, translated, reread;
static WCHAR present[16384];

static int property(DEVINST dev, ULONG key, WCHAR *s, ULONG maxbytes)
{
    ULONG bytes = maxbytes, type = 0;
    return CM_Get_DevNode_Registry_PropertyW(dev,key,&type,s,&bytes,0)==CR_SUCCESS &&
        type==REG_SZ && bytes>=4 && bytes<=maxbytes && !(bytes%2) &&
        s[bytes/2-1]==0 && wcslen(s)==bytes/2-1;
}

static int identify(Identity *id)
{
    const WCHAR display[]=L"{4d36e968-e325-11ce-bfc1-08002be10318}";
    if (CM_Get_Device_ID_ListW(display,present,ARRAYSIZE(present),
        CM_GETIDLIST_FILTER_CLASS|CM_GETIDLIST_FILTER_PRESENT)!=CR_SUCCESS) return 0;
    unsigned matches=0;
    for (WCHAR *p=present; *p; p+=wcslen(p)+1) {
#ifdef LOCAL_CONTROL
        if (_wcsnicmp(p,L"PCI\\VEN_",8)) continue;
#else
        if (_wcsicmp(p,L"ACPI\\VEN_QCOM&DEV_253A&SUBSYS_MTP08250&REV_0D1E\\0") &&
            _wcsicmp(p,L"ACPI\\VEN_QCOM&DEV_253A&SUBSYS_MTP08250&REV_011E\\0")) continue;
#endif
        if (++matches != 1 || wcscpy_s(id->id,ARRAYSIZE(id->id),p)) return 0;
    }
    if (matches!=1 || CM_Locate_DevNodeW(&id->dev,id->id,CM_LOCATE_DEVNODE_NORMAL)!=CR_SUCCESS)
        return 0;
    return property(id->dev,CM_DRP_PHYSICAL_DEVICE_OBJECT_NAME,id->pdo,sizeof(id->pdo)) &&
        property(id->dev,CM_DRP_SERVICE,id->service,sizeof(id->service)) &&
        CM_Get_DevNode_Status(&id->status,&id->problem,id->dev,0)==CR_SUCCESS;
}

static int read_list(HKEY key,const WCHAR *pdo,const WCHAR *suffix,Snapshot *data)
{
    WCHAR name[300];
    DWORD type=0;
    if (swprintf_s(name,ARRAYSIZE(name),L"%ls.%ls",pdo,suffix)<0) return 0;
    data->length=sizeof(data->data);
    LSTATUS result=RegQueryValueExW(key,name,NULL,&type,data->data,&data->length);
    if (result!=ERROR_SUCCESS || type!=REG_RESOURCE_LIST ||
        data->length<20 || data->length>sizeof(data->data)) {
        fprintf(stderr,"Resource unavailable: %ls status=%ld type=%lu size=%lu\n",
                suffix,result,type,data->length);
        return 0;
    }
    return 1;
}

static int stable(HKEY key,const WCHAR *pdo,const WCHAR *suffix,const Snapshot *data)
{
    return read_list(key,pdo,suffix,&reread) && reread.length==data->length &&
           !memcmp(data->data,reread.data,data->length);
}

static void dump(const char *label,const Snapshot *s)
{
    printf("%s=",label);
    for (DWORD i=0; i<s->length; ++i) printf("%02x",(unsigned)s->data[i]);
    puts("");
}

int main(void)
{
    Identity first={0}, last={0};
    HKEY key;
    if (!identify(&first)) {
        fputs("No unique matching display PDO. No fallback.\n",stderr);
        return 2;
    }
    LSTATUS status=RegOpenKeyExW(HKEY_LOCAL_MACHINE,
        L"HARDWARE\\RESOURCEMAP\\PnP Manager\\PnpManager",0,KEY_QUERY_VALUE,&key);
    if (status!=ERROR_SUCCESS) return 3;
    int ok=read_list(key,first.pdo,L"Raw",&raw) &&
           read_list(key,first.pdo,L"Translated",&translated) &&
           stable(key,first.pdo,L"Raw",&raw) && stable(key,first.pdo,L"Translated",&translated);
    RegCloseKey(key);
    if (!ok || !identify(&last) || first.dev!=last.dev || first.status!=last.status ||
        first.problem!=last.problem || wcscmp(first.id,last.id) ||
        wcscmp(first.pdo,last.pdo) || wcscmp(first.service,last.service)) return 4;
#ifdef LOCAL_CONTROL
    puts("scope=host-control");
#else
    puts("scope=elish-observation");
#endif
    printf("id=%ls\npdo=%ls\nservice=%ls\nstatus=%08lx\nproblem=%lu\nuptime_ms=%llu\n",
           first.id,first.pdo,first.service,first.status,first.problem,GetTickCount64());
    dump("raw",&raw);
    dump("translated",&translated);
    puts("stable=1");
    return fflush(stdout)==0 && !ferror(stdout) ? 0 : 5;
}
