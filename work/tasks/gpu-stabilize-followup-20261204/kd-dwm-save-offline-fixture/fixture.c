__declspec(dllexport) volatile unsigned int fixture_ring[8192] = {
    [2] = 0x1c0c, [8119] = 0x1c0c
};
void entry(void) { __debugbreak(); }
