#include "../src/a650_hfi.h"
#include <stdio.h>
#include <string.h>

#define REQUIRE(expr) do { if (!(expr)) return __LINE__; } while (0)

int main(void)
{
    static ULONG buf[4096];
    const ULONG expected[] = {
        0,30,6,12,2,2,
        1,0x60006000,0xa00,1024,0,0,1,1,1,0,0,0,
        1,0x60007000,0xa01,1024,0,0,1,1,1,0,0,0
    };
    ULONG packet[] = {0x0010050a,1,2,3,4}, reply[5], count;
    memset(buf, 0xcc, sizeof(buf));
    ElishInitHfiQueues(buf, 0x60005000);
    REQUIRE(!memcmp(buf, expected, sizeof(expected)));
    for (unsigned i=30; i<4096; ++i) REQUIRE(!buf[i]);

    buf[16]=8;
    buf[17]=1020;
    REQUIRE(!ElishWriteHfiCommand(buf, packet, 5));
    REQUIRE(buf[2044]==packet[0] && buf[1024]==4 && buf[17]==4 && !buf[44]);
    REQUIRE(ElishWriteHfiCommand(buf, packet, 5)==STATUS_BUFFER_TOO_SMALL);
    buf[28]=1020;
    buf[29]=4;
    memcpy(buf+3068, packet, 4*sizeof(ULONG));
    buf[2048]=4;
    REQUIRE(!ElishReadHfiResponse(buf, reply, 5, &count));
    REQUIRE(count==5 && !memcmp(reply,packet,sizeof(reply)) && buf[28]==4);
    buf[29]=1024;
    REQUIRE(ElishReadHfiResponse(buf, reply, 5, &count)==STATUS_DATA_ERROR && !count);
    REQUIRE(!buf[3072]);
    puts("PASS dual HFI wire layout, wrap, full and invalid cursor");
    return 0;
}
