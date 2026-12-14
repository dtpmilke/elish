#include <ntddk.h>
C_ASSERT(sizeof(MDL)==0x30);
C_ASSERT(FIELD_OFFSET(MDL,StartVa)==0x20);
C_ASSERT(FIELD_OFFSET(MDL,ByteCount)==0x28);
C_ASSERT(FIELD_OFFSET(MDL,ByteOffset)==0x2c);
C_ASSERT(sizeof(PFN_NUMBER)==8);
C_ASSERT(PAGE_SIZE==0x1000);
PPFN_NUMBER LayoutOnly(PMDL m) {return MmGetMdlPfnArray(m);}

