// Read scalar DxgKrnl packet fields from a local ETL using its TDH manifest.
#include <windows.h>
#include <evntrace.h>
#include <evntcons.h>
#include <tdh.h>
#include <shellapi.h>
#include <stdio.h>

static const GUID dxg = {0x802ec45a,0x1e99,0x4b83,{0x99,0x20,0x87,0xc9,0x82,0x77,0xba,0x9d}};

static void write_chunk(const char *data, int n)
{
    DWORD written;
    if (n < 0 || !WriteFile(GetStdHandle(STD_OUTPUT_HANDLE),data,(DWORD)n,&written,NULL) || written!=(DWORD)n)
        ExitProcess(ERROR_WRITE_FAULT);
}

static void WINAPI record(PEVENT_RECORD e)
{
    const EVENT_HEADER *h=&e->EventHeader;
    if (!IsEqualGUID(&dxg,&h->ProviderId)) return;
    switch (h->EventDescriptor.Id) {
    case 22: case 27: case 28: case 29: case 30: case 31: case 32: case 45:
    case 76: case 77: case 169: case 170: case 175: case 176: case 177:
    case 178: case 179: case 180: case 244: case 245: case 450: case 451:
    case 461: case 540: break;
    default: return;
    }
    static union { ULONGLONG align; BYTE data[32768]; } buffer;
    PTRACE_EVENT_INFO info=(PTRACE_EVENT_INFO)buffer.data;
    ULONG size=sizeof(buffer);
    ULONG rc=TdhGetEventInformation(e,0,NULL,info,&size);
    if (rc) ExitProcess(rc);
    static char row[4096];
    int offset=sprintf_s(row,sizeof(row),"%u %u %llu %lu %lu",h->EventDescriptor.Id,
        h->EventDescriptor.Version,(ULONGLONG)h->TimeStamp.QuadPart,h->ProcessId,h->ThreadId);
    for (ULONG i=0;i<info->TopLevelPropertyCount;i++) {
        EVENT_PROPERTY_INFO *p=&info->EventPropertyInfoArray[i];
        if ((p->Flags&(PropertyStruct|PropertyParamCount|PropertyParamFixedCount)) || p->count!=1) continue;
        PROPERTY_DATA_DESCRIPTOR prop={0};
        const WCHAR *name=(WCHAR *)(buffer.data+p->NameOffset);
        prop.PropertyName=(ULONGLONG)(ULONG_PTR)name;
        prop.ArrayIndex=ULONG_MAX;
        DWORD bytes=0;
        rc=TdhGetPropertySize(e,0,NULL,1,&prop,&bytes);
        if (rc) ExitProcess(rc);
        if (bytes!=1 && bytes!=2 && bytes!=4 && bytes!=8) continue;
        ULONGLONG value=0;
        rc=TdhGetProperty(e,0,NULL,1,&prop,bytes,(PBYTE)&value);
        if (rc) ExitProcess(rc);
        int count=sprintf_s(row+offset,sizeof(row)-offset," %ls=%llu",name,value);
        if (count<0) ExitProcess(ERROR_INSUFFICIENT_BUFFER);
        offset+=count;
    }
    row[offset++]='\n';
    write_chunk(row,offset);
}

void entry(void)
{
    int argc;
    WCHAR **argv=CommandLineToArgvW(GetCommandLineW(),&argc);
    if (!argv || argc!=2) ExitProcess(ERROR_INVALID_PARAMETER);
    EVENT_TRACE_LOGFILEW log={0};
    log.LogFileName=argv[1];
    log.ProcessTraceMode=PROCESS_TRACE_MODE_EVENT_RECORD | PROCESS_TRACE_MODE_RAW_TIMESTAMP;
    log.EventRecordCallback=record;
    TRACEHANDLE handle=OpenTraceW(&log);
    if (handle==INVALID_PROCESSTRACE_HANDLE) ExitProcess(GetLastError());
    char header[96];
    int n=sprintf_s(header,sizeof(header),"clock %lu %llu lost %lu\n",log.LogfileHeader.ReservedFlags,
        (ULONGLONG)log.LogfileHeader.PerfFreq.QuadPart,log.LogfileHeader.EventsLost);
    write_chunk(header,n);
    ULONG status=ProcessTrace(&handle,1,NULL,NULL);
    CloseTrace(handle);
    ExitProcess(status);
}
