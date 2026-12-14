#include "a650_bw.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static void need(int condition, const char *what) {
    if (!condition) { fprintf(stderr,"FAIL: %s\n",what); exit(1); }
}
static void load(const char *path, void *data, size_t n) {
    FILE *f=fopen(path,"rb");
    need(f && fread(data,1,n,f)==n && fgetc(f)==EOF,path);
    fclose(f);
}
static void reject(uint32_t *out, const uint32_t *in, uint8_t *db,
                   size_t dbn, unsigned seq, A650BwPolicy p) {
    uint32_t sent[A650_BW_WORDS];
    memset(out,0xe7,sizeof sent); memcpy(sent,out,sizeof sent);
    need(!a650_bw_candidate(out,A650_BW_WORDS,in,A650_BW_WORDS,db,dbn,seq,p),"reject");
    need(!memcmp(out,sent,sizeof sent),"failed build must not modify buffer");
}
int main(void) {
    uint8_t db[4096];
    uint32_t out[A650_BW_WORDS], ref[A650_BW_WORDS], want[A650_BW_WORDS], bad[A650_BW_WORDS];
    load("icb-live.bin",db,sizeof db);
    load("archived.bin",ref,sizeof ref);
    load("expected-archive.bin",want,sizeof want);
    need(a650_bw_candidate(out,A650_BW_WORDS,ref,A650_BW_WORDS,db,sizeof db,
        0xfff,A650_BW_POLICY_ARCHIVE_EXPERIMENT),"historical wait encoding");
    need(!memcmp(out,want,sizeof out),"historical encoding byte-for-byte");
    load("expected-oem.bin",want,sizeof want);
    need(a650_bw_candidate(out,A650_BW_WORDS,ref,A650_BW_WORDS,db,sizeof db,
        0xfff,A650_BW_POLICY_OEM_LINUX_EXPERIMENT),"OEM wait encoding");
    need(!memcmp(out,want,sizeof out),"OEM encoding byte-for-byte");
    reject(out,ref,db,sizeof db,0x1000,A650_BW_POLICY_ARCHIVE_EXPERIMENT);
    reject(out,ref,db,sizeof db,0,A650_BW_POLICY_UNSET);
    reject(out,ref,db,200,0,A650_BW_POLICY_ARCHIVE_EXPERIMENT);
    memcpy(bad,ref,sizeof bad); bad[7]=0x50088;
    reject(out,bad,db,sizeof db,0,A650_BW_POLICY_ARCHIVE_EXPERIMENT);
    memcpy(bad,ref,sizeof bad); bad[159]=1;
    reject(out,bad,db,sizeof db,0,A650_BW_POLICY_ARCHIVE_EXPERIMENT);
    memcpy(bad,ref,sizeof bad); bad[32]^=0x10000000;
    reject(out,bad,db,sizeof db,0,A650_BW_POLICY_ARCHIVE_EXPERIMENT);
    size_t bcm=0;
    for (size_t i=0;i<8;++i) if(db[8+16*i]==5 && !db[9+16*i]) bcm=8+16*i;
    need(bcm!=0,"BCM header");
    size_t aux=144u+db[bcm+4]+256u*db[bcm+5];
    db[bcm+4]=0xff; db[bcm+5]=0xff;
    reject(out,ref,db,sizeof db,0,A650_BW_POLICY_ARCHIVE_EXPERIMENT);
    need(aux<sizeof db && aux>=144,"AUX offset");
    db[bcm+4]=(uint8_t)(aux-144); db[bcm+5]=(uint8_t)((aux-144)>>8);
    size_t from=144u+db[bcm+2]+256u*db[bcm+3], count=db[bcm+6]+256u*db[bcm+7];
    for (size_t i=0;i<count;++i) {
        uint8_t *p=db+from+24*i;
        if (!memcmp(p,"SN11",4)) { db[aux+p[22]+256u*p[23]+6]^=1; break; }
    }
    reject(out,ref,db,sizeof db,0,A650_BW_POLICY_ARCHIVE_EXPERIMENT);
    puts("PASS: two full 160-DWORD comparisons and 8 fail-closed cases.");
    return 0;
}
