#include <assert.h>
#include <stdio.h>
#include <string.h>
#define MAX_FINGERS 10
#define REPORT_ID_TOUCH 1
typedef struct {unsigned char Tip, Id; unsigned short X,Y;} HID_CONTACT;
typedef struct {unsigned char ReportId; HID_CONTACT C[10]; unsigned short ScanTime; unsigned char Count;} TOUCH_REPORT;
#include "recovery.h"
int main(void) {
    NvtRecovery s = {0};
    unsigned char now[10]={1,1}, fd[]={253,254,253,254,253,254}, info[]={26,229,32,50,6,64,10,0};
    unsigned short x[10]={111,222}, y[10]={333,444};
    TOUCH_REPORT r;
    assert(NvtMakeReport(&s,&r,now,x,y)==2);
    NvtCommit(&s,&r,0);
    assert(!s.held.Count && !s.retry.Count);
    NvtCommit(&s,&r,1);
    now[0]=0; x[0]=999;
    assert(NvtMakeReport(&s,&r,now,x,y)==2 && !r.C[0].Tip && r.C[0].X==111 && r.C[1].Tip);
    NvtCommit(&s,&r,0);
    assert(s.held.Count==2 && s.retry.Count==2);
    r=s.retry; NvtCommit(&s,&r,1);
    assert(s.held.Count==1 && s.held.C[0].Id==1 && !s.retry.Count);
    now[1]=0; now[2]=1;
    assert(NvtMakeReport(&s,&r,now,x,y)==2);
    NvtCommit(&s,&r,0);
    assert(s.retry.Count==1 && !s.retry.C[0].Tip && s.retry.C[0].Id==1);
    r=s.retry; NvtCommit(&s,&r,1);
    assert(!s.held.Count && !s.retry.Count);
    now[1]=1; now[2]=0;
    assert(NvtMakeReport(&s,&r,now,x,y)==1);
    NvtCommit(&s,&r,1);
    puts("PASS: a missed lift cannot replay a new undelivered press");
    unsigned run=0;
    for(int i=0;i<10;i++)run=NvtWatch(run,fd);
    assert(run==10 && !NvtWatch(run,info) && NvtWatch(run,fd)==11);
    NvtBeginReset(&s);
    assert(s.retry.Count==1 && !s.retry.C[0].Tip && s.retry.C[0].Id==1);
    r=s.retry; NvtCommit(&s,&r,0); assert(s.retry.Count==1);
    NvtCommit(&s,&r,1); assert(!s.retry.Count && !s.held.Count);
    assert(!NvtCanReload(&s,0,1) && NvtCanReload(&s,0,0));
    assert(!NvtReloadDone(&s,0,1,1,info) && s.pending && !s.failures);
    assert(!NvtReloadDone(&s,0,0,0,info) && !NvtCanReload(&s,999,0) && NvtCanReload(&s,1000,0));
    info[7]=1; assert(!NvtReloadDone(&s,1000,1,0,info) && s.due==3000);
    info[7]=0; info[1]=0;
    for(int i=0;i<20;i++)assert(!NvtReloadDone(&s,s.due,1,0,info));
    assert(s.failures==6 && !NvtCanReload(&s,s.due-1,0));
    info[1]=229;
    assert(NvtReloadDone(&s,s.due,1,0,info) && !s.pending && !s.failures);
    memset(now,1,sizeof(now));
    assert(NvtMakeReport(&s,&r,now,x,y)==10);
    NvtCommit(&s,&r,1); NvtLiftAll(&s); assert(s.retry.Count==10);
    for(unsigned i=0;i<10;i++)assert(!s.retry.C[i].Tip && s.retry.C[i].Id==i);
    r=s.retry;
    NvtCommit(&s,&r,1);
    for(unsigned i=0;i<108;i++){
        NvtBeginReset(&s);
        assert(NvtCanReload(&s,0,0));
        assert(NvtReloadDone(&s,0,1,0,info));
        assert(!s.retry.Count && !s.pending);
    }
    assert(s.resets==109);
    puts("PASS: 108 synthetic reset cycles after mixed-contact recovery");
    puts("PASS: WDT 10/11, interrupted reload, FW validation, bounded delay, HID loss/retry, 10 contacts");
    return 0;
}
