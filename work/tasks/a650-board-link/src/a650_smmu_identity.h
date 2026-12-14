#ifndef ELISH_A650_SMMU_IDENTITY_H
#define ELISH_A650_SMMU_IDENTITY_H

/* The two elish SMMUs share their HWID. Compare the complete instance
   reported by PnP, not a substring of the opaque device interface path. */
static BOOLEAN ElishIsGpuSmmuInstance(const WCHAR *id, ULONG bytes)
{
    static const WCHAR expected[] = L"ACPI\\VEN_QCOM&DEV_2509&SUBSYS_MTP08250&REV_0002\\1";
    if (!id || bytes != sizeof(expected))
        return FALSE;
    for (ULONG i = 0; i < RTL_NUMBER_OF(expected); ++i) {
        WCHAR c = id[i];
        if (c >= L'a' && c <= L'z')
            c = (WCHAR)(c - L'a' + L'A');
        if (c != expected[i])
            return FALSE;
    }
    return TRUE;
}

#endif
