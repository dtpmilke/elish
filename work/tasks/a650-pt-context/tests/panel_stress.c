/* Reuse the project DOD translation unit with its PC-only kernel stubs. */
#define main elish_original_dod_main
#include "test_wddm_dod.c"
#undef main

static ULONG state = 0x6501212u;
static LONG pick(LONG n)
{
    state = state * 1664525u + 1013904223u;
    return (LONG)((state >> 4) % (ULONG)n);
}

static int compare_frame(ULONG stride)
{
    const LONG w=1600, h=2560;
    const ULONG inputPitch=6656;
    const SIZE_T size=(SIZE_T)stride*h;
    UCHAR *base=malloc(size+128), *oracle=malloc(size+128), *prior=malloc(size);
    UCHAR *input=malloc((SIZE_T)inputPitch*h);
    CHECK(base && oracle && prior && input);
    memset(base,0xc5,size+128);
    memset(oracle,0xc5,size+128);
    memset(input,0x9b,(SIZE_T)inputPitch*h);
    ElishFramebuffer fb={0};
    fb.mode.Width=w;
    fb.mode.Height=h;
    fb.mode.Pitch=stride;
    fb.size=size;
    fb.pixels=base+64;
    ExInitializeFastMutex(&fb.presentLock);
    UCHAR *reference=oracle+64;
    DXGKARG_PRESENT_DISPLAYONLY p={0};
    p.BytesPerPixel=4;
    p.Pitch=(LONG)inputPitch;
    p.pSource=input;
    RECT dirty={0,0,w,h};
    p.NumDirtyRects=1;
    p.pDirtyRect=&dirty;
    D3DKMT_MOVE_RECT m={0};
    for (LONG frame=0; frame<128; ++frame) {
        if (frame) {
            const LONG width=64+pick(950), height=64+pick(1820);
            const LONG x=1+pick(w-width-1), y=1+pick(h-height-1);
            LONG dx=(frame % 3)-1, dy=((frame/3)%3)-1;
            if (frame%7==0) { dx=pick(w-width+1)-x; dy=pick(h-height+1)-y; }
            m.SourcePoint.x=x; m.SourcePoint.y=y;
            m.DestRect=(RECT){x+dx,y+dy,x+dx+width,y+dy+height};
            p.NumMoves=1; p.pMoves=&m;
            memcpy(prior,reference,size);
            for (LONG row=0; row<height; ++row)
                memcpy(reference+(SIZE_T)(y+dy+row)*stride+4*(x+dx),
                       prior+(SIZE_T)(y+row)*stride+4*x,(SIZE_T)width*4);
            dirty.left=pick(w); dirty.top=pick(h);
            dirty.right=dirty.left+1+pick(w-dirty.left);
            dirty.bottom=dirty.top+1+pick(h-dirty.top);
            if (frame%8==0) dirty=(RECT){w-1,h-1,w,h};
        }
        for (LONG y=dirty.top; y<dirty.bottom; ++y) {
            for (LONG x=dirty.left; x<dirty.right; ++x) {
                UINT32 color=0xff000000u ^ ((UINT32)y<<12) ^ (UINT32)x ^ ((UINT32)frame*0x10e31u);
                memcpy(input+(SIZE_T)y*inputPitch+4*x,&color,4);
                memcpy(reference+(SIZE_T)y*stride+4*x,&color,4);
            }
        }
        CHECK(PresentFramebuffer(&fb,&p)==STATUS_SUCCESS);
        CHECK(!memcmp(base,oracle,size+128));
    }
    p.Flags.Rotate=1;
    CHECK(PresentFramebuffer(&fb,&p)==STATUS_NOT_SUPPORTED && !memcmp(base,oracle,size+128));
    p.Flags.Rotate=0;
    SetFramebufferPower(&fb,DISPLAY_ADAPTER_HW_ID,PowerDeviceD3,PowerActionSleep);
    SetFramebufferPower(&fb,DISPLAY_ADAPTER_HW_ID,PowerDeviceD0,PowerActionNone);
    CHECK(PresentFramebuffer(&fb,&p)==STATUS_DEVICE_NOT_READY && !memcmp(base,oracle,size+128));
    printf("PASS: 128 frames, pitch=%lu, src=%lu, 1600x2560, overlap and dirty update, padding and 2 guards, rotation refused, D3/D0 quiescent\n",stride,inputPitch);
    free(base); free(oracle); free(prior); free(input);
    return 0;
}

int main(void)
{
    CHECK(compare_frame(6400)==0);
    CHECK(compare_frame(6416)==0);
    return 0;
}
