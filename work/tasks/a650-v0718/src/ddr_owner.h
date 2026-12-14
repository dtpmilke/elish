#ifndef ELISH_DDR_OWNER_H
#define ELISH_DDR_OWNER_H
#include <stddef.h>
#include <stdint.h>
#include "rpmh_boot.h"
#define ELISH_DDR_MAX 64u
#define ELISH_DDR_GPU 0x454c4701u
typedef struct { uint32_t id; uint64_t average,peak; } ElishDdrClient;
typedef struct {
    /* Shadow of the single owner's complete ACTIVE + dual-client demand. */
    ElishDdrClient clients[ELISH_DDR_MAX], pending;
    ElishRpmhIo io;
    ElishRpmhTx transaction;
    size_t count, changed;
    uint64_t last_token;
    /* Retain the GPU receipt across unrelated clients' transactions. */
    uint64_t gpu_confirmed;
    uint32_t acv_other;
    unsigned enabled, armed;
} ElishDdrOwner;
enum { ELISH_DDR_PENDING=1 };
/* Called by the platform owner with a complete synchronized snapshot of
   clients reaching both APSS DDR nodes and the current APSS ACV field.
   It must not be used beside a different writer of MC0, SH0 or ACV.
   Control calls serialized externally; zero initialize. */
int elish_ddr_owner_init(ElishDdrOwner *,const ElishRpmhIo *,const ElishDdrClient *,size_t,uint32_t);
int elish_ddr_owner_values(const ElishDdrClient *,size_t,uint32_t,uint32_t out[3]);
int elish_ddr_owner_set(ElishDdrOwner *,uint64_t,uint32_t,uint64_t,uint64_t);
int elish_ddr_owner_poll(ElishDdrOwner *,unsigned);
#endif
