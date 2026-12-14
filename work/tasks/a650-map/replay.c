#include <stdio.h>
#include <assert.h>
#include "../a650-blindspots/src/a650_hfi.c"

int main(void) {
    ULONG capture[2048], mem[4096], packet[160], ack[4], n;
    FILE *f = NULL;
    assert(fopen_s(&f, "../../runs/fwt4b-post-20261118-hfi-qdata.bin", "rb") == 0);
    assert(f && fread(capture, sizeof(ULONG), 2048, f) == 2048);
    fclose(f);
    ElishInitHfiQueues(mem, 0);
    HfiTable *t = (HfiTable *)mem;
    t->queue[0].written = t->queue[0].read = 0x3e0;
    memcpy(mem+2048, capture+1024, 4096);
    t->queue[1].read = 0xac;
    t->queue[1].written = 0xc4;
    const ULONG offsets[] = {0x3e0,0x80,0xbc,0xc0,0xc4,0xc8,0xcc};
    for (unsigned i=0; i<6; ++i) {
        ULONG start = offsets[i], size = HFI_HEADER_WORDS(capture[start]);
        assert(size && size <= RTL_NUMBER_OF(packet));
        for (ULONG j=0; j<size; ++j) packet[j] = capture[(start+j)&1023];
        assert(ElishWriteHfiCommand(mem, packet, size) == STATUS_SUCCESS);
        assert(t->queue[0].written == offsets[i+1]);
        for (ULONG j=0; j<size; ++j) assert(mem[1024+((start+j)&1023)] == packet[j]);
        assert(ElishReadHfiResponse(mem, ack, 2, &n) == STATUS_BUFFER_TOO_SMALL && !n);
        assert(ElishReadHfiResponse(mem, ack, 4, &n) == STATUS_SUCCESS);
        assert(n == 3 && ack[1] == packet[0] && !ack[2]);
        printf("Q0 %03x -> %03x echo %08x OK\n", start, offsets[i+1], ack[1]);
    }
    assert(ElishReadHfiResponse(mem, ack, 4, &n) == STATUS_SUCCESS && !n);
    puts("PASS six commands, capacity retry, six ACKs, empty queue");
}
